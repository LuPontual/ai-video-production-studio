# Remotion A/V tests A–E — 2026-12-07

Environment: cloud container, 4 vCPU, no GPU, Node 22.23.5, Remotion 4.0.548, Chrome for Testing 158 (Playwright headless shell), FFmpeg 6.1.1.
Cost: no paid API, no generation credits, no Remotion paid service (license key null). New dependency: `@remotion/transitions@4.0.548` (same pin as Remotion).

| Test | Composition | Output | Render time (wall, incl. bundle + loudnorm) | QA |
|---|---|---|---|---|
| A | `LulliaBaseline` | 1920×1080, 30 fps, 12.0 s, H.264 High yuv420p BT.709, AAC 48 kHz, −14.6 LUFS / −1.4 dBTP, 0.79 MB | 19.2 s | pass; sync report pass |
| B (dry-run) | `PolloPilotCut` | 1080×1920, 30 fps, 9.4 s, −14.4 LUFS, 1.6 MB | 24.2 s | pass (stand-in clip, labelled on screen) |
| C | `LulliaBrandMotion` 9:16 | 1080×1920, 30 fps, 12.0 s, −14.4 LUFS, 0.76 MB | 17.3 s | pass |
| D | `CozyNightLoop` | 1920×1080, 24 fps, 30.0 s, −19.1 LUFS / −1.5 dBTP, 4.7 MB | 65.8 s | pass; loop report pass (min PSNR 54.4 dB between frame k and k+240) |
| E | `LulliaBrandMotion` 16:9 / 1:1 (+ C as 9:16) | 1920×1080 0.87 MB / 1080×1080 0.75 MB | 18.7 s / 13.6 s | pass |

Notes
- Loudness targets: −14 LUFS for social (CLAUDE.md §8). Test D uses −19 LUFS, the Cozy Dreams scene-engine target for sleep content (`cozy-dreams/engine/scenes/*.json`), not the generic −16 long-form value: channel spec wins for that brand. Flagged for user confirmation.
- `frozen_segments` warnings (non-blocking) in A, B and D are intentional holds (end card, locked-camera ambient).
- A/V sync: the first cue (0.3 s) measures −10 ms because AAC pre-echo precedes a transient on a quiet bed; all values are within half a frame (16.7 ms).
- Long-form: a 10 s closed-GOP loop (`-g 240`, 4.6 s encode) extended to 10 min by `-stream_loop -c copy` in 0.47 s, 62.6 MB → 8 h ≈ 3 GB, seconds of muxing. Audio beds still need seamless loop edits (Cozy scene engine owns that).
- Test B is blocked on the source file: `videocdn.pollo.ai` is refused by the container proxy (403). Once the clip is in `/mnt/project-files/`, run:
  `motion/scripts/conform-clip.sh <pollo.mp4> motion/public/brands/lullia/footage/pollo_pilot_conformed.mp4 0 6`
  then `node motion/scripts/render.mjs --composition PolloPilotCut --props motion/tests/av/test-b-pollo-pilot/props.json --out jobs/20261207-test-b-pollo-pilot/renders/v001/lullia_test-b_pollo-pilot_9x16_v001.mp4 --loudness=-14 --qa`.
