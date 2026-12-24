"""Thin FFmpeg/FFprobe wrapper. Every command is logged verbatim so a render is reproducible from the log."""
from __future__ import annotations

import json
import re
import shlex
import subprocess
import time
from pathlib import Path


class FFError(RuntimeError):
    pass


_LOG_HOOK = None


def set_log_hook(fn):
    """fn(event: dict) receives every command with its duration and return code."""
    global _LOG_HOOK
    _LOG_HOOK = fn


def run(cmd: list[str], *, check: bool = True, capture: bool = True, timeout: float | None = None,
        text: bool = True) -> subprocess.CompletedProcess:
    t0 = time.monotonic()
    p = subprocess.run([str(c) for c in cmd], capture_output=capture, text=text, timeout=timeout)
    if _LOG_HOOK:
        _LOG_HOOK({"event": "command", "cmd": shlex.join(str(c) for c in cmd), "rc": p.returncode,
                   "seconds": round(time.monotonic() - t0, 3)})
    if check and p.returncode != 0:
        err = p.stderr if isinstance(p.stderr, str) else (p.stderr or b"").decode(errors="replace")
        tail = err[-2000:]
        raise FFError(f"command failed ({p.returncode}): {shlex.join(str(c) for c in cmd)}\n{tail}")
    return p


def ffmpeg(*args, **kw) -> subprocess.CompletedProcess:
    return run(["ffmpeg", "-hide_banner", "-nostdin", "-y", *args], **kw)


def probe(path: str | Path) -> dict:
    p = run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)])
    return json.loads(p.stdout)


def stream(info: dict, kind: str) -> dict | None:
    return next((s for s in info.get("streams", []) if s.get("codec_type") == kind), None)


def fps_of(v: dict) -> float:
    num, den = map(int, v["r_frame_rate"].split("/"))
    return num / den


def count_frames(path: str | Path) -> int:
    p = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets",
             "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", str(path)])
    return int(p.stdout.strip().split(",")[0])


def versions() -> dict:
    out = {}
    for tool in ("ffmpeg", "ffprobe"):
        p = run([tool, "-version"], check=False)
        out[tool] = (p.stdout.splitlines() or ["unknown"])[0]
    return out


def psnr(a: str | Path, b: str | Path) -> float:
    """PSNR (dB) between two single-frame images. Identical frames → inf."""
    e = ffmpeg("-i", str(a), "-i", str(b), "-lavfi", "psnr", "-f", "null", "-").stderr
    m = re.search(r"average:(inf|[\d.]+)", e)
    if not m:
        raise FFError(f"psnr not found in output: {e[-500:]}")
    return float("inf") if m.group(1) == "inf" else float(m.group(1))


def extract_frame(src: str | Path, index: int, out: str | Path, scale: str | None = None) -> Path:
    vf = f"select=eq(n\\,{index})" + (f",scale={scale}" if scale else "")
    ffmpeg("-i", str(src), "-vf", vf, "-frames:v", "1", "-fps_mode", "passthrough", str(out))
    if not Path(out).exists():
        raise FFError(f"frame {index} not extracted from {src}")
    return Path(out)
