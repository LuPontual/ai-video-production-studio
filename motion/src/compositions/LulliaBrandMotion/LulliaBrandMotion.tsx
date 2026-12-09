/**
 * Test C — premium brand motion (master composition) and Test E — the same master rendered to
 * 16:9, 9:16 and 1:1 by changing only the `aspect` prop. Layout is derived from the frame size
 * (type scale from the short side, platform safe areas from config/qa-thresholds.yaml), never duplicated per format.
 *
 * Direction: editorial restraint. One typeface pair (official Bodoni Moda + Jost), one accent (latão),
 * slow eased reveals through masks, no particles, no glow, no camera shake.
 */
import React from "react";
import { AbsoluteFill, Audio, Easing, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { z } from "zod";
import { LULLIA, useLulliaFonts } from "../../brand/lullia";
import { LulliaLockup } from "../../brand/Logo";

export const ASPECTS = {
  "16:9": { width: 1920, height: 1080, safe: { top: 0.05, bottom: 0.08, left: 0.05, right: 0.05 } },
  "9:16": { width: 1080, height: 1920, safe: { top: 0.1, bottom: 0.2, left: 0.06, right: 0.12 } },
  "1:1": { width: 1080, height: 1080, safe: { top: 0.05, bottom: 0.08, left: 0.05, right: 0.05 } },
} as const;

export const lulliaBrandMotionSchema = z.object({
  aspect: z.enum(["16:9", "9:16", "1:1"]),
  statement: z.tuple([z.string(), z.string()]),
  counterpoint: z.tuple([z.string(), z.string()]),
  pillars: z.array(z.string()).min(2).max(4),
  descriptor: z.string(),
  url: z.string(),
  audio: z.string().nullable(),
  /** Total length; cue times scale proportionally from the 12 s reference timeline. */
  durationS: z.number().min(8).max(30).default(12),
});
export type LulliaBrandMotionProps = z.infer<typeof lulliaBrandMotionSchema>;

export const BRAND_MOTION_TIMELINE = { durationS: 12, cues: [0.2, 3.6, 7.2, 9.6] } as const;

export const defaultLulliaBrandMotionProps: LulliaBrandMotionProps = {
  aspect: "9:16",
  statement: ["A inteligência artificial", "já participa das decisões."],
  counterpoint: ["A diferença está", "em como ela é conduzida."],
  pillars: ["Estratégia", "Método", "Responsabilidade"],
  descriptor: "Estratégia de IA e transformação de negócios",
  url: "lullia.com.br",
  audio: "brands/lullia/audio/test-c-sound.wav",
  durationS: 12,
};

const C = LULLIA.colors;
const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const outExpo = Easing.bezier(0.16, 1, 0.3, 1);

/** Line revealed by a rising mask (text slides up inside a clipped box). */
const MaskLine: React.FC<{ text: string; startS: number; size: number; italic?: boolean; color?: string }> = ({ text, startS, size, italic, color = C.osso }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const p = interpolate(frame, [startS * fps, (startS + 1.1) * fps], [0, 1], { ...clamp, easing: outExpo });
  return (
    <div style={{ overflow: "hidden", paddingBottom: size * 0.12 }}>
      <div style={{ transform: `translateY(${(1 - p) * 110}%)`, fontFamily: LULLIA.fonts.display, fontStyle: italic ? "italic" : "normal", fontWeight: 400, fontSize: size, lineHeight: 1.08, color, letterSpacing: "-0.005em" }}>{text}</div>
    </div>
  );
};

/** Fades a whole block out over the last `outS` seconds of its window. */
const Window: React.FC<{ fromS: number; toS: number; outS?: number; children: React.ReactNode; style?: React.CSSProperties }> = ({ fromS, toS, outS = 0.5, children, style }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (frame < fromS * fps || frame >= toS * fps) return null;
  const o = interpolate(frame, [(toS - outS) * fps, toS * fps], [1, 0], { ...clamp, easing: Easing.in(Easing.quad) });
  return <AbsoluteFill style={{ opacity: o, ...style }}>{children}</AbsoluteFill>;
};

export const LulliaBrandMotion: React.FC<LulliaBrandMotionProps> = (p) => {
  useLulliaFonts();
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const a = ASPECTS[p.aspect];
  const short = Math.min(width, height);
  const vertical = height > width;
  // Pillars stack whenever the frame is not clearly landscape (9:16 and 1:1); one row only in 16:9.
  const stacked = width / height < 1.3;
  const pad = { top: a.safe.top * height, bottom: a.safe.bottom * height, left: Math.max(a.safe.left * width, short * 0.08), right: Math.max(a.safe.right * width, short * 0.08) };
  const display = short * (vertical ? 0.082 : stacked ? 0.078 : 0.088);
  const k = (p.durationS ?? BRAND_MOTION_TIMELINE.durationS) / BRAND_MOTION_TIMELINE.durationS;
  const [c0, c1, c2, c3] = BRAND_MOTION_TIMELINE.cues.map((c) => +(c * k).toFixed(3));
  const total = p.durationS ?? BRAND_MOTION_TIMELINE.durationS;

  // Hairline that persists through the piece: grows on c0, contracts before the signature.
  const ruleW = interpolate(frame, [c0 * fps, (c0 + 1.4) * fps, (c3 - 0.6) * fps, c3 * fps], [0, short * 0.18, short * 0.18, 0], { ...clamp, easing: outExpo });
  // Very slow light drift on the background (3% luminance range) — keeps the frame alive without motion noise.
  const drift = interpolate(frame, [0, total * fps], [28, 40]);

  const textBlock: React.CSSProperties = { padding: `${pad.top}px ${pad.right}px ${pad.bottom}px ${pad.left}px`, justifyContent: "center" };

  return (
    <AbsoluteFill style={{ background: `radial-gradient(${vertical ? "140% 80%" : "90% 120%"} at ${drift}% 38%, ${C.nero2} 0%, ${C.nero} 52%, ${C.black} 100%)` }}>
      {p.audio ? <Audio src={staticFile(p.audio)} /> : null}

      <Window fromS={0} toS={c1}>
        <AbsoluteFill style={textBlock}>
          <div style={{ height: 2, width: ruleW, background: C.latao, marginBottom: display * 0.55 }} />
          <MaskLine text={p.statement[0]} startS={c0 + 0.35} size={display} />
          <MaskLine text={p.statement[1]} startS={c0 + 0.75} size={display} italic color={C.lataoL} />
        </AbsoluteFill>
      </Window>

      <Window fromS={c1} toS={c2}>
        <AbsoluteFill style={textBlock}>
          <div style={{ height: 2, width: ruleW, background: C.latao, marginBottom: display * 0.55 }} />
          <MaskLine text={p.counterpoint[0]} startS={c1 + 0.1} size={display} />
          <MaskLine text={p.counterpoint[1]} startS={c1 + 0.5} size={display} italic color={C.lataoL} />
        </AbsoluteFill>
      </Window>

      <Window fromS={c2} toS={c3} outS={0.4}>
        <AbsoluteFill style={{ ...textBlock, alignItems: stacked ? "flex-start" : "center" }}>
          <div style={{ display: "flex", flexDirection: stacked ? "column" : "row", alignItems: stacked ? "flex-start" : "center", gap: stacked ? short * 0.035 : short * 0.05 }}>
            {p.pillars.map((w, i) => {
              const s = c2 + 0.15 + i * 0.45;
              const o = interpolate(frame, [s * fps, (s + 0.7) * fps], [0, 1], { ...clamp, easing: outExpo });
              const track = interpolate(o, [0, 1], [0.6, 0.34]);
              return (
                <React.Fragment key={w}>
                  {i > 0 && !stacked ? <div style={{ width: 6, height: 6, borderRadius: 3, background: C.latao, opacity: o }} /> : null}
                  <div style={{ opacity: o, fontFamily: LULLIA.fonts.sans, fontWeight: 300, fontSize: short * 0.036, letterSpacing: `${track}em`, textTransform: "uppercase", color: C.osso }}>{w}</div>
                </React.Fragment>
              );
            })}
          </div>
        </AbsoluteFill>
      </Window>

      <Window fromS={c3} toS={total + 1} outS={0.01}>
        <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", gap: short * 0.045, padding: `${pad.top}px ${pad.right}px ${pad.bottom}px ${pad.left}px` }}>
          {(() => {
            const r = interpolate(frame, [c3 * fps, (c3 + 1.2) * fps], [0, 1], { ...clamp, easing: outExpo });
            const sub = interpolate(frame, [(c3 + 0.7) * fps, (c3 + 1.5) * fps], [0, 1], { ...clamp, easing: outExpo });
            return (
              <>
                <div style={{ transform: `translateY(${(1 - r) * 18}px)` }}>
                  <LulliaLockup height={short * 0.085} reveal={r} />
                </div>
                <div style={{ height: 1, width: short * 0.24 * sub, background: C.latao, opacity: 0.8 }} />
                <div style={{ opacity: sub, fontFamily: LULLIA.fonts.sans, fontWeight: 300, fontSize: short * 0.026, letterSpacing: "0.06em", color: C.pedra, textAlign: "center" }}>{p.descriptor}</div>
                <div style={{ opacity: sub, fontFamily: LULLIA.fonts.sans, fontWeight: 400, fontSize: short * 0.02, letterSpacing: "0.32em", textTransform: "uppercase", color: C.pedra }}>{p.url}</div>
              </>
            );
          })()}
        </AbsoluteFill>
      </Window>
    </AbsoluteFill>
  );
};
