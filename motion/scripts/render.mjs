#!/usr/bin/env node
/**
 * MotionRenderer — Remotion implementation (ADR-003).
 *
 *   node scripts/render.mjs --props PROPS.json --out jobs/<id>/renders/vNNN/<name>.mp4 [--composition VerticalReel] [--qa]
 *
 * - Validates props against the composition schema (zod) and enforces brand isolation for assets.
 * - Resolves a headless browser: $REMOTION_BROWSER_EXECUTABLE → Remotion's bundled browser (if already
 *   downloaded) → local chrome-headless-shell (Playwright cache). Remotion's download host is blocked in the
 *   cloud sandbox, so the third path is the one used there.
 * - preview mode → H.264 MP4 (preset vertical_1080); overlay mode → ProRes 4444 MOV with alpha (overlay_prores4444).
 * - Writes <out>.render.json (versions, settings, hashes) and, with --qa, runs studio/core/qa.py.
 * Exit 0 = rendered (and QA passed if requested), 1 = validation/QA failure, 2 = usage/runtime error.
 */
import { bundle } from "@remotion/bundler";
import { renderMedia, selectComposition } from "@remotion/renderer";
import { execFileSync, spawnSync } from "node:child_process";
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";

const MOTION = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const REPO = path.resolve(MOTION, "..");
const sha256 = (buf) => crypto.createHash("sha256").update(buf).digest("hex");
const pkgVersion = (name) => JSON.parse(fs.readFileSync(path.join(MOTION, "node_modules", name, "package.json"), "utf8")).version;

const { values: a } = parseArgs({
  options: {
    props: { type: "string" },
    out: { type: "string" },
    composition: { type: "string", default: "VerticalReel" },
    qa: { type: "boolean", default: false },
    concurrency: { type: "string" },
    loudness: { type: "string" },
    preset: { type: "string" },
  },
});
if (!a.props || !a.out) {
  console.error("usage: render.mjs --props PROPS.json --out OUT.(mp4|mov) [--composition VerticalReel] [--qa]");
  process.exit(2);
}

const propsRaw = fs.readFileSync(a.props);
const props = JSON.parse(propsRaw);

// Brand isolation: every asset referenced by props must live under brands/<brand.id>/ (staged in public/).
const brandId = props?.brand?.id;
for (const ref of [props?.brand?.logo].filter(Boolean)) {
  if (!ref.startsWith(`brands/${brandId}/`)) {
    console.error(JSON.stringify({ ok: false, error: `asset '${ref}' does not belong to brand '${brandId}'` }));
    process.exit(1);
  }
}

async function resolveBrowser() {
  if (process.env.REMOTION_BROWSER_EXECUTABLE) return { executable: process.env.REMOTION_BROWSER_EXECUTABLE, source: "env" };
  // Remotion's own browser, if `npx remotion browser ensure` already downloaded it (needs remotion.media).
  // Checked on disk rather than via ensureBrowser(), which would attempt a download and abort the process offline.
  const bundledRoot = path.join(MOTION, "node_modules", ".remotion", "chrome-headless-shell");
  const findBin = (dir, depth = 0) => {
    if (depth > 4 || !fs.existsSync(dir)) return null;
    for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
      const p = path.join(dir, e.name);
      if (e.isFile() && e.name === "chrome-headless-shell") return p;
      if (e.isDirectory()) { const r = findBin(p, depth + 1); if (r) return r; }
    }
    return null;
  };
  const bundledBin = findBin(bundledRoot); // an empty dir is left behind by a failed download
  if (bundledBin) return { executable: bundledBin, source: "remotion-bundled" };
  const roots = ["/opt/pw-browsers", path.join(os.homedir(), ".cache", "ms-playwright")];
  for (const root of roots) {
    if (!fs.existsSync(root)) continue;
    for (const d of fs.readdirSync(root).filter((x) => x.startsWith("chromium_headless_shell-")).sort().reverse()) {
      const p = path.join(root, d, "chrome-headless-shell-linux64", "chrome-headless-shell");
      if (fs.existsSync(p)) return { executable: p, source: "playwright-headless-shell" };
    }
  }
  throw new Error("No headless browser found. Set REMOTION_BROWSER_EXECUTABLE or allow remotion.media for `npx remotion browser ensure`.");
}

const overlay = props.mode === "overlay";
const outPath = path.resolve(a.out);
if (overlay && !outPath.endsWith(".mov")) { console.error("overlay mode renders ProRes 4444: use a .mov output"); process.exit(2); }
fs.mkdirSync(path.dirname(outPath), { recursive: true });

const t0 = Date.now();
const browser = await resolveBrowser();
const browserVersion = browser.executable ? execFileSync(browser.executable, ["--version"]).toString().trim() : "remotion-bundled";
const serveUrl = await bundle({ entryPoint: path.join(MOTION, "src", "index.ts"), publicDir: path.join(MOTION, "public") });

let composition;
try {
  composition = await selectComposition({ serveUrl, id: a.composition, inputProps: props, browserExecutable: browser.executable });
} catch (e) {
  console.error(JSON.stringify({ ok: false, stage: "selectComposition (schema validation)", error: String(e.message ?? e).slice(0, 2000) }));
  process.exit(1);
}

