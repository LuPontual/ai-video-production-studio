"""Execution state, append-only event log, run lock and the cross-job production ledger.

- `JobState`: one `state.json` per job. A stage is skipped on re-run when its recorded input key matches and every
  recorded output still exists with the same SHA-256 (CLAUDE.md §7: idempotent, checkpointed stages).
- `events.jsonl`: append-only; never rewritten.
- `RunLock`: an exclusive `fcntl` lock so two runners can never work on the same job at once.
- `ProductionLedger`: one JSON file in persistent storage that maps each daily slot and each content key to one job,
  and each approved master hash to at most one YouTube upload (duplicate prevention).
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256_file(path: str | Path, bufsize: int = 8 * 1024 * 1024) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(bufsize):
            h.update(chunk)
    return h.hexdigest()


def sha256_json(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def atomic_write_json(path: str | Path, data) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


class EventLog:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, event: str, **fields) -> None:
        rec = {"at": now(), "event": event, **fields}
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


class RunLock:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.fh = None

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.fh = open(self.path, "a+")
        try:
            fcntl.flock(self.fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            self.fh.close()
            raise RuntimeError(f"job is locked by another run: {self.path}")
        self.fh.seek(0); self.fh.truncate(); self.fh.write(f"{os.getpid()} {now()}\n"); self.fh.flush()
        return self

    def __exit__(self, *exc):
        fcntl.flock(self.fh, fcntl.LOCK_UN)
        self.fh.close()


class JobState:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.data = json.loads(self.path.read_text()) if self.path.exists() else {"stages": {}, "created_at": now()}

    def save(self) -> None:
        self.data["updated_at"] = now()
        atomic_write_json(self.path, self.data)

    def stage(self, name: str) -> dict:
        return self.data["stages"].setdefault(name, {"status": "pending", "attempts": 0})

    def is_fresh(self, name: str, input_key: str) -> bool:
        st = self.data["stages"].get(name)
        if not st or st.get("status") not in ("done", "skipped") or st.get("input_key") != input_key:
            return False
        for rel, digest in (st.get("outputs") or {}).items():
            p = self.path.parent / rel
            if not p.exists() or sha256_file(p) != digest:
                return False
        return True


class ProductionLedger:
    """Persistent, cross-job record. Lives in the configured store (never on an ephemeral runner disk alone)."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.data = json.loads(self.path.read_text()) if self.path.exists() else {"slots": {}, "content": {}, "uploads": {}}

    def save(self) -> None:
        atomic_write_json(self.path, self.data)

    def claim(self, slot: str, content_key: str, job_id: str) -> None:
        """Reserve a daily slot and a content key for one job. Re-claiming by the same job is a no-op (resume)."""
        owner = self.data["slots"].get(slot)
        if owner and owner != job_id:
            raise RuntimeError(f"duplicate: slot {slot} already belongs to job {owner}")
        prev = self.data["content"].get(content_key)
        if prev and prev != job_id:
            raise RuntimeError(f"duplicate: identical content (same sources and order) already produced by job {prev}")
        self.data["slots"][slot] = job_id
        self.data["content"][content_key] = job_id
        self.save()

    def upload_for(self, master_sha256: str) -> dict | None:
        return self.data["uploads"].get(master_sha256)

    def record_upload(self, master_sha256: str, record: dict) -> None:
        if master_sha256 in self.data["uploads"]:
            raise RuntimeError(f"duplicate upload refused: master {master_sha256[:12]} already uploaded")
        self.data["uploads"][master_sha256] = {**record, "at": now()}
        self.save()
