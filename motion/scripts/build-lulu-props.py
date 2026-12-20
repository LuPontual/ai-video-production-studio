#!/usr/bin/env python3
"""Build LuluCloneReel props from the edited real-voice WAV.

  python3 scripts/build-lulu-props.py VOICE.wav SCRIPT.json OUT_PROPS.json

- Phrase spans are measured on the voice file itself (ffmpeg silencedetect), then matched in order to the
  phrases in SCRIPT.json (verbatim transcript of the recording, checked by ASR in the job's verify step).
- Writes a per-frame loudness envelope (30 fps, 0..1) that drives the on-screen voice meter.
"""
import json, re, subprocess, sys
import numpy as np

voice, script_path, out = sys.argv[1:4]
FPS = 30
S = json.load(open(script_path))
dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", voice]))
log = subprocess.run(["ffmpeg", "-i", voice, "-af", f"silencedetect=n={S['silenceDb']}dB:d={S['minGapS']}", "-f", "null", "-"], capture_output=True, text=True).stderr
starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", log)]
ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]
spans, cur = [], 0.0
for a, b in zip(starts, ends):
    if a - cur > 0.3: spans.append((cur, a))
    cur = b
if dur - cur > 0.3: spans.append((cur, dur))
phr = S["phrases"]
if len(spans) != len(phr):
    sys.exit(f"span/phrase mismatch: {len(spans)} spans vs {len(phr)} phrases: {spans}")
segs = [{"id": p["id"], "pt": p["pt"], "sub": p.get("sub"), "startS": round(a, 3), "endS": round(b, 3)} for p, (a, b) in zip(phr, spans)]

pcm = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", voice, "-ac", "1", "-ar", "48000", "-f", "s16le", "-"], capture_output=True, check=True).stdout, dtype=np.int16).astype(np.float32) / 32768
total = dur + S["endCardS"]
n = int(round(total * FPS)); hop = 48000 // FPS
env = []
for i in range(n):
    w = pcm[i * hop:(i + 1) * hop]
    rms = float(np.sqrt(np.mean(w * w))) if len(w) else 0.0
    db = 20 * np.log10(rms + 1e-9)
    env.append(round(float(np.clip((db + 50) / 35, 0, 1)), 3))

props = {**S["static"], "durationS": round(total, 3), "segments": segs, "envelope": env}
json.dump(props, open(out, "w"), ensure_ascii=False)
print(json.dumps({"durationS": props["durationS"], "segments": [(s["id"], s["startS"], s["endS"]) for s in segs]}))
