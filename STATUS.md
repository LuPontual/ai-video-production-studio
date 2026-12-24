# Project status — AI Video Production Studio

Updated 2026-11-26 (autonomous work session). Branch: `claude/ai-video-production-studio-tmc1uv`.

## LULLIA film (C03, creative V4.3 approved)

| Area | State |
|---|---|
| Script, shot breakdown, characters, sets, cinematography | **Consolidated** in `brands/lullia/campaigns/c03-o-futuro-nao-espera/production/spec.json` (22 shots, 59.5 s, 38 spoken words); validated by `build.py` (0 errors, 0 warnings) |
| Prompts | **Ready** for 21 shots + 23 reference assets; every keyframe prompt ≤ 951 chars (Gen-4 Image limit 1,000) |
| Budget | From verified connector quotes: 12,660 credits (crop vertical, quality risk) · 19,840 (native 16:9 + 9:16) · **10,150 (native 9:16 first)** |
| Helena single-image test (T1-A) | **Ready to run**: prompt, 10 credits per run, cap 20, objective criteria + `image_qa.py` |
| Post-production pipeline | **Built and tested**: `assemble.py`, `grade.py` (4 act LUTs), `captions.py`, `audio_mix.py` (ducking calibrated 11.7 dB), `screen_insert.py`, `qa.py`, `image_qa.py`, `transcribe.py` |
| Animatic (pipeline proof) | 16:9 + 9:16 rendered end-to-end, technical QA pass (placeholders, not images) |
| Real ICEIA™ interface | 12 screens captured at 2× from a local copy of the site (no data sent) |
| Executive Brief (shot 10) | **Blocked**: needs the real server; request a sample Brief from LULLIA |
| Generation (images/video) | **Blocked**: Figma Weave workspace on free plan (MCP runs exhausted); needs paid plan + per-run approval |
| Voice / music | Pending (narration to be provided; licensed track to choose) |

## Earlier work (preserved)
C01 animatics v001/v002 (hooks A/B/C) · C02 CG film (direction rejected, kept as reference) · V4.0–V4.3 proposals.

## Motion Graphics — Remotion (2026-12-06, branch `claude/remotion-integration`)

| Area | State |
|---|---|
| Remotion 4.0.548 + React 19 + zod 4 | **Installed** in `motion/` (exact pins, `package-lock.json`) |
| Official agent skills (14, `remotion-dev/skills`) | **Installed** for Codex (`.agents/skills`) and Claude Code (`.claude/skills` symlinks); `AGENTS.md` added |
| `VerticalReel` 1080×1920 30 fps | **Rendered + QA pass**: GEO brief (personal-brand), 40 s, H.264 BT.709, 53 s render on 2 vCPU |
| Overlay mode | **Verified**: ProRes 4444 alpha, composited via FFmpeg overlay |
| Pipeline | Brief (Reel Doctor) → `build-props.mjs` → `render.mjs` (schema + brand isolation + manifest + `qa.py`) → `motion_render.py` |
| Browser | Fallback to local chrome-headless-shell; `remotion.media` blocked (allowlist it to use Remotion's own browser) |
| Brand tokens | **Pending** for all brands → neutral palette + visible PREVIEW badge |
| License | Free License (≤ 3 people per producing entity); no paid services enabled |

## Remotion A/V tests A–E (2026-12-07, branch `claude/project-thread-6s9eeo`)

| Test | Result |
|---|---|
| A — baseline 16:9 (`LulliaBaseline`) | Rendered, QA pass, A/V sync measured: audio onsets +1.7 ms on 4 cues, −10 ms on the first (AAC pre-echo), visual onsets on the cue frame |
| B — Pollo pilot (`PolloPilotCut`) | Composition + FFmpeg conform ready; **dry-run only** with a stand-in clip (the Pollo CDN is blocked from the cloud; file must come from the user's device) |
| C — brand motion 9:16 (`LulliaBrandMotion`) | Rendered, QA pass |
| D — Cozy night loop 30 s (`CozyNightLoop`) | Rendered, QA pass (−19 LUFS), loop periodicity min PSNR 54 dB, seams indistinguishable; 10-min stream-copy extension in 0.5 s. Plate is a low-res preview frame — master image pending |
| E — cross-platform | Same master rendered 16:9 / 9:16 / 1:1, QA pass |

## Visual Intelligence Library (2026-12-07, branch `claude/visual-intelligence-library`)

| Area | State |
|---|---|
| Official docs registry | **Built**: 11 sources (OpenAI, Google Gemini/Vertex/Imagen, Anthropic, Runway) with dates and status; OpenAI 2.5 vs 2.6 model-ID conflict recorded |
| Model adapters (dry run) | **Built + tested**: GPT Image, Gemini Nano Banana, Runway Gen-4 Image; Claude vision as reviewer |
| Prompt catalog | **9 entries** (4 universal, 4 Cozy approved from the brand manual, 1 LULLIA index); brand-scoped search |
| Native / 4K verification | **Built + calibrated**: native 4K vs upscales from 1080p/720p correctly separated, source size estimated |
| Visual QA gate | **Built**: still + Cozy ambient-loop profiles; 8/8 Cozy failure-mode fixtures classified correctly |
| Interop | Skill for Codex + Claude Code, `GEMINI.md`, portable instructions for ChatGPT/Gemini apps |
| Real Cozy asset validation | **Blocked**: Drive videos cannot be pulled into this container (allowlist); needs the file attached or a local run |
| Paid generation | **Not run** (no approval requested yet) |

## Ambient long-form engine — Cozy Dream Nights (2026-12-24, branch `claude/cozy-production-engine-2026-12-24`)

| Area | State |
|---|---|
| Engine `studio/modules/ambient_video` | **Built + tested locally**: intake, brand checks, ingest, seam check, 3h33 stream-copy assembly, loudness/continuity QA, thumbnail + metadata, rights record, approval queue, write-once storage, gated private YouTube upload, checkpoints/retries/lock/duplicate ledger |
| Tests | `python3 -m unittest -v tests.ambient_video.test_pipeline` — 10/10 pass (synthetic, non-musical fixtures) |
| Full-length proof | 3h33 synthetic master built and QA'd on 2 cores; numbers in `docs/audits/2026-12-24-ambient-engine-evidence.md` |
| Cloud | Workflows in the private `lullia-studio` repo (same branch name): manual dispatch only, schedule commented out, never publishes |
| Blocked by approvals | Merge to default branch (needed for `workflow_dispatch`), first cloud run, private store + YouTube OAuth connection, native 1080p NYC plate, music rights evidence |
| Not found | NYC 3h33 master and Brasília long-form assets (searched Drive and both repos on 2026-12-24) |