const settings = overlay
  ? { codec: "prores", proResProfile: "4444", pixelFormat: "yuva444p10le", imageFormat: "png" }
  : { codec: "h264", crf: 18, pixelFormat: "yuv420p", colorSpace: "bt709", x264Preset: "medium", imageFormat: "jpeg", jpegQuality: 92 };
const concurrency = a.concurrency ? Number(a.concurrency) : Math.max(1, os.cpus().length);

let lastPct = -10;
await renderMedia({
  serveUrl,
  composition,
  inputProps: props,
  outputLocation: outPath,
  browserExecutable: browser.executable,
  concurrency,
  overwrite: true,
  ...settings,
  onProgress: ({ progress }) => {
    const pct = Math.floor(progress * 100);
    if (pct >= lastPct + 10) { lastPct = pct; console.error(`render ${pct}%`); }
  },
});
let renderSeconds = (Date.now() - t0) / 1000;

// Optional loudness finishing pass (FFmpeg two-pass loudnorm, linear gain, video stream copied untouched).
const hasAudio = () => execFileSync("ffprobe", ["-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", outPath]).toString().trim() !== "";
let loudnessPass = null;
if (a.loudness && !overlay && hasAudio()) {
  const target = Number(a.loudness);
  const lnBase = `loudnorm=I=${target}:TP=-1.5:LRA=11`;
  const m = spawnSync("ffmpeg", ["-hide_banner", "-nostats", "-i", outPath, "-map", "0:a:0", "-af", `${lnBase}:print_format=json`, "-f", "null", "-"], { encoding: "utf8" });
  const j = JSON.parse(m.stderr.slice(m.stderr.lastIndexOf("{"), m.stderr.lastIndexOf("}") + 1));
  const filter = `${lnBase}:measured_I=${j.input_i}:measured_TP=${j.input_tp}:measured_LRA=${j.input_lra}:measured_thresh=${j.input_thresh}:offset=${j.target_offset}:linear=true`;
  const tmp = outPath.replace(/\.mp4$/, ".loudnorm.tmp.mp4");
  const args = ["-hide_banner", "-y", "-i", outPath, "-map", "0:v:0", "-map", "0:a:0", "-c:v", "copy", "-af", `${filter},atrim=0:${composition.durationInFrames / composition.fps}`, "-shortest", "-ar", "48000", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", tmp];
  execFileSync("ffmpeg", args, { stdio: ["ignore", "ignore", "pipe"] });
  fs.renameSync(tmp, outPath);
  loudnessPass = { target_lufs: target, measured_input: { I: j.input_i, TP: j.input_tp, LRA: j.input_lra }, ffmpeg_args: args.map((x) => (x === tmp ? "<out>" : x === outPath ? "<in>" : x)) };
  renderSeconds = (Date.now() - t0) / 1000;
}

const manifest = {
  rendered_at: new Date().toISOString(),
  job_id: props.jobId,
  brand: brandId,
  composition: { id: composition.id, width: composition.width, height: composition.height, fps: composition.fps, durationInFrames: composition.durationInFrames },
  settings: { ...settings, concurrency, mode: props.mode },
  loudness_pass: loudnessPass,
  tools: {
    node: process.version,
    remotion: pkgVersion("remotion"),
    "@remotion/renderer": pkgVersion("@remotion/renderer"),
    react: pkgVersion("react"),
    browser: { source: browser.source, executable: browser.executable, version: browserVersion },
  },
  inputs: { props: path.relative(REPO, path.resolve(a.props)), props_sha256: sha256(propsRaw), brief: props.meta?.briefRef ?? null, hypotheses: props.meta?.hypotheses ?? [] },
  output: { path: path.relative(REPO, outPath), sha256: sha256(fs.readFileSync(outPath)), bytes: fs.statSync(outPath).size },
  render_seconds: renderSeconds,
  license: { product: "Remotion", tier: "Free License (individual / ≤3 people) — eligibility to be confirmed per producing entity", license_key: null },
};
fs.writeFileSync(`${outPath}.render.json`, JSON.stringify(manifest, null, 2) + "\n");

let qaStatus = null;
if (a.qa) {
  const bySize = { "1080x1920": "vertical_1080", "1920x1080": "horizontal_1080", "1080x1080": "square_1080", "1080x1350": "portrait_4x5", "3840x2160": "horizontal_2160" };
  const preset = a.preset ?? bySize[`${composition.width}x${composition.height}`];
  if (!preset) { console.error(`no QA preset for ${composition.width}x${composition.height}; pass --preset`); process.exit(2); }
  const qaOut = `${outPath.replace(/\.(mp4|mov)$/, "")}.qa.json`;
  const args = [path.join(REPO, "studio", "core", "qa.py"), outPath, "--preset", preset, "--fps", String(composition.fps), "--expected-duration", String(composition.durationInFrames / composition.fps), "--out", qaOut];
  if (a.loudness) args.push("--loudness", a.loudness);
  if (!hasAudio()) args.push("--no-audio-ok");
  const r = spawnSync("python3", args, { encoding: "utf8" });
  qaStatus = r.status === 0 ? "pass" : "fail";
  process.stderr.write(r.stdout + r.stderr);
}

console.log(JSON.stringify({ ok: qaStatus !== "fail", output: manifest.output, render_seconds: renderSeconds, qa: qaStatus, browser: browser.source }, null, 2));
process.exit(qaStatus === "fail" ? 1 : 0);
