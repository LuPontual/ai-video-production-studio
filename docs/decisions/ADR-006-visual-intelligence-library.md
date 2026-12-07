# ADR-006 — Visual Intelligence Library

Date: 2026-12-07 · Status: accepted (implementation), pending Luciana's approval of branch consolidation

## Context
Image work was scattered (C03 prompts in the LULLIA campaign, Cozy Dream Nights prompts in a Drive doc, `image_qa.py` for
one campaign) and vendor facts were held in memory. GPT Image, Gemini and Imagen changed models and limits during 2026
(Imagen shut down in the Gemini API; gpt-image-1 shut down 2026-10-23), and "4K" claims could not be verified.

## Decision
One library inside this repository (no new repo, agent or app):
- `sources.yaml` registry of official facts with retrieval date and status; conflicts recorded, not resolved by guessing.
- `config/visual/models.yaml` + `studio/visual/adapters.py`: model-agnostic brief → validated per-model request (dry run).
- `visual-library/catalog/*.yaml` per brand + `universal.yaml`; search is brand-scoped.
- `verify_resolution.py`: round-trip detail test on textured blocks (flat night skies excluded) to separate native from upscaled.
- `visual_qa.py` + `qa-profiles.yaml`: mandatory checks block; creative rubric is human/Claude-scored.
- Interop by files: `CLAUDE.md` (canonical) ← `AGENTS.md` (Codex) ← `GEMINI.md`; one skill in `.agents/skills` symlinked to
  `.claude/skills`; paste-ready `portable-instructions.md` + `catalog.json` for ChatGPT/Gemini apps via Drive mirror.
- No new dependencies (numpy, scipy, Pillow, PyYAML, jsonschema, ffmpeg already present).

## Consequences
+ Model choice, size legality, upscale need and cost are known before a credit is spent.
+ Honest 4K labelling; Cozy failure modes are caught automatically.
− Upscale detection is a heuristic (heavy denoise/grain can mislead) → `suspect_upscale` routes to human review of crops.
− Vendor docs drift: facts expire after 30 days (`adapters stale`).
