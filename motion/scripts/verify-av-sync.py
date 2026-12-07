#!/usr/bin/env python3
"""Measure audio/visual sync in a rendered file against the cue list it was built from.

Audio onsets: decoded from the final MP4 (after AAC + loudnorm), high-passed at 600 Hz (removes the pad),
5 ms energy windows; an onset is the first window whose energy exceeds 20x the median of the previous 100 ms.
Visual onsets: first frame, at or after each cue - 0.5 s, in which pixels of the marker colour (latão #DCC08A,
the rule that starts drawing on every cue) appear after a frame without them.

  python3 scripts/verify-av-sync.py VIDEO --cues 0.3,3.2,... [--fps 30] [--color DCC08A] [--out report.json]
Exit 0 when every audio onset is within half a frame of its cue and every visual onset is on the cue frame.
"""
import argparse, json, subprocess, sys
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("video"); ap.add_argument("--cues", required=True); ap.add_argument("--fps", type=float, default=30)
ap.add_argument("--color", default="DCC08A"); ap.add_argument("--tol", type=float, default=38); ap.add_argument("--out")
a = ap.parse_args()
cues = [float(x) for x in a.cues.split(",")]

SR = 48000
pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", a.video, "-map", "0:a:0", "-ac", "1", "-ar", str(SR), "-af", "highpass=f=600,highpass=f=600", "-f", "f32le", "-"], capture_output=True, check=True).stdout
x = np.frombuffer(pcm, dtype=np.float32)
win = int(0.005 * SR)
e = np.array([np.sum(x[i:i + win] ** 2) for i in range(0, len(x) - win, win)])
audio_onsets = []
for c in cues:
    lo, hi = int(max(0, c - 0.4) * SR / win), int((c + 0.4) * SR / win)
    for k in range(max(lo, 20), hi):
        base = np.median(e[k - 20:k]) + 1e-9
        if e[k] > 20 * base and e[k] > 1e-4:
            # refine inside the window: first sample whose |x| exceeds 25% of the window peak
            seg = np.abs(x[k * win:(k + 2) * win]); j = int(np.argmax(seg > 0.25 * seg.max()))
            audio_onsets.append((k * win + j) / SR); break
    else:
        audio_onsets.append(None)

w, h = map(int, subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", a.video], capture_output=True, text=True).stdout.strip().split(","))
target = np.array([int(a.color[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float32)
p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", a.video, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
counts = []
while True:
    buf = p.stdout.read(w * h * 3)
    if len(buf) < w * h * 3: break
    f = np.frombuffer(buf, dtype=np.uint8).reshape(h, w, 3).astype(np.float32)
    counts.append(int(np.sum(np.linalg.norm(f - target, axis=2) < a.tol)))
p.wait()
counts = np.array(counts)
visual_onsets = []
for c in cues:
    start = max(1, int(round((c - 0.5) * a.fps)))
    found = None
    for fr in range(start, min(len(counts), int(round((c + 0.5) * a.fps)))):
        if counts[fr - 1] < 20 and counts[fr] >= 20 and counts[fr + 1] > counts[fr]:
            found = fr; break
    visual_onsets.append(None if found is None else found / a.fps)

rows, ok = [], True
for c, au, vi in zip(cues, audio_onsets, visual_onsets):
    da = None if au is None else round((au - c) * 1000, 2)
    dv = None if vi is None else round((vi - c) * a.fps, 2)
    good = da is not None and dv is not None and abs(da) <= 1000 / (2 * a.fps) and abs(dv) <= 0.5
    ok &= good
    rows.append({"cue_s": c, "audio_onset_s": None if au is None else round(au, 4), "audio_offset_ms": da,
                 "visual_onset_s": None if vi is None else round(vi, 4), "visual_offset_frames": dv,
                 "av_offset_ms": None if au is None or vi is None else round((au - vi) * 1000, 1), "pass": good})
rep = {"file": a.video, "fps": a.fps, "tolerance": {"audio_ms": round(1000 / (2 * a.fps), 1), "visual_frames": 0, "note": "audio within half a frame of the cue; visual onset on the cue frame"}, "cues": rows, "pass": bool(ok)}
print(json.dumps(rep, indent=2))
if a.out: open(a.out, "w").write(json.dumps(rep, indent=2) + "\n")
sys.exit(0 if ok else 1)
