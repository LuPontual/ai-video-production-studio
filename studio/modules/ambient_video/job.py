"""Long-form job manifest: load, validate (stage 1 — brief and asset intake) and derive keys.

A manifest is JSON (schemas/longform-job.schema.json). Paths are relative to the manifest's directory unless absolute.
Validation is strict and never guesses: anything missing is reported, nothing is invented.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

from .ledger import sha256_file, sha256_json

ALLOWED_BRANDS = {"cozy-dreamy-night"}
VISUAL_MODES = {"loop", "existing_master"}
RIGHTS_STATUSES = {"verified", "pending", "rejected"}


class JobError(ValueError):
    pass


class Job:
    def __init__(self, path: str | Path):
        self.path = Path(path).resolve()
        self.base = self.path.parent
        self.data = json.loads(self.path.read_text(encoding="utf-8"))

    # ---- accessors
    def __getitem__(self, k):
        return self.data[k]

    def get(self, k, default=None):
        return self.data.get(k, default)

    @property
    def job_id(self) -> str:
        return self.data["job_id"]

    @property
    def target(self) -> dict:
        t = {"duration_s": 12780, "width": 1920, "height": 1080, "fps": 24, "loudness_lufs": -16.0,
             "loudness_tol_lu": 1.0, "true_peak_max_dbtp": -1.0, "audio_bitrate": "192k", "audio_rate": 48000}
        t.update(self.data.get("target", {}))
        return t

    def resolve(self, rel: str) -> Path:
        p = Path(rel)
        return p if p.is_absolute() else (self.base / p).resolve()

    def assets(self) -> list[dict]:
        """Every source asset the job references, with its role and rights id."""
        out = []
        v = self.data.get("visual", {})
        if v.get("source"):
            out.append({"role": "visual", "path": v["source"], "sha256": v.get("sha256"), "rights_id": v.get("rights_id")})
        a = self.data.get("audio", {})
        for i, t in enumerate(a.get("tracks", [])):
            out.append({"role": f"music[{i}]", **t})
        for i, t in enumerate(a.get("ambience", [])):
            out.append({"role": f"ambience[{i}]", **t})
        return out

    # ---- validation (stage 1)
    def validate(self, verify_hashes: bool = True) -> list[str]:
        errs: list[str] = []
        d = self.data
        for key in ("schema_version", "job_id", "brand", "slot_date", "brief", "visual", "audio", "rights", "metadata"):
            if key not in d:
                errs.append(f"missing field: {key}")
        if errs:
            return errs
        if d["brand"] not in ALLOWED_BRANDS:
            errs.append(f"brand {d['brand']!r} is not handled by this engine (allowed: {sorted(ALLOWED_BRANDS)})")
        b = d["brief"]
        for key in ("scene", "music_direction", "language"):
            if not b.get(key):
                errs.append(f"brief.{key} is required")
        v = d["visual"]
        if v.get("mode") not in VISUAL_MODES:
            errs.append(f"visual.mode must be one of {sorted(VISUAL_MODES)}")
        if not v.get("source"):
            errs.append("visual.source is required")
        a = d["audio"]
        if v.get("mode") == "loop" and not a.get("tracks"):
            errs.append("audio.tracks needs at least one track for loop mode")
        t = self.target
        if not (60 <= t["duration_s"] <= 12 * 3600):
            errs.append("target.duration_s must be between 60 s and 12 h (YouTube's per-video maximum)")
        rights_ids = {r.get("id") for r in d["rights"]}
        for r in d["rights"]:
            if r.get("status") not in RIGHTS_STATUSES:
                errs.append(f"rights[{r.get('id')}].status must be one of {sorted(RIGHTS_STATUSES)}")
        for asset in self.assets():
            p = self.resolve(asset["path"])
            if not p.exists():
                errs.append(f"{asset['role']}: file not found: {asset['path']}")
                continue
            if not asset.get("rights_id") or asset["rights_id"] not in rights_ids:
                errs.append(f"{asset['role']}: no rights record (rights_id {asset.get('rights_id')!r})")
            if verify_hashes:
                if not asset.get("sha256"):
                    errs.append(f"{asset['role']}: sha256 missing (originals are pinned by hash)")
                elif sha256_file(p) != asset["sha256"]:
                    errs.append(f"{asset['role']}: sha256 mismatch — the original changed or the wrong file was supplied")
        if d.get("publish", {}).get("privacy_status", "private") != "private":
            errs.append("publish.privacy_status must be 'private': going public is a separate human step")
        return errs

    # ---- derived keys
    def content_key(self) -> str:
        """Identity of the audiovisual content: same sources + same order seed ⇒ same video ⇒ duplicate."""
        return sha256_json({"assets": sorted((a["role"], a.get("sha256")) for a in self.assets()),
                            "seed": self.order_seed(), "duration": self.target["duration_s"]})

    def order_seed(self) -> int:
        return int(self.data.get("audio", {}).get("order_seed", int(sha256_json(self.job_id)[:8], 16)))

    def playlist(self, track_durations: list[float], total_s: float, crossfade_s: float) -> list[int]:
        """Deterministic track order covering total_s: each cycle is a shuffle (seeded), never repeating a track
        back-to-back across cycle boundaries when there is more than one track."""
        n = len(track_durations)
        rng = random.Random(self.order_seed())
        order: list[int] = []
        covered = 0.0
        while covered < total_s:
            cyc = list(range(n))
            rng.shuffle(cyc)
            if order and n > 1 and cyc[0] == order[-1]:
                cyc[0], cyc[-1] = cyc[-1], cyc[0]
            for i in cyc:
                order.append(i)
                covered += track_durations[i] - (crossfade_s if len(order) > 1 else 0)
                if covered >= total_s:
                    break
        return order
