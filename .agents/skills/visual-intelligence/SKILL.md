---
name: visual-intelligence
description: Plan, prompt, verify and QA still images and generated plates for LUNA AI brands (LULLIA, personal brand, Cozy Dream Nights, Surf Pontual) using the repo's Visual Intelligence Library. Use for any image generation/editing brief, model choice (GPT Image, Gemini Nano Banana, Runway Gen-4 Image), 4K/native-resolution checks, thumbnail or keyframe QA, and ambient-loop plate QA.
---

# Visual Intelligence workflow

Repo rules (`CLAUDE.md`) override this skill. Library overview: `docs/visual-intelligence/README.md`.

1. **Find an approved pattern** — `python3 -m studio.visual.catalog search "<terms>" --brand <brand_id>`; `show <id>` for the template.
   Brand-scoped searches never return another brand's entries.
2. **Write the brief** — JSON following `schemas/visual-brief.schema.json`, saved in `brands/<brand>/briefs/` or the job folder.
   Values the brand has not supplied stay null; never invent colors, fonts or logos.
3. **Plan per model (dry run)** — `python3 -m studio.visual.adapters plan BRIEF.json`. Read `errors`/`warnings`:
   `blocked` = illegal size/limit; `upscale_needed` = the model cannot hit the target natively.
   Facts come from `config/visual/models.yaml` → `docs/visual-intelligence/sources.yaml`. Run `adapters stale` first;
   re-verify stale sources on the official pages before a paid run. Never fill unknown vendor values from memory.
4. **Approval gate** — show Luciana model, size, prompt, estimated cost. No paid call, upload or credit use without per-run approval.
5. **Verify every output** —
   `python3 -m studio.visual.verify_resolution OUT --target WxH --crops jobs/<id>/qa/crops` (label upscales honestly) and
   `python3 -m studio.visual.visual_qa OUT --profile <profile> --brand <brand>`; profiles in `config/visual/qa-profiles.yaml`.
   A mandatory failure blocks delivery.
6. **Creative review** — score the rubric (0–10) on the 100 % crops, images before text. Claude cannot detect AI-generated
   images or judge 4K detail from a full frame (it is downscaled to ≤ 2,576 px).
7. **Feed the library** — add new failures to the entry's `known_failures`; promote `draft → validated_offline → approved` only
   with a QA report and Luciana's approval; then `python3 -m studio.visual.catalog build`.
