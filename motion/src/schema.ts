import { z } from "zod";

/**
 * Props contract for VerticalReel.
 *
 * Props are produced by scripts/build-props.mjs from (a) the job's performance_brief.json
 * (Reel Doctor pre-flight, schemas/performance-brief.schema.json) and (b) resolved brand tokens
 * from brands/<brand_id>/brand.yaml. Templates never embed brand values directly.
 */

const hex = z.string().regex(/^#[0-9a-fA-F]{6}$/);

export const brandTokensSchema = z.object({
  id: z.enum(["lullia", "personal-brand", "cozy-dreamy-night", "surf-pontual"]),
  /** true when the brand has not supplied official tokens yet; a visible PREVIEW badge is rendered. */
  isPlaceholder: z.boolean(),
  colors: z.object({
    background: hex,
    text: hex,
    muted: hex,
    accent: hex,
  }),
  fonts: z.object({
    heading: z.string(),
    body: z.string(),
  }),
  /** Official logo file, relative to motion/public (staged copy of brands/<id>/logos/*). Never generated. */
  logo: z.string().nullable(),
});

export const beatSchema = z.discriminatedUnion("type", [
  z.object({ type: z.literal("hook"), startS: z.number(), endS: z.number(), text: z.string().max(60), footageNote: z.string().nullable() }),
  z.object({ type: z.literal("footage"), startS: z.number(), endS: z.number(), footageNote: z.string() }),
  z.object({ type: z.literal("line"), startS: z.number(), endS: z.number(), text: z.string(), footageNote: z.string().nullable() }),
  z.object({ type: z.literal("list"), startS: z.number(), endS: z.number(), items: z.array(z.string()).min(1).max(5), footageNote: z.string().nullable() }),
  z.object({ type: z.literal("cta"), startS: z.number(), endS: z.number(), text: z.string(), keyword: z.string().nullable(), footageNote: z.string().nullable() }),
]);

export const verticalReelSchema = z.object({
  jobId: z.string(),
  /** "preview" = full frame with footage-slot markers; "overlay" = transparent background, for ProRes 4444 compositing. */
  mode: z.enum(["preview", "overlay"]),
  durationS: z.number().positive().max(180),
  brand: brandTokensSchema,
  beats: z.array(beatSchema).min(1),
  /** Safe area as fractions of the frame (config/qa-thresholds.yaml → safe_area.vertical_1080). */
  safeArea: z.object({ top: z.number(), bottom: z.number(), left: z.number(), right: z.number() }),
  /** Traceability only; not rendered. */
  meta: z.object({
    briefRef: z.string().nullable(),
    hypotheses: z.array(z.string()),
    experimentId: z.string().nullable(),
  }),
});

export type VerticalReelProps = z.infer<typeof verticalReelSchema>;
export type Beat = z.infer<typeof beatSchema>;
export type BrandTokens = z.infer<typeof brandTokensSchema>;

/** Studio default props (neutral, placeholder brand). Real renders always pass --props. */
export const defaultVerticalReelProps: VerticalReelProps = {
  jobId: "studio-default",
  mode: "preview",
  durationS: 8,
  brand: {
    id: "personal-brand",
    isPlaceholder: true,
    colors: { background: "#0E0F12", text: "#F4F4F2", muted: "#9A9CA3", accent: "#F4F4F2" },
    fonts: { heading: "Liberation Sans, Arial, Helvetica, sans-serif", body: "Liberation Sans, Arial, Helvetica, sans-serif" },
    logo: null,
  },
  beats: [
    { type: "hook", startS: 0, endS: 2.5, text: "Texto do gancho aqui.", footageNote: null },
    { type: "list", startS: 2.5, endS: 6, items: ["Primeiro ponto", "Segundo ponto", "Terceiro ponto"], footageNote: null },
    { type: "cta", startS: 6, endS: 8, text: "Comente PALAVRA.", keyword: "PALAVRA", footageNote: null },
  ],
  safeArea: { top: 0.1, bottom: 0.2, left: 0.06, right: 0.12 },
  meta: { briefRef: null, hypotheses: [], experimentId: null },
};
