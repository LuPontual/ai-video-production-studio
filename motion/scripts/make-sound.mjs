#!/usr/bin/env node
/**
 * Original, deterministic sound design for the LULLIA tests (no third-party audio, no licences needed).
 * Writes a 48 kHz stereo 16-bit WAV: a soft sustained pad (A major add9, low-passed by construction)
 * plus a short tuned "hit" (bell partials + low body) starting exactly on each cue.
 *
 *   node scripts/make-sound.mjs --duration 12 --cues 0.3,3.2,5.3 --out public/brands/lullia/audio/x.wav [--pad 0.18] [--hit 0.5]
 */
import fs from "node:fs";
import path from "node:path";
import { parseArgs } from "node:util";

const { values: a } = parseArgs({ options: { duration: { type: "string" }, cues: { type: "string", default: "" }, out: { type: "string" }, pad: { type: "string", default: "0.16" }, hit: { type: "string", default: "0.45" } } });
if (!a.duration || !a.out) { console.error("usage: make-sound.mjs --duration S --cues a,b,c --out OUT.wav"); process.exit(2); }

const SR = 48000;
const dur = Number(a.duration);
const cues = a.cues ? a.cues.split(",").map(Number) : [];
const N = Math.round(dur * SR);
const L = new Float32Array(N), R = new Float32Array(N);
const TAU = 2 * Math.PI;
const padNotes = [110, 164.81, 220, 246.94, 277.18]; // A2 E3 A3 B3 C#4
const padAmp = Number(a.pad), hitAmp = Number(a.hit);

for (let i = 0; i < N; i++) {
  const t = i / SR;
  const env = Math.min(1, t / 1.2) * Math.min(1, (dur - t) / 1.5);
  let l = 0, r = 0;
  padNotes.forEach((f, k) => {
    const trem = 0.75 + 0.25 * Math.sin(TAU * (0.11 + 0.03 * k) * t + k);
    const s = Math.sin(TAU * f * t + k * 0.7) * trem / (1 + k * 0.6);
    l += s * (k % 2 ? 0.8 : 1); r += s * (k % 2 ? 1 : 0.8);
  });
  l *= padAmp * env * 0.35; r *= padAmp * env * 0.35;
  for (const c of cues) {
    const d = t - c;
    if (d < 0 || d > 2.5) continue;
    const attack = Math.min(1, d / 0.004); // 4 ms attack: onset is sample-accurate
    const bell = (Math.sin(TAU * 880 * d) * Math.exp(-d * 2.2) + 0.5 * Math.sin(TAU * 1318.5 * d) * Math.exp(-d * 3.1) + 0.25 * Math.sin(TAU * 2637 * d) * Math.exp(-d * 6));
    const body = Math.sin(TAU * 73.4 * d) * Math.exp(-d * 14) * 0.9;
    const h = hitAmp * attack * (bell * 0.55 + body);
    l += h; r += h;
  }
  L[i] = l; R[i] = r;
}
let peak = 0;
for (let i = 0; i < N; i++) peak = Math.max(peak, Math.abs(L[i]), Math.abs(R[i]));
const g = peak > 0.89 ? 0.89 / peak : 1;
const buf = Buffer.alloc(44 + N * 4);
buf.write("RIFF", 0); buf.writeUInt32LE(36 + N * 4, 4); buf.write("WAVE", 8); buf.write("fmt ", 12);
buf.writeUInt32LE(16, 16); buf.writeUInt16LE(1, 20); buf.writeUInt16LE(2, 22); buf.writeUInt32LE(SR, 24);
buf.writeUInt32LE(SR * 4, 28); buf.writeUInt16LE(4, 32); buf.writeUInt16LE(16, 34); buf.write("data", 36); buf.writeUInt32LE(N * 4, 40);
for (let i = 0; i < N; i++) {
  buf.writeInt16LE(Math.round(Math.max(-1, Math.min(1, L[i] * g)) * 32767), 44 + i * 4);
  buf.writeInt16LE(Math.round(Math.max(-1, Math.min(1, R[i] * g)) * 32767), 46 + i * 4);
}
fs.mkdirSync(path.dirname(path.resolve(a.out)), { recursive: true });
fs.writeFileSync(a.out, buf);
console.log(JSON.stringify({ out: a.out, durationS: dur, cues, sampleRate: SR, gain: g }));
