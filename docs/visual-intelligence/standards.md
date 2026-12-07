# Universal Visual Production Standards (v1.0, 2026-12-07)

Applies to every still and generated plate for every brand (`lullia`, `personal-brand`, `cozy-dreamy-night`, `surf-pontual`)
and every model. Model-specific rules live in `config/visual/models.yaml`; brand rules in `brands/<id>/visual-profile.yaml`.
Facts about vendors trace to `docs/visual-intelligence/sources.yaml`.

## 1. Brief before pixels
1. Every image starts as a visual brief (`schemas/visual-brief.schema.json`): brand, use case, target pixels, `native_required`,
   subject, setting, composition, lighting, camera, style, palette, exact text, things to avoid, QA profile.
2. Start from a catalog entry (`python3 -m studio.visual.catalog search …`). Approved entries beat new prompts.
3. Plan with adapters (`python3 -m studio.visual.adapters plan BRIEF`) before any run: size legality, reference limits,
   prompt length, upscale need and cost are known before spending a credit.

## 2. Prompt anatomy (all models)
Order: **subject → setting → composition → lighting (motivated source) → camera (shot, angle, lens, depth of field) → style →
palette → exact text or "no text" → what to keep unchanged (edits) → what to avoid.**
- Describe a scene, not a keyword list. State the medium ("photorealistic film still", "editorial photograph").
- Text: quote exact strings and say "no other text". Prefer setting type afterwards in Canva/Remotion with licensed fonts.
- Edits: say what must not change (Gemini guidance); masks are prompt-guided, not pixel-exact (OpenAI guidance).
- Prompts and JSON in English; audience-facing copy in the audience's language.

## 3. Resolution policy (native first)
| Deliverable | Master | Rule |
|---|---|---|
| YouTube thumbnail | 3840×2160 | ≥ 1280×720 delivered; master native if the model supports it |
| Social static / carousel | 1080×1350 or 1080×1920 | native at target; no upscale |
| Video keyframe / plate | the video's delivery size | 4K plate only from a model that outputs 4K natively |
| Ambient loop clip (Cozy) | 1920×1080 | minimum 1280×720 (brand manual) |

- **"4K" means native 4K.** A file is labelled native 4K only when `verify_resolution` returns `native` *and* the container is
  ≥ 3840×2160. Anything else is labelled `WxH (upscaled from ~wxh)` in the delivery note. Never sell an upscale as 4K.
- Native 4K capable (per official docs): GPT Image custom sizes up to 3840 px edge / 8,294,400 px (experimental above
  2560×1440 on 2.5); Nano Banana 2.1, 3.1 Flash Image and 3 Pro Image `4K` (exact pixels unpublished → verify the file).
  Not capable: Runway `gen4_image` (max edge 2112 px).
- Gemini size tokens are uppercase (`"4K"`); lowercase is rejected.

## 4. Visual quality bar
Mandatory technical checks (`studio.visual.visual_qa`, profile per use case): native resolution, target pixels, aspect,
highlight clipping ≤ 1.5 %, crushed shadows within profile, not soft. Video plates add: locked camera (drift ≤ 0.5 px, no zoom),
≥ 80 % static area, invisible loop seam, no artificial stars, no flicker, no audio in master clips.
Creative rubric (0–10, scored by a human or by Claude on 100 % crops, never computed): brief fidelity, composition,
lighting realism, material detail, anatomy/geometry, brand fit, text accuracy, premium finish.
**Approve only if no mandatory failure, every applicable rubric line ≥ 9 (none < 7), and Luciana approves.**

## 5. Review protocol for Claude (and other vision models)
Claude reads images but does not generate them and cannot reliably detect AI-generated images. Full frames are downscaled
(long edge ≤ 2,576 px on the high-res tier, 1,568 px otherwise), so 4K detail is judged on the 100 % crops written by
`verify_resolution --crops DIR`. Put images before the question. Counting and coordinates are approximate.

## 6. Brand, rights, provenance
- Never generate, redraw or "restyle" a logo. Composite official files only.
- No real person's likeness without written consent. No fake archive images of real people.
- Record for every generated asset: model + variant, request (prompt, size, seed if any), date, cost, catalog entry, QA report,
  provenance marker (Gemini embeds SynthID; others not documented in the sourced pages → `null`).
- Paid calls only after per-run approval (CLAUDE.md §2). Draft at low quality/size; spend on finals.

## 7. Library hygiene
- `sources.yaml` entries older than 30 days are re-verified before a paid run (`python3 -m studio.visual.adapters stale`).
- A catalog entry moves `draft → validated_offline → approved` only with evidence (QA report + approval). Failures are added to
  `known_failures` — the library learns from every rejection.
- Measured performance (CTR, retention) is attached only from Metricool/YouTube data, never estimated.
