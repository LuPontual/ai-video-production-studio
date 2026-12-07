#!/usr/bin/env python3
"""Synthetic Cozy Dream Nights fixtures that reproduce the failure modes documented in the brand's production manual
(camera drift/zoom, visible loop reset, artificial stars, flashing light, generated audio, upscaled resolution) plus one
clean control. Deterministic (fixed seeds). Output: a directory of MP4/PNG files (git-ignored).

  python3 tests/visual/make_fixtures.py OUTDIR
"""
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

W, H, FPS, SECONDS = 1920, 1080, 24, 8
N = FPS * SECONDS


def base_scene(w=W, h=H, seed=3):
    rng = np.random.default_rng(seed)
    img = np.zeros((h, w, 3), np.float32)
    t = np.linspace(0, 1, h // 3)[:, None]
    img[: h // 3] = (np.array([10, 16, 38]) * (1 - t) + np.array([22, 30, 60]) * t)[:, None, :]   # midnight-blue sky gradient
    room = ndimage.gaussian_filter(rng.normal(0, 1, (h - h // 3, w)), 0.6) * 30
    img[h // 3:] = np.array([92, 64, 40]) + room[..., None] * np.array([1.0, 0.8, 0.6])         # warm textured interior
    img[h // 3: h // 3 + 6] = 120                                                                  # window frame line
    return np.clip(img, 0, 255)


def fire_mask(w=W, h=H):
    m = np.zeros((h, w), np.float32)
    m[int(h * 0.62): int(h * 0.85), int(w * 0.08): int(w * 0.22)] = 1.0
    return ndimage.gaussian_filter(m, 6)


def write(path, frames_iter, audio=False, w=W, h=H):
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-"]
    if audio:
        cmd += ["-f", "lavfi", "-i", f"sine=frequency=220:duration={SECONDS}", "-c:a", "aac", "-shortest"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", "-colorspace", "bt709", str(path)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in frames_iter:
        p.stdin.write(np.clip(f, 0, 255).astype(np.uint8).tobytes())
    p.stdin.close(); p.wait()
    assert p.returncode == 0, path


def periodic_fire(i):
    ph = 2 * np.pi * i / N                                   # one full cycle per clip → seamless loop
    return 40 + 18 * np.sin(ph) + 8 * np.sin(3 * ph + 1.0)


def frames(kind):
    base, fm = base_scene(), fire_mask()
    rng = np.random.default_rng(11)
    stars = np.zeros((H, W), np.float32)
    if kind == "stars":
        ys, xs = rng.integers(10, H // 3 - 10, 40), rng.integers(10, W - 10, 40)
        stars[ys, xs] = 1; stars = ndimage.grey_dilation(stars, size=(2, 2)) * 200
    for i in range(N):
        f = base.copy()
        amp = periodic_fire(i)
        if kind == "seam":
            amp = 40 + 60 * i / N                            # one-way progression → visible reset at loop boundary
        f += fm[..., None] * amp * np.array([1.0, 0.55, 0.15])
        if kind == "stars":
            f[..., :] += stars[..., None]
        if kind == "flash" and i in (60, 61):
            f *= 1.35                                         # sudden brightness jump
        if kind == "drift":
            f = ndimage.shift(f, (0, i * 0.06, 0), order=1, mode="nearest")   # slow pan: 11.5 px over the clip
        if kind == "zoom":
            z = 1 + 0.012 * i / N
            f = ndimage.zoom(f, (z, z, 1), order=1)[: H, : W] if z > 1 else f
            f = f[(f.shape[0] - H) // 2:(f.shape[0] - H) // 2 + H, (f.shape[1] - W) // 2:(f.shape[1] - W) // 2 + W]
        yield f


def main(out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    for kind in ("clean", "seam", "stars", "flash", "drift", "zoom"):
        write(out / f"cozy_{kind}.mp4", frames(kind))
    write(out / "cozy_audio.mp4", frames("clean"), audio=True)
    # upscaled: same clean loop rendered at 960x540 then Lanczos-upscaled to 1920x1080
    small = out / "cozy_small.mp4"
    write(small, (np.asarray(Image.fromarray(f.astype(np.uint8)).resize((960, 540), Image.LANCZOS), np.float32) for f in frames("clean")), w=960, h=540)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(small), "-vf", "scale=1920:1080:flags=lanczos", "-c:v", "libx264",
                    "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", str(out / "cozy_upscaled.mp4")], check=True)
    small.unlink()
    # stills
    Image.fromarray(base_scene().astype(np.uint8)).save(out / "cozy_still_native.png")
    Image.fromarray(base_scene(960, 540).astype(np.uint8)).resize((1920, 1080), Image.LANCZOS).save(out / "cozy_still_upscaled.png")
    print(out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/tmp/visual-fixtures")
