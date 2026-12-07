#!/usr/bin/env python3
"""Seamless-loop check for ambient renders.

1. Periodicity: frame k and frame k + loop must match (PSNR, decoded from the final H.264 file).
2. Seam: the frame-to-frame change across each loop boundary must look like any other step
   (boundary mean-abs-diff compared with the distribution of all consecutive steps).

  python3 scripts/verify-loop.py VIDEO --loop-s 10 [--out report.json]
"""
import argparse, json, subprocess, sys
import numpy as np

ap = argparse.ArgumentParser(); ap.add_argument("video"); ap.add_argument("--loop-s", type=float, required=True); ap.add_argument("--out")
a = ap.parse_args()
info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate", "-of", "json", a.video], capture_output=True, text=True).stdout)["streams"][0]
w, h = info["width"] // 4, info["height"] // 4
num, den = map(int, info["r_frame_rate"].split("/")); fps = num / den
L = round(a.loop_s * fps)
p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", a.video, "-vf", f"scale={w}:{h}:flags=area", "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
frames = []
while True:
    b = p.stdout.read(w * h)
    if len(b) < w * h: break
    frames.append(np.frombuffer(b, np.uint8).astype(np.float32))
p.wait()
F = np.stack(frames)
psnr = lambda x, y: 99.0 if np.mean((x - y) ** 2) == 0 else float(10 * np.log10(255 ** 2 / np.mean((x - y) ** 2)))
pairs = [(k, k + L) for k in range(0, len(F) - L, max(1, L // 8))]
per = [psnr(F[i], F[j]) for i, j in pairs]
steps = np.mean(np.abs(np.diff(F, axis=0)), axis=(1))
bounds = [b for b in range(L, len(F), L)]
seam = [{"boundary_frame": b, "step_mad": round(float(steps[b - 1]), 4), "percentile_among_all_steps": round(float(np.mean(steps <= steps[b - 1]) * 100), 1)} for b in bounds]
min_psnr = min(per)
ok = min_psnr >= 40 and all(s["percentile_among_all_steps"] <= 99 for s in seam)
rep = {"file": a.video, "fps": fps, "loop_frames": L, "frames": len(F), "analysis_scale": f"{w}x{h} gray",
       "periodicity": {"pairs_checked": len(pairs), "min_psnr_db": round(min_psnr, 2), "mean_psnr_db": round(float(np.mean([x for x in per if np.isfinite(x)] or [99])), 2), "threshold_db": 40},
       "seams": seam, "median_step_mad": round(float(np.median(steps)), 4), "pass": bool(ok)}
print(json.dumps(rep, indent=2))
if a.out: open(a.out, "w").write(json.dumps(rep, indent=2) + "\n")
sys.exit(0 if ok else 1)
