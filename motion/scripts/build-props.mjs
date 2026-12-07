#!/usr/bin/env node
/**
 * Build VerticalReel props from a Reel Doctor performance brief + brand tokens.
 *
 *   node scripts/build-props.mjs --brief <performance_brief.json> --job-id <id> [--mode preview|overlay] --out <props.json>
 *
 * Rules (CLAUDE.md §6, docs/specs/performance-loop.md):
 *  - Exactly one brand: taken from brief.brand; assets only from brands/<brand>/.
 *  - Brand values are read from brands/<brand>/brand.yaml. If the brand has not supplied official colors,
 *    a neutral non-brand palette is used and props.brand.isPlaceholder = true (renders a PREVIEW badge).
 *  - Logos are used as-is from brands/<brand>/logos/ (staged into motion/public). Never generated.
 *  - On-screen text comes only from the brief (hook.on_screen_text, beats[].line/items, cta.text).
 * Exit 0 = ok (warnings printed), 1 = validation error, 2 = usage error.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";

const MOTION = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const REPO = path.resolve(MOTION, "..");
const BRANDS = ["lullia", "personal-brand", "cozy-dreamy-night", "surf-pontual"];
const NEUTRAL = { background: "#0E0F12", text: "#F4F4F2", muted: "#9A9CA3", accent: "#F4F4F2" };
const SYSTEM_FONT = "Liberation Sans, Arial, Helvetica, sans-serif";

const { values: a } = parseArgs({
  options: {
    brief: { type: "string" },
    "job-id": { type: "string" },
    mode: { type: "string", default: "preview" },
    out: { type: "string" },
  },
});
if (!a.brief || !a["job-id"] || !a.out || !["preview", "overlay"].includes(a.mode)) {
  console.error("usage: build-props.mjs --brief BRIEF.json --job-id ID [--mode preview|overlay] --out PROPS.json");
  process.exit(2);
}

const errors = [];
const warnings = [];
const brief = JSON.parse(fs.readFileSync(a.brief, "utf8"));
const brandId = brief.brand;
if (!BRANDS.includes(brandId)) {
  console.error(JSON.stringify({ error: `unknown brand '${brandId}'` }));
  process.exit(1);
}

/** Minimal reader for the flat `section:\n  key: value` blocks of brand.yaml (no YAML dependency approved). */
function yamlSection(text, section) {
  const out = {};
  const m = text.match(new RegExp(`^${section}:[^\\n]*\\n((?:[ \\t]+[^\\n]*\\n?)*)`, "m"));
  if (!m) return out;
  for (const line of m[1].split("\n")) {
    const kv = line.match(/^\s+([a-z_]+):\s*(.*?)\s*(#.*)?$/);
    if (!kv) continue;
    let v = kv[2].replace(/^["']|["']$/g, "");
    out[kv[1]] = v === "" || v === "null" ? null : v;
  }
  return out;
}

const brandYaml = fs.readFileSync(path.join(REPO, "brands", brandId, "brand.yaml"), "utf8");
const colors = yamlSection(brandYaml, "colors");
const logos = yamlSection(brandYaml, "logos");

// Token mapping (assumption to be confirmed per brand): primary → background, text_on_dark → text,
// secondary → muted, accent → accent. All four must be official values, otherwise the neutral palette is used.
const mapped = { background: colors.primary, text: colors.text_on_dark, muted: colors.secondary, accent: colors.accent };
const official = Object.values(mapped).every((v) => typeof v === "string" && /^#[0-9a-fA-F]{6}$/.test(v));
if (!official) warnings.push(`brand '${brandId}': official colors not supplied in brand.yaml → neutral placeholder palette (PREVIEW badge)`);

// Fonts: official font files are not loaded yet (typography.*.file is null for every brand) → system stack.
warnings.push("fonts: official brand fonts not supplied → system font stack");

let logo = null;
if (logos.primary) {
  const src = path.resolve(REPO, "brands", brandId, logos.primary);
  if (!src.startsWith(path.join(REPO, "brands", brandId, "logos") + path.sep)) {
    errors.push(`logo path escapes brands/${brandId}/logos: ${logos.primary}`);
  } else if (!fs.existsSync(src)) {
    warnings.push(`logo declared but file missing (binaries are git-ignored): ${logos.primary} → no logo rendered`);
  } else {
    const rel = path.posix.join("brands", brandId, path.basename(src));
    fs.mkdirSync(path.join(MOTION, "public", "brands", brandId), { recursive: true });
    fs.copyFileSync(src, path.join(MOTION, "public", rel)); // staged copy; original untouched
    logo = rel;
  }
}

// Beats
const parseT = (t) => {
  const m = String(t).match(/^\s*([\d.]+)\s*-\s*([\d.]+)\s*$/);
  return m ? [Number(m[1]), Number(m[2])] : null;
};
const ctaKeyword = (text) => {
  if (!text) return null;
  const m = text.match(/\b([A-ZÀ-Ý0-9]{2,})\b/u);
  return m ? m[1] : null;
};
const beats = [];
for (const b of brief.beats ?? []) {
  const t = parseT(b.t);
  if (!t) { errors.push(`beat with unparseable t='${b.t}'`); continue; }
  const [startS, endS] = t;
  const note = b.source ?? null;
  switch (b.type) {
    case "hook":
      if (!brief.hook?.on_screen_text) { errors.push("hook beat present but hook.on_screen_text missing"); break; }
      beats.push({ type: "hook", startS, endS, text: brief.hook.on_screen_text, footageNote: note });
      break;
    case "cta":
      if (!brief.cta?.text) { errors.push("cta beat present but cta.text missing"); break; }
      beats.push({ type: "cta", startS, endS, text: brief.cta.text, keyword: brief.cta.type === "comment_keyword" || brief.cta.type === "dm_keyword" ? ctaKeyword(brief.cta.text) : null, footageNote: note });
      break;
    default:
      if (Array.isArray(b.items) && b.items.length) beats.push({ type: "list", startS, endS, items: b.items, footageNote: note });
      else if (b.line) beats.push({ type: "line", startS, endS, text: b.line, footageNote: note });
      else beats.push({ type: "footage", startS, endS, footageNote: note ?? b.type });
  }
}
if (!beats.length && brief.hook?.on_screen_text) {
  beats.push({ type: "hook", startS: 0, endS: brief.hook.window_s ?? 2, text: brief.hook.on_screen_text, footageNote: brief.hook.first_frame ?? null });
}
if (!beats.length) errors.push("no beats derivable from brief");

// Brief constraints → checks
const durationS = brief.pacing?.target_duration_s ?? Math.max(...beats.map((b) => b.endS));
const maxBeat = brief.pacing?.max_beat_s;
const hookBeat = beats.find((b) => b.type === "hook");
if (hookBeat && brief.hook?.window_s != null && hookBeat.endS > brief.hook.window_s + 1e-6)
  warnings.push(`hook beat ends at ${hookBeat.endS}s, beyond hook.window_s=${brief.hook.window_s}`);
if (maxBeat) for (const b of beats) if (b.endS - b.startS > maxBeat && b.type !== "list")
  warnings.push(`beat ${b.type} ${b.startS}-${b.endS}s exceeds pacing.max_beat_s=${maxBeat}s (needs internal cuts in the edit)`);
if (brief.cta?.placement_s != null) {
  const c = beats.find((b) => b.type === "cta");
  if (c && Math.abs(c.startS - brief.cta.placement_s) > 0.5) warnings.push(`cta beat starts at ${c.startS}s, brief placement_s=${brief.cta.placement_s}s`);
}
for (let i = 1; i < beats.length; i++) if (beats[i].startS < beats[i - 1].endS - 1e-6) errors.push(`beats overlap at ${beats[i].startS}s`);
if (Math.max(...beats.map((b) => b.endS)) > durationS + 1e-6) errors.push(`beats exceed durationS=${durationS}`);

// Safe area from config/qa-thresholds.yaml
const qaYaml = fs.readFileSync(path.join(REPO, "config", "qa-thresholds.yaml"), "utf8");
const sm = qaYaml.match(/vertical_1080:\s*\{\s*top:\s*([\d.]+),\s*bottom:\s*([\d.]+),\s*left:\s*([\d.]+),\s*right:\s*([\d.]+)\s*\}/);
if (!sm) errors.push("safe_area.vertical_1080 not found in config/qa-thresholds.yaml");
const safeArea = sm ? { top: +sm[1], bottom: +sm[2], left: +sm[3], right: +sm[4] } : null;

if (errors.length) {
  console.error(JSON.stringify({ ok: false, errors, warnings }, null, 2));
  process.exit(1);
}

const props = {
  jobId: a["job-id"],
  mode: a.mode,
  durationS,
  brand: {
    id: brandId,
    isPlaceholder: !official,
    colors: official ? mapped : NEUTRAL,
    fonts: { heading: SYSTEM_FONT, body: SYSTEM_FONT },
    logo,
  },
  beats,
  safeArea,
  meta: {
    briefRef: path.relative(REPO, path.resolve(a.brief)),
    hypotheses: (brief.hypotheses_tested ?? []).map((h) => h.id),
    experimentId: brief.experiment_id ?? null,
  },
};
fs.mkdirSync(path.dirname(path.resolve(a.out)), { recursive: true });
fs.writeFileSync(a.out, JSON.stringify(props, null, 2) + "\n");
console.log(JSON.stringify({ ok: true, out: a.out, beats: beats.length, durationS, warnings }, null, 2));
