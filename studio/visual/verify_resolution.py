#!/usr/bin/env python3
"""Native-resolution and 4K verification for stills and videos.

A file being 3840x2160 does not make it native 4K. This tool measures how much real detail the pixels carry:

  round-trip test — downscale by k (Lanczos), upscale back, PSNR vs the original (luma, on the 50% most textured
  32 px blocks, borders excluded).
  If the picture was upscaled from a source k× smaller, the round trip loses almost nothing (PSNR >= threshold).
  effective_native_px = pixel size / largest k that round-trips losslessly.

Heuristic, documented limits: heavy denoising, strong blur/bokeh-only frames, flat graphics and heavy JPEG/H.264
compression can lower measured detail; film grain added after upscaling can mask an upscale. Treat 'suspect' as
"human review of 100% crops required", not as proof.

  python3 -m studio.visual.verify_resolution FILE [--target 3840x2160] [--frames 3] [--crops DIR] [--out report.json]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = 200_000_000
VIDEO_EXT = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}
FACTORS = (1.25, 1.5, 2.0, 3.0)
LOSSLESS_DB = 42.0          # k=1.25 round trip at/above this → pixels carry < 80% linear detail → upscaled
SUSPECT_DB = 39.0           # 39–42 dB at k=1.25 → human review of 100% crops; also the per-factor bar for the estimate
# Calibration (tests/visual + /tmp fixtures, 2026-12-07): native detailed frames 34–37 dB at k=1.25;
# 2x/3x Lanczos upscales 50–54 dB at k=1.25 and >= 40 dB at their true factor.
UHD = (3840, 2160)


def _luma(img: Image.Image) -> np.ndarray:
    return np.asarray(img.convert("L"), dtype=np.float32)


def _textured_mask(y: np.ndarray, block: int = 32, keep: float = 0.5) -> np.ndarray:
    """Blocks carrying the most high-frequency energy. Flat areas (night skies, walls) reconstruct perfectly at any scale
    and would make every image look 'upscaled'; detail is judged where detail exists."""
    lap = np.zeros_like(y)
    lap[1:-1, 1:-1] = np.abs(-4 * y[1:-1, 1:-1] + y[:-2, 1:-1] + y[2:, 1:-1] + y[1:-1, :-2] + y[1:-1, 2:])
    h, w = (y.shape[0] // block) * block, (y.shape[1] // block) * block
    e = lap[:h, :w].reshape(h // block, block, w // block, block).mean(axis=(1, 3))
    sel = e >= np.quantile(e, 1 - keep)
    m = np.zeros_like(y, dtype=bool)
    m[:h, :w] = np.kron(sel, np.ones((block, block), dtype=bool))
    m[:8], m[-8:], m[:, :8], m[:, -8:] = False, False, False, False
    return m


def _psnr(a: np.ndarray, b: np.ndarray, mask: np.ndarray) -> float:
    mse = float(np.mean((a[mask] - b[mask]) ** 2))
    return 99.0 if mse < 1e-9 else 10 * np.log10(255.0 ** 2 / mse)


def detail_profile(img: Image.Image, max_side: int = 4096) -> dict:
    """Round-trip PSNR per factor on the luma channel. Very large images are center-cropped (not resized) to keep detail."""
    W, H = img.size
    if max(W, H) > max_side:
        l, t = (W - min(W, max_side)) // 2, (H - min(H, max_side)) // 2
        img = img.crop((l, t, l + min(W, max_side), t + min(H, max_side)))
    g = img.convert("L")
    y = _luma(g)
    mask = _textured_mask(y)
    w, h = g.size
    rt = {}
    for k in FACTORS:
        small = g.resize((max(16, round(w / k)), max(16, round(h / k))), Image.LANCZOS)
        back = small.resize((w, h), Image.LANCZOS)
        rt[str(k)] = round(float(_psnr(y, _luma(back), mask)), 2)
    first = rt[str(FACTORS[0])]
    if first >= LOSSLESS_DB:
        k_up = max(k for k in FACTORS if rt[str(k)] >= SUSPECT_DB)
    elif first >= SUSPECT_DB:
        k_up = FACTORS[0]
    else:
        k_up = 1.0
    # Laplacian energy as a secondary, scale-aware sharpness measure
    lap = (-4 * y[1:-1, 1:-1] + y[:-2, 1:-1] + y[2:, 1:-1] + y[1:-1, :-2] + y[1:-1, 2:])
    return {"roundtrip_psnr_db": rt, "upscale_factor_estimate": k_up, "laplacian_std": round(float(lap.std()), 2)}


def classify(W: int, H: int, k_up: float, target: tuple[int, int] | None) -> dict:
    eff = (round(W / k_up), round(H / k_up))
    long_side, eff_long = max(W, H), max(eff)
    is_4k_container = long_side >= UHD[0] and min(W, H) >= UHD[1]
    verdict = "native" if k_up == 1.0 else ("suspect_upscale" if k_up == FACTORS[0] else "upscaled")
    res = {"pixels": [W, H], "effective_native_px_estimate": list(eff), "verdict": verdict,
           "uhd_4k_container": is_4k_container,
           "native_4k": bool(is_4k_container and verdict == "native"),
           "label_for_delivery": ("native 4K" if is_4k_container and verdict == "native" else
                                  f"{W}x{H} (upscaled from ~{eff[0]}x{eff[1]})" if verdict != "native" else f"native {W}x{H}")}
    if target:
        tw, th = target
        res["target_px"] = [tw, th]
        res["meets_target_pixels"] = W >= tw and H >= th
        res["meets_target_native"] = res["meets_target_pixels"] and eff_long >= max(tw, th) * 0.95
        res["aspect_matches_target"] = abs(W / H - tw / th) < 0.01
    return res


def _ffprobe(path: str) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=codec_name,width,height,r_frame_rate,pix_fmt,bit_rate,color_space:format=duration,bit_rate",
                          "-of", "json", path], capture_output=True, text=True, check=True).stdout
    j = json.loads(out)
    s, f = j["streams"][0], j.get("format", {})
    num, den = map(int, s["r_frame_rate"].split("/"))
    fps = num / den if den else 0
    br = int(s.get("bit_rate") or f.get("bit_rate") or 0)
    return {"codec": s["codec_name"], "width": s["width"], "height": s["height"], "fps": round(fps, 3),
            "pix_fmt": s.get("pix_fmt"), "color_space": s.get("color_space"), "duration_s": float(f.get("duration", 0)),
            "bitrate_bps": br, "bits_per_pixel_frame": round(br / (s["width"] * s["height"] * fps), 4) if br and fps else None}


def _frames(path: str, n: int, tmp: Path, duration: float) -> list[Path]:
    out = []
    for i in range(n):
        t = duration * (i + 1) / (n + 1)
        p = tmp / f"f{i}.png"
        subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", path, "-frames:v", "1", "-y", str(p)], check=True)
        out.append(p)
    return out


def write_crops(img: Image.Image, outdir: Path, stem: str, size: int = 1024) -> list[str]:
    """100% crops (no resampling) for human/Claude review: Claude's high-res tier keeps up to 2,576 px, so 1024 crops stay 1:1."""
    outdir.mkdir(parents=True, exist_ok=True)
    W, H = img.size
    s = min(size, W, H)
    pts = {"center": (W / 2, H / 2), "third_tl": (W / 3, H / 3), "third_tr": (2 * W / 3, H / 3),
           "third_bl": (W / 3, 2 * H / 3), "third_br": (2 * W / 3, 2 * H / 3)}
    paths = []
    for name, (cx, cy) in pts.items():
        l, t = int(min(max(cx - s / 2, 0), W - s)), int(min(max(cy - s / 2, 0), H - s))
        p = outdir / f"{stem}_crop_{name}.png"
        img.crop((l, t, l + s, t + s)).save(p)
        paths.append(str(p))
    return paths


