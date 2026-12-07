/**
 * Test D — Cozy Dreams immersive night pilot (brand: cozy-dreamy-night). 1920x1080, 24 fps, locked camera.
 *
 * Seamless-loop contract: every animated value is a periodic function of t with period `loopS`
 * (integer harmonics only), so frame N and frame N + loopS*fps are identical and the loop can be
 * repeated by stream copy for long-form masters. Checked by scripts/verify-loop.py.
 *
 * Layers (all procedural, no generative AI): fire flicker on the fireplace region, warm light spill on the floor,
 * snowfall clipped to the window, slow tree-light breathing. No text, no stars (channel manual).
 */
import React, { useMemo } from "react";
import { AbsoluteFill, Audio, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { z } from "zod";

const rect = z.object({ x: z.number(), y: z.number(), w: z.number(), h: z.number() });

export const cozyNightLoopSchema = z.object({
  image: z.string(),
  loopS: z.number().positive(),
  durationS: z.number().positive(),
  regions: z.object({ fire: rect, window: rect, tree: rect.nullable() }),
  intensity: z.object({ fire: z.number().min(0).max(1), snow: z.number().min(0).max(1), tree: z.number().min(0).max(1) }),
  audio: z.array(z.object({ src: z.string(), gainDb: z.number(), role: z.string() })),
  audioFadeS: z.number().min(0),
  seed: z.number().int(),
});
export type CozyNightLoopProps = z.infer<typeof cozyNightLoopSchema>;

export const defaultCozyNightLoopProps: CozyNightLoopProps = {
  image: "brands/cozy-dreamy-night/images/midnight_manhattan_001_lowres.png",
  loopS: 10,
  durationS: 30,
  regions: { fire: { x: 0, y: 465, w: 370, h: 175 }, window: { x: 430, y: 0, w: 1080, h: 630 }, tree: { x: 1560, y: 0, w: 360, h: 705 } },
  intensity: { fire: 0.6, snow: 0.55, tree: 0.4 },
  audio: [
    { src: "brands/cozy-dreamy-night/audio/piano_original_40s.mp3", gainDb: 0, role: "music" },
    { src: "brands/cozy-dreamy-night/audio/lareira_original_40s.mp3", gainDb: -10, role: "fireplace" },
  ],
  audioFadeS: 3,
  seed: 7,
};

/** Deterministic PRNG (mulberry32). */
const rng = (seed: number) => () => {
  seed |= 0; seed = (seed + 0x6d2b79f5) | 0;
  let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};

export const CozyNightLoop: React.FC<CozyNightLoopProps> = (p) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const loopFrames = Math.round(p.loopS * fps);
  const ph = ((frame % loopFrames) / loopFrames) * 2 * Math.PI; // loop phase, 0..2π
  const { fire, window: win, tree } = p.regions;

  // Fire: integer harmonics of the loop (5, 11, 17, 29 cycles per loop) → irregular-looking but exactly periodic.
  const flick = 0.5 * Math.sin(5 * ph + 0.3) + 0.3 * Math.sin(11 * ph + 1.7) + 0.2 * Math.sin(17 * ph + 4.1) + 0.12 * Math.sin(29 * ph + 2.2);
  const fireGain = 1 + p.intensity.fire * 0.22 * flick;
  const spill = 0.1 + p.intensity.fire * 0.08 * (0.6 * Math.sin(5 * ph + 0.3) + 0.4 * Math.sin(11 * ph + 1.7));
  const treeGain = 1 + p.intensity.tree * 0.08 * Math.sin(2 * ph + 0.8);

  const flakes = useMemo(() => {
    const r = rng(p.seed);
    const n = Math.round(260 * p.intensity.snow);
    return Array.from({ length: n }, () => ({
      x: r(), y0: r(), cycles: 1 + Math.floor(r() * 3), // falls 1–3 window heights per loop
      sway: 4 + r() * 10, swayK: 1 + Math.floor(r() * 3), phase: r() * Math.PI * 2,
      size: 1.4 + r() * 2.6, alpha: 0.35 + r() * 0.45,
    }));
  }, [p.seed, p.intensity.snow]);

  const ellipse = (cx: number, cy: number, rx: number, ry: number) => `radial-gradient(ellipse ${rx}px ${ry}px at ${cx}px ${cy}px, #000 0%, rgba(0,0,0,0.6) 45%, transparent 100%)`;
  const fireMask = ellipse(fire.x + fire.w / 2, fire.y + fire.h * 0.62, fire.w * 0.62, fire.h * 0.55);
  const floorMask = ellipse(fire.x + fire.w * 0.55, fire.y + fire.h * 1.55, fire.w * 1.1, fire.h * 0.9);

  const fadeFrames = Math.round(p.audioFadeS * fps);
  const vol = (f: number, gainDb: number) =>
    Math.pow(10, gainDb / 20) * interpolate(f, [0, fadeFrames, durationInFrames - fadeFrames, durationInFrames], [0, 1, 1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  return (
    <AbsoluteFill style={{ background: "#000" }}>
      {p.audio.map((a) => (
        <Audio key={a.src} src={staticFile(a.src)} volume={(f) => vol(f, a.gainDb)} />
      ))}
      <Img src={staticFile(p.image)} style={{ width: "100%", height: "100%", objectFit: "cover" }} />

      {/* Fire flicker: a brightened copy of the plate, revealed only through the fireplace mask. */}
      <Img src={staticFile(p.image)} style={{ position: "absolute", inset: 0, width: "100%", height: "100%", objectFit: "cover", filter: `brightness(${fireGain}) saturate(${1 + 0.15 * (fireGain - 1)})`, WebkitMaskImage: fireMask, maskImage: fireMask, opacity: 0.9 }} />
      {/* Warm light spill on travertine/floor, breathing with the flames. */}
      <AbsoluteFill style={{ background: "#ff9a3c", mixBlendMode: "soft-light", opacity: spill, WebkitMaskImage: floorMask, maskImage: floorMask }} />

      {tree ? (
        <Img src={staticFile(p.image)} style={{ position: "absolute", inset: 0, width: "100%", height: "100%", objectFit: "cover", filter: `brightness(${treeGain})`, clipPath: `inset(${tree.y}px ${1920 - tree.x - tree.w}px ${1080 - tree.y - tree.h}px ${tree.x}px)` }} />
      ) : null}

      {/* Snow, clipped to the window: each flake moves an integer number of window heights per loop. */}
      <div style={{ position: "absolute", left: win.x, top: win.y, width: win.w, height: win.h, overflow: "hidden" }}>
        {flakes.map((f, i) => {
          const y = ((f.y0 + (f.cycles * frame) / loopFrames) % 1) * (win.h + 20) - 10;
          const x = f.x * win.w + f.sway * Math.sin(f.swayK * ph + f.phase);
          return <div key={i} style={{ position: "absolute", left: x, top: y, width: f.size, height: f.size, borderRadius: "50%", background: "#eef3ff", opacity: f.alpha, filter: "blur(0.6px)" }} />;
        })}
      </div>
    </AbsoluteFill>
  );
};
