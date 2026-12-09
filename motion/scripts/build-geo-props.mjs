#!/usr/bin/env node
/** Builds GeoNarratedReel props from jobs/<id>/timeline.json (measured narration) + jobs/<id>/copy.json. */
import fs from "node:fs";
import path from "node:path";
const [job, out] = process.argv.slice(2);
if (!job || !out) { console.error("usage: build-geo-props.mjs JOB_DIR OUT.json"); process.exit(2); }
const tl = JSON.parse(fs.readFileSync(path.join(job, "timeline.json"), "utf8"));
const copy = JSON.parse(fs.readFileSync(path.join(job, "copy.json"), "utf8"));
const props = {
  durationS: tl.durationS,
  segments: tl.segments.map(({ id, beat, pt, en, startS, endS }) => ({ id, beat, pt, en, startS, endS })),
  ...copy,
};
fs.writeFileSync(out, JSON.stringify(props, null, 1));
console.log(JSON.stringify({ out, durationS: props.durationS, segments: props.segments.length }));
