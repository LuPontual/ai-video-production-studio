#!/usr/bin/env python3
"""Enterprise visual QA gate for stills and ambient loops. Objective checks are computed; creative scores are left for
human/Claude review against the written rubric. Any failed mandatory check → decision BLOCKED.

  python3 -m studio.visual.visual_qa FILE --profile still_universal|cozy_thumbnail_16x9|cozy_ambient_loop
         [--target 3840x2160] [--brand cozy-dreamy-night] [--sky 0,0,1,0.33] [--long-form] [--out report.json]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import yaml
from PIL import Image
from scipy import ndimage

from . import ROOT
from .verify_resolution import VIDEO_EXT, _ffprobe, verify

PROFILES = ROOT / "config/visual/qa-profiles.yaml"


def load_profile(name: str) -> tuple[dict, dict]:
    doc = yaml.safe_load(PROFILES.read_text())
    prof = dict(doc["profiles"][name])
    if "extends" in prof:
        base = dict(doc["profiles"][prof["extends"]])
        th = {**base.get("thresholds", {}), **prof.get("thresholds", {})}
        base.update(prof); base["thresholds"] = th; prof = base
    return prof, doc["creative_rubric"]


def brand_palette(brand: str | None) -> list[str]:
    if not brand:
        return []
    for name in ("visual-profile.yaml", "brand.yaml"):
        f = ROOT / "brands" / brand / name
        if f.exists():
            d = yaml.safe_load(f.read_text()) or {}
            cols = d.get("palette") or d.get("colors") or {}
            vals = cols.values() if isinstance(cols, dict) else cols
            hexes = [v["hex"] if isinstance(v, dict) else v for v in vals]
            hexes = [h for h in hexes if isinstance(h, str) and h.startswith("#")]
            if hexes:
                return hexes
    return []


# ------------------------------------------------------------------------------------------------ stills
def still_metrics(img: Image.Image, palette: list[str]) -> dict:
    im = img.convert("RGB")
    if max(im.size) > 1600:
        im = im.resize((1600, round(1600 * im.size[1] / im.size[0])) if im.size[0] >= im.size[1]
                       else (round(1600 * im.size[0] / im.size[1]), 1600), Image.LANCZOS)
    a = np.asarray(im, dtype=np.float32)
    y = 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]
    lap = (-4 * y[1:-1, 1:-1] + y[:-2, 1:-1] + y[2:, 1:-1] + y[1:-1, :-2] + y[1:-1, 2:])
    mx, mn = a.max(-1), a.min(-1)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0)
    m = {"clip_highlights_pct": round(float((y >= 253).mean() * 100), 2), "clip_shadows_pct": round(float((y <= 2).mean() * 100), 2),
         "laplacian_std": round(float(lap.std()), 2), "mean_saturation": round(float(sat.mean()), 3), "mean_luma": round(float(y.mean()), 1)}
    if palette:
        pal = np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in palette], dtype=np.float32)
        d = np.min(np.linalg.norm(a.reshape(-1, 1, 3) - pal[None], axis=-1), axis=1)
        m["palette_proximity_pct"] = round(float((d < 40).mean() * 100), 1)
    return m


# ------------------------------------------------------------------------------------------------ video helpers
def read_gray(path: str, width: int = 640, max_frames: int = 900) -> tuple[np.ndarray, float]:
    info = _ffprobe(path)
    h = round(info["height"] * width / info["width"] / 2) * 2
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-vf", f"scale={width}:{h}:flags=area", "-frames:v", str(max_frames),
                          "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
    buf = p.stdout.read(); p.wait()
    n = len(buf) // (width * h)
    return np.frombuffer(buf[: n * width * h], np.uint8).reshape(n, h, width).astype(np.float32), width / info["width"]


def phase_shift(a: np.ndarray, b: np.ndarray) -> tuple[float, float]:
    """Sub-pixel translation of b relative to a (phase correlation + parabolic peak refinement)."""
    win = np.outer(np.hanning(a.shape[0]), np.hanning(a.shape[1]))
    A, B = np.fft.fft2(a * win), np.fft.fft2(b * win)
    R = A * np.conj(B); R /= np.maximum(np.abs(R), 1e-9)
    c = np.fft.ifft2(R).real
    py, px = np.unravel_index(np.argmax(c), c.shape)

    def refine(v_m, v0, v_p):
        d = v_m - 2 * v0 + v_p
        return 0.0 if abs(d) < 1e-12 else 0.5 * (v_m - v_p) / d
    H, W = c.shape
    dy = py + refine(c[(py - 1) % H, px], c[py, px], c[(py + 1) % H, px])
    dx = px + refine(c[py, (px - 1) % W], c[py, px], c[py, (px + 1) % W])
    if dy > H / 2: dy -= H
    if dx > W / 2: dx -= W
    return float(dx), float(dy)


def camera_motion(F: np.ndarray, scale: float, n: int = 12) -> dict:
    idx = np.linspace(0, len(F) - 1, min(n, len(F))).astype(int)
    H, W = F.shape[1:]
    drift, scales = [], []
    for i in idx[1:]:
        dx, dy = phase_shift(F[0], F[i])
        drift.append(np.hypot(dx, dy) / scale)
        # zoom: left and right halves translate in opposite x directions
        lx, _ = phase_shift(F[0][:, : W // 2], F[i][:, : W // 2])
        rx, _ = phase_shift(F[0][:, W // 2:], F[i][:, W // 2:])
        scales.append(abs(rx - lx) / (W / 2))
    return {"max_drift_px_fullres": round(float(max(drift) if drift else 0), 3),
            "max_scale_change": round(float(max(scales) if scales else 0), 5), "frames_sampled": int(len(idx))}


def static_fraction(F: np.ndarray, thr: float) -> float:
    return float((F.std(axis=0) <= thr).mean())


def _cell_max(d: np.ndarray, cell: int = 16) -> float:
    """Largest mean-abs-difference over a grid of cells: catches local resets (fire, water) that a global mean dilutes."""
    h, w = (d.shape[0] // cell) * cell, (d.shape[1] // cell) * cell
    return float(d[:h, :w].reshape(h // cell, cell, w // cell, cell).mean(axis=(1, 3)).max())


def loop_seam(F: np.ndarray, floor: float = 2.0, ratio: float = 3.0) -> dict:
    """Seam = last→first transition. It must look like an ordinary frame step (local, cell-wise), not a reset."""
    steps = np.array([_cell_max(np.abs(F[i + 1] - F[i])) for i in range(len(F) - 1)])
    seam = _cell_max(np.abs(F[0] - F[-1]))
    p99 = float(np.percentile(steps, 99)) if len(steps) else 0.0
    limit = max(ratio * p99, floor)
    mse = float(np.mean((F[0] - F[-1]) ** 2))
    return {"seam_cell_mad": round(seam, 3), "steps_cell_mad_p99": round(p99, 3), "seam_limit": round(limit, 3),
            "seam_ok": bool(seam <= limit), "first_last_psnr_db": 99.0 if mse < 1e-9 else round(10 * np.log10(255 ** 2 / mse), 2)}


def flicker(F: np.ndarray) -> dict:
    mu = F.mean(axis=(1, 2))
    st = np.abs(np.diff(mu))
    med = float(np.median(st)) if len(st) else 0.0
    return {"luma_range_levels": round(float(mu.max() - mu.min()), 3), "max_step": round(float(st.max()) if len(st) else 0, 3),
            "median_step": round(med, 4), "step_ratio": round(float(st.max() / max(med, 0.05)) if len(st) else 0, 2)}


def artificial_stars(path: str, roi: tuple[float, float, float, float], delta: float, max_area: int) -> dict:
    """Count isolated small bright points in the sky ROI of the middle frame at full resolution (Cozy manual failure mode)."""
    info = _ffprobe(path) if Path(path).suffix.lower() in VIDEO_EXT else None
    if info:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{info['duration_s'] / 2:.3f}", "-i", path, "-frames:v", "1",
                              "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
        y = np.frombuffer(raw, np.uint8).reshape(info["height"], info["width"]).astype(np.float32)
    else:
        y = np.asarray(Image.open(path).convert("L"), dtype=np.float32)
    H, W = y.shape
    x0, y0, w, h = roi
    sky = y[int(y0 * H): int((y0 + h) * H), int(x0 * W): int((x0 + w) * W)]
    bg = ndimage.median_filter(sky, size=15)
    mask = (sky - bg) > delta
    lab, n = ndimage.label(mask)
    if n == 0:
        return {"points": 0, "sky_roi": list(roi)}
    areas = ndimage.sum(mask, lab, index=np.arange(1, n + 1))
    pts = int(np.sum((areas >= 1) & (areas <= max_area)))
    return {"points": pts, "large_bright_blobs": int(np.sum(areas > max_area)), "sky_roi": list(roi)}


def audio_streams(path: str) -> int:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", path],
                         capture_output=True, text=True).stdout
    return len([l for l in out.splitlines() if l.strip()])


# ------------------------------------------------------------------------------------------------ gate
def run(path: str, profile: str, target=None, brand=None, sky=None, long_form=False) -> dict:
    prof, rubric = load_profile(profile)
    th = prof.get("thresholds", {})
    target = target or (tuple(prof["target_px"]) if prof.get("target_px") else None)
    res = verify(path, target)
    checks: dict[str, bool] = {}
    metrics: dict = {"resolution": {k: res[k] for k in ("pixels", "effective_native_px_estimate", "verdict", "label_for_delivery",
                                                         "native_4k") if k in res}}
    checks["resolution_native"] = res["verdict"] == "native"
    if target:
        checks["meets_target_pixels"] = res["meets_target_pixels"]
        checks["aspect_matches_target"] = res["aspect_matches_target"]
    if prof["kind"] == "image":
        img = Image.open(path); img.load()
        m = still_metrics(img, brand_palette(brand)); metrics["still"] = m
        checks["highlights_not_clipped"] = m["clip_highlights_pct"] <= th["clip_highlights_pct"]
        checks["shadows_not_crushed"] = m["clip_shadows_pct"] <= th["clip_shadows_pct"]
        checks["not_soft"] = m["laplacian_std"] >= th["laplacian_std_min"]
        checks["saturation_restrained"] = m["mean_saturation"] <= th["saturation_max"]
    else:
        F, scale = read_gray(path)
        st = res["stream"]
        metrics["stream"] = st
        cam = camera_motion(F, scale); metrics["camera"] = cam
        checks["camera_locked"] = cam["max_drift_px_fullres"] <= th["max_drift_px"] and cam["max_scale_change"] <= th["max_scale_change"]
        sf = static_fraction(F, th["static_pixel_std"]); metrics["static_fraction"] = round(sf, 4)
        checks["static_area_stable"] = sf >= th["static_fraction_min"]
        ls = loop_seam(F, th["seam_floor_levels"], th["seam_step_ratio"]); metrics["loop"] = ls
        checks["loop_seam_invisible"] = ls["seam_ok"] and ls["first_last_psnr_db"] >= th["first_last_psnr_min_db"]
        roi = sky or tuple(th["sky_roi"])
        stars = artificial_stars(path, roi, th["star_luma_delta"], th["star_max_area_px"]); metrics["stars"] = stars
        checks["no_artificial_stars"] = stars["points"] <= th["max_star_points"]
        fl = flicker(F); metrics["flicker"] = fl
        checks["no_flicker"] = fl["luma_range_levels"] <= th["flicker_range_levels"] and (
            fl["step_ratio"] <= th["flicker_step_ratio"] or fl["max_step"] <= 0.5)
        na = audio_streams(path); metrics["audio_streams"] = na
        checks["no_audio_in_master_clip"] = na == 0 or long_form
        if prof.get("fps_allowed"):
            checks["fps_allowed"] = round(st["fps"]) in prof["fps_allowed"]
        if prof.get("duration_s") and not long_form:
            lo, hi = prof["duration_s"]; checks["duration_in_range"] = lo - 0.05 <= st["duration_s"] <= hi + 0.05
        if prof.get("min_px"):
            checks["meets_target_pixels"] = st["width"] >= prof["min_px"][0] and st["height"] >= prof["min_px"][1]
    mandatory = set(prof.get("mandatory", []))
    rows = [{"check": c, "pass": bool(ok), "mandatory": c in mandatory} for c, ok in checks.items()]
    failed = [r["check"] for r in rows if r["mandatory"] and not r["pass"]]
    return {"file": path, "profile": profile, "brand": brand, "metrics": metrics, "checks": rows,
            "mandatory_failed": failed, "advisory_failed": [r["check"] for r in rows if not r["mandatory"] and not r["pass"]],
            "human_mandatory": prof.get("human_mandatory", []),
            "creative_rubric_0_10": {k: {"criterion": v, "score": None} for k, v in rubric.items()},
            "decision": "BLOCKED" if failed else "TECHNICAL_PASS_AWAITING_CREATIVE_REVIEW",
            "decision_rule": "Approve only if no mandatory failure, every rubric line >= 9 (none < 7) and Luciana approves."}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("file"); ap.add_argument("--profile", required=True); ap.add_argument("--brand")
    ap.add_argument("--target", type=lambda s: tuple(map(int, s.lower().split("x"))))
    ap.add_argument("--sky", type=lambda s: tuple(map(float, s.split(",")))); ap.add_argument("--long-form", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    rep = run(a.file, a.profile, a.target, a.brand, a.sky, a.long_form)
    txt = json.dumps(rep, indent=2, ensure_ascii=False)
    if a.out:
        Path(a.out).write_text(txt + "\n")
    print(txt)
    return 0 if rep["decision"] != "BLOCKED" else 1


if __name__ == "__main__":
    sys.exit(main())
