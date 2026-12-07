# motion/ — Motion Graphics engine (Module 2, Remotion)

Remotion **4.0.548** project (exact pins in `package.json` / `package-lock.json`). Decision: `docs/decisions/ADR-003-motion-engine.md`.

## Pipeline

```
jobs/<id>/performance_brief.json  (Reel Doctor pre-flight; validated by studio/core/performance_brief.py)
        │  + brands/<brand>/brand.yaml (tokens; neutral placeholder + PREVIEW badge until official values exist)
        ▼
scripts/build-props.mjs ──► jobs/<id>/props.<mode>.json
        ▼
scripts/render.mjs ──► jobs/<id>/renders/vNNN/*.mp4 | *.mov  + *.render.json (manifest) + qa_report.json
        ▼
FFmpeg overlay onto the Smart Editing output (overlay mode, ProRes 4444 alpha)
```

One command from Python: `python3 studio/core/motion_render.py jobs/<id> [--mode preview|overlay]` (next free `vNNN`, never overwrites).

## Compositions

| ID | Size | FPS | Duration | Notes |
|---|---|---|---|---|
| `VerticalReel` | 1080×1920 (preset `vertical_1080`) | 30 | `props.durationS` (brief `pacing.target_duration_s`) | Beats: `hook`, `line`, `list`, `cta`, `footage` (slot for real footage). Safe area from `config/qa-thresholds.yaml`. |

| `LulliaBaseline` (Test A) | 1920×1080 | 30 | 12 s | Official LULLIA type + lockup, `@remotion/transitions`, sound hits on `timeline.json` cues (sync measured by `scripts/verify-av-sync.py`). |
| `LulliaBrandMotion` (Tests C/E) | 1080×1920 · 1920×1080 · 1080×1080 | 30 | 12 s | One master; `aspect` prop picks the format, layout derives from frame size + safe areas. |
| `PolloPilotCut` (Test B) | 1080×1920 | 30 | `clipS + endCardS − crossfadeS` | Existing generated clip (conformed by `scripts/conform-clip.sh`) + official end card. |
| `CozyNightLoop` (Test D) | 1920×1080 | 24 | `durationS` | Cozy Dreams plate + procedural fire/snow/tree light, strictly periodic (`loopS`) for stream-copy long-form; checked by `scripts/verify-loop.py`. |

LULLIA brand: `src/brand/lullia.ts` reads `brands/lullia/assets-generated/brand-assets.js` (official tokens, lockup SVG and
OFL fonts synced from lullia-site) unmodified; fonts are loaded with `delayRender`, so no fallback-font frames are rendered.

Test props live in `tests/av/<test>/props.json`; renders go to `jobs/<id>/renders/vNNN/` (see `docs/audits/2026-12-07-remotion-av-tests.md`).

Props contract: `src/schema.ts` (zod; validated at render time — invalid props fail before rendering).
On-screen text comes only from the brief. Logos only from `brands/<brand>/logos/` (staged copy in `public/`, git-ignored).

## Scripts

| Script | Purpose |
|---|---|
| `scripts/render.mjs` | Render + manifest + QA. `--loudness=-14` adds an FFmpeg two-pass `loudnorm` finishing pass (video stream copied); `--preset` overrides the QA preset (inferred from size otherwise). |
| `scripts/make-sound.mjs` | Original deterministic sound bed (pad + tuned hits on cues), 48 kHz WAV. No third-party audio. |
| `scripts/conform-clip.sh` | FFmpeg conform of an external clip (CFR 30 fps, 1080×1920 cover, BT.709, 1 s GOP) for `OffthreadVideo`. |
| `scripts/verify-av-sync.py` | Measures audio onsets (decoded from the final file) and visual onsets against the cue list. |
| `scripts/verify-loop.py` | Periodicity (PSNR of frame k vs k+loop) and seam check for ambient loops. |

Staged media (git-ignored) goes under `public/brands/<brand>/{audio,images,footage}`; brand isolation applies.

## Setup

```
cd motion && npm ci
npm run typecheck
npx remotion studio src/index.ts          # interactive preview (local machine)
```

Browser: `render.mjs` uses `$REMOTION_BROWSER_EXECUTABLE`, else Remotion's downloaded browser, else the local
Playwright `chrome-headless-shell`. In the cloud sandbox `remotion.media` is blocked, so the Playwright binary is used.
For `npx remotion …` CLI commands there, export `REMOTION_BROWSER_EXECUTABLE=$(ls /opt/pw-browsers/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell | tail -1)`.

## Agent skills (Claude Code + Codex)

Official `remotion-dev/skills` (14 skills, pinned in `/skills-lock.json`) live in `/.agents/skills/` (read by Codex)
and are symlinked into `/.claude/skills/` (read by Claude Code). Restore/update: `npx skills install` / `npx skills update -p`.
Repository rules in `CLAUDE.md` / `AGENTS.md` override skill defaults (e.g. render via `scripts/render.mjs`, which pins the
browser fallback, BT.709 tv-range output and QA).

## License

Remotion Free License (individuals / organizations ≤ 3 people). No license key, no paid Remotion services.
Re-check headcount per producing entity before commercial use (CLAUDE.md §4).