def verify(path: str, target: tuple[int, int] | None = None, frames: int = 3, crops: str | None = None) -> dict:
    p = Path(path)
    rep: dict = {"file": str(p), "tool": "studio.visual.verify_resolution", "lossless_threshold_db": LOSSLESS_DB}
    if p.suffix.lower() in VIDEO_EXT:
        meta = _ffprobe(str(p))
        rep["kind"] = "video"; rep["stream"] = meta
        with tempfile.TemporaryDirectory() as td:
            fr = _frames(str(p), frames, Path(td), meta["duration_s"])
            profs = []
            for i, f in enumerate(fr):
                im = Image.open(f); im.load()
                profs.append(detail_profile(im))
                if crops and i == len(fr) // 2:
                    rep["review_crops"] = write_crops(im, Path(crops), p.stem)
        k = sorted(x["upscale_factor_estimate"] for x in profs)[len(profs) // 2]   # median frame
        rep["frames"] = profs
        rep.update(classify(meta["width"], meta["height"], k, target))
    else:
        im = Image.open(p); im.load()
        rep["kind"] = "image"; rep["mode"] = im.mode; rep["format"] = im.format
        prof = detail_profile(im)
        rep["detail"] = prof
        rep.update(classify(im.size[0], im.size[1], prof["upscale_factor_estimate"], target))
        if crops:
            rep["review_crops"] = write_crops(im, Path(crops), p.stem)
    checks = [("verdict_native", rep["verdict"] == "native")]
    if target:
        checks += [("meets_target_pixels", rep["meets_target_pixels"]), ("meets_target_native", rep["meets_target_native"]),
                   ("aspect_matches_target", rep["aspect_matches_target"])]
    rep["checks"] = [{"check": c, "pass": bool(ok)} for c, ok in checks]
    rep["pass"] = all(c["pass"] for c in rep["checks"])
    return rep


def _size(s: str) -> tuple[int, int]:
    w, h = s.lower().split("x"); return int(w), int(h)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("file"); ap.add_argument("--target", type=_size); ap.add_argument("--frames", type=int, default=3)
    ap.add_argument("--crops"); ap.add_argument("--out")
    a = ap.parse_args(argv)
    rep = verify(a.file, a.target, a.frames, a.crops)
    txt = json.dumps(rep, indent=2)
    if a.out:
        Path(a.out).write_text(txt + "\n")
    print(txt)
    return 0 if rep["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
