# AGENTS.md — AI Video Production Studio (Codex and other AGENTS.md-aware agents)

`CLAUDE.md` is the canonical operating manual for this repository and applies to every agent, not only Claude.
Read it first and follow it in full; this file only adds agent-neutral pointers. If the two disagree, `CLAUDE.md` wins.

Non-negotiables (summary of CLAUDE.md §2, §6, §10):
- Ask the user before installing dependencies, paid API calls, uploads to external services, connecting accounts,
  overwriting original assets, publishing, or changing infrastructure. Approval does not carry over.
- Strict brand isolation (`lullia`, `personal-brand`, `cozy-dreamy-night`, `surf-pontual`). Never fabricate or alter official logos; never invent brand values.
- Outputs go to `jobs/<job_id>/renders/vNNN/`; never commit media, model weights or secrets.
- User-facing communication in Brazilian Portuguese; code, configs and commits in English.

Motion graphics (Remotion):
- Project: `motion/` (see `motion/README.md`, ADR-003). Render through `python3 studio/core/motion_render.py jobs/<id>`
  or `node motion/scripts/render.mjs`, not ad-hoc `npx remotion render`, so QA, manifest and brand checks run.
- Official Remotion skills: `.agents/skills/` (Codex) ↔ `.claude/skills/` (Claude Code symlinks); pinned in `skills-lock.json`.
- Performance loop: briefs follow `schemas/performance-brief.schema.json`; validate with `studio/core/performance_brief.py validate`.

Visual Intelligence Library (stills, generated plates, 4K verification):
- Overview `docs/visual-intelligence/README.md`; workflow skill `.agents/skills/visual-intelligence/SKILL.md`.
- Every image starts as a brief (`schemas/visual-brief.schema.json`), is planned with `python3 -m studio.visual.adapters plan`,
  and passes `studio.visual.verify_resolution` + `studio.visual.visual_qa` before delivery. Upscales are never labelled 4K.
