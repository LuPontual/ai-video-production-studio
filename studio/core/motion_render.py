#!/usr/bin/env python3
"""MotionRenderer adapter (ADR-003) — Python entry point for the Remotion engine in motion/ (stdlib only).

Builds props from a job's performance_brief.json (Reel Doctor pre-flight) and renders the motion layer into
jobs/<job_id>/renders/vNNN/ (next free version; earlier versions are never overwritten).

Usage:
  python3 studio/core/motion_render.py JOB_DIR [--mode preview|overlay] [--composition VerticalReel] [--no-qa]

  preview → <job>/renders/vNNN/<job_id>-motion-preview-9x16.mp4 (H.264, preset vertical_1080, QA via qa.py)
  overlay → <job>/renders/vNNN/<job_id>-motion-overlay-9x16.mov (ProRes 4444 alpha, preset overlay_prores4444)

The overlay is composited by FFmpeg onto the Smart Editing output (docs/specs/motion-graphics.md, "Compositing").
Exit code: propagated from the Node scripts (0 ok, 1 validation/QA failure, 2 usage/runtime error).
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MOTION = REPO / "motion"


def next_version(renders: Path) -> Path:
    used = [int(m.group(1)) for p in renders.glob("v*") if (m := re.fullmatch(r"v(\d{3})", p.name))]
    return renders / f"v{(max(used) + 1 if used else 1):03d}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("job_dir", type=Path)
    ap.add_argument("--mode", choices=["preview", "overlay"], default="preview")
    ap.add_argument("--composition", default="VerticalReel")
    ap.add_argument("--no-qa", action="store_true")
    a = ap.parse_args()

    job = a.job_dir.resolve()
    brief = job / "performance_brief.json"
    if not brief.exists():
        print(json.dumps({"error": f"missing {brief}"}))
        return 2
    if not (MOTION / "node_modules").exists():
        print(json.dumps({"error": "motion/node_modules missing: run `npm ci` in motion/"}))
        return 2

    job_id = job.name
    props = job / f"props.{a.mode}.json"
    r = subprocess.run(["node", "scripts/build-props.mjs", "--brief", str(brief), "--job-id", job_id,
                        "--mode", a.mode, "--out", str(props)], cwd=MOTION)
    if r.returncode != 0:
        return r.returncode

    out_dir = next_version(job / "renders")
    ext = "mov" if a.mode == "overlay" else "mp4"
    out = out_dir / f"{job_id}-motion-{a.mode}-9x16.{ext}"
    cmd = ["node", "scripts/render.mjs", "--props", str(props), "--out", str(out), "--composition", a.composition]
    if a.mode == "preview" and not a.no_qa:
        cmd.append("--qa")
    return subprocess.run(cmd, cwd=MOTION).returncode


if __name__ == "__main__":
    sys.exit(main())
