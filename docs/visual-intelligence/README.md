# Visual Intelligence Library

Centralized, version-controlled knowledge and tooling for still-image production across all brands and agents.
GitHub (`LuPontual/ai-video-production-studio`) is the source of truth; approved docs are mirrored read-only to Google Drive.

## Components
| Layer | Path | What it does |
|---|---|---|
| Official documentation registry | `docs/visual-intelligence/sources.yaml` | Every vendor fact with URL, retrieval date, status (verified / conflicting / not published / superseded) |
| Universal standards | `docs/visual-intelligence/standards.md` | Prompt anatomy, native-resolution policy, quality bar, review protocol, rights |
| Model capability registry | `config/visual/models.yaml` | Sizes, limits, params, references, provenance per model (OpenAI GPT Image, Gemini Nano Banana, Runway Gen-4 Image, Claude vision) |
| Model adapters | `studio/visual/adapters.py` | Brief → validated, model-specific request (dry run, no network) |
| Brief schema | `schemas/visual-brief.schema.json` | One model-agnostic contract for every agent |
| Prompt & reference catalog | `visual-library/catalog/*.yaml` → `INDEX.md`, `catalog.json` | Searchable, brand-isolated, status-tracked |
| Native / 4K verification | `studio/visual/verify_resolution.py` | Detects upscales (round-trip detail test on textured blocks), labels deliverables honestly, writes 100 % review crops |
| Visual QA gate | `studio/visual/visual_qa.py` + `config/visual/qa-profiles.yaml` | Mandatory checks block approval; creative rubric left for review |
| Agent skill | `.agents/skills/visual-intelligence/SKILL.md` (Codex) ↔ `.claude/skills/` (Claude Code) | Same workflow for every coding agent |
| Portable instructions | `docs/visual-intelligence/portable-instructions.md` | Paste-ready for ChatGPT Projects and Gemini Gems (no repo access) |
| Tests | `tests/visual/` | Fast unit tests + Cozy ambient-loop failure-mode fixtures |

## Quick start
```bash
python3 -m studio.visual.catalog search "night sky" --brand cozy-dreamy-night
python3 -m studio.visual.adapters plan brands/cozy-dreamy-night/briefs/thumbnail-moonlight-rio.visual-brief.json
python3 -m studio.visual.verify_resolution OUTPUT.png --target 3840x2160 --crops jobs/<id>/qa/crops
python3 -m studio.visual.visual_qa OUTPUT.mp4 --profile cozy_ambient_loop --brand cozy-dreamy-night
python3 -m unittest tests.visual.test_visual            # VISUAL_SLOW=1 for the ambient-loop suite
```

## Interoperability
| Agent | Reads | How |
|---|---|---|
| Claude Code | `CLAUDE.md` → this library, `.claude/skills/visual-intelligence` | repo checkout |
| Codex | `AGENTS.md` → `CLAUDE.md`, `.agents/skills/visual-intelligence` | repo checkout |
| Gemini CLI | `GEMINI.md` → `AGENTS.md` | repo checkout |
| ChatGPT / Gemini app / Claude.ai Project | `portable-instructions.md` + `visual-library/catalog.json` | Drive mirror / project upload |
All agents exchange work through the same artifacts: visual brief JSON in, QA report JSON out.

## Validation project
Cozy Dream Nights (`cozy-dreamy-night`) — see `jobs/_examples/visual-cozy-validation/README.md`.
