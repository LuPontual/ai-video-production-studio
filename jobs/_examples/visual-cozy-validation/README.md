# Cozy Dream Nights — Visual Intelligence validation (2026-12-07)

Initial validation project for the Visual Intelligence Library. No paid calls, no uploads.

## 1. Brief → model adapters (dry run)
Brief: `brands/cozy-dreamy-night/briefs/thumbnail-moonlight-rio.visual-brief.json` (3840×2160 native thumbnail plate,
from catalog entry `cozy-thumbnail-moonlight-v1`). Result `adapter-plans.json`:

| Model | Status | Native output | Notes |
|---|---|---|---|
| GPT Image | ready (dry run) | 3840×2160 | above 2560×1440 is experimental on 2.5; model ID 2.5 vs 2.6 must be confirmed |
| Gemini Nano Banana 2.1 | ready (dry run) | `4K` token | exact pixels unpublished → verify the returned file |
| Runway gen4_image | **blocked** | 1920×1080 max for 16:9 | cannot deliver native 4K |

## 2. QA gate vs the manual's failure modes
Synthetic 1920×1080, 24 fps, 8 s fixtures (`tests/visual/make_fixtures.py`) reproduce each failure the brand manual forbids.
`qa-summary.json` holds the measured values.

| Fixture | Decision | Caught by |
|---|---|---|
| clean periodic loop | technical pass → creative review | — |
| one-way flame progression (visible reset) | BLOCKED | loop_seam_invisible |
| 40 artificial stars in the sky | BLOCKED | no_artificial_stars |
| brightness flash | BLOCKED | no_flicker, static_area_stable |
| slow pan (11.5 px) | BLOCKED | camera_locked, loop seam |
| 1.2 % zoom | BLOCKED | camera_locked, loop seam, resolution (interpolated frames) |
| generated audio track | BLOCKED | no_audio_in_master_clip |
| 960×540 upscaled to 1080p | BLOCKED | resolution_native ("upscaled from ~960×540") |

Resolution verifier on stills: native 4K → "native 4K"; 4K from 1080p → "upscaled from ~1920×1080"; 4K from 720p →
"upscaled from ~1280×720".

## 3. Not yet validated (blockers)
- **Real Cozy footage** (`Montreux_Loop_Corrigido_Piano_40s.mp4`, `Rio_Teste_60s_com_Musica.mp4` in Drive): this container
  cannot download Drive media. Attach the file to the chat, or run locally:
  `python3 -m studio.visual.visual_qa FILE.mp4 --profile cozy_ambient_loop --long-form --sky 0,0,1,0.35`.
- **Real generated thumbnail**: needs one approved paid generation (GPT Image or Gemini 4K).
- The sky ROI default (top third) must be tuned per scene on real footage.
