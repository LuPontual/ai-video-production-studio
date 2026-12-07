#!/usr/bin/env bash
# Conform an existing (generated or filmed) clip for Remotion: constant 30 fps, 1080x1920 cover-crop,
# yuv420p BT.709 tv-range, H.264 all-intra-friendly GOP (1 s) so OffthreadVideo seeks fast. Audio dropped.
# The source file is never modified.
#   scripts/conform-clip.sh SRC.mp4 OUT.mp4 [START_S] [DURATION_S]
set -euo pipefail
src="$1"; out="$2"; ss="${3:-0}"; t="${4:-}"
mkdir -p "$(dirname "$out")"
ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,pix_fmt,duration -of json "$src" > "${out%.mp4}.source-probe.json"
cmd=(ffmpeg -hide_banner -y -ss "$ss" -i "$src")
[[ -n "$t" ]] && cmd+=(-t "$t")
cmd+=(-an -vf "scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,fps=30,format=yuv420p"
      -c:v libx264 -preset slow -crf 16 -g 30 -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv
      -movflags +faststart "$out")
echo "${cmd[*]}" > "${out%.mp4}.ffmpeg-cmd.txt"
"${cmd[@]}"
ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,pix_fmt,duration -of json "$out" > "${out%.mp4}.conformed-probe.json"
