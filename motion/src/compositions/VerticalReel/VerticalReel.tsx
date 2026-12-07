import React from "react";
import {
  AbsoluteFill,
  Easing,
  Img,
  interpolate,
  Sequence,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import type { Beat, BrandTokens, VerticalReelProps } from "../../schema";

const W = 1080;
const H = 1920;

type Ctx = { brand: BrandTokens; mode: VerticalReelProps["mode"]; safe: VerticalReelProps["safeArea"] };

const fadeOut = (frame: number, total: number, fps: number) =>
  interpolate(frame, [total - Math.round(0.25 * fps), total], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

/** Word-by-word kinetic reveal. Words rise 24 px and fade in with a critically-damped spring. */
const KineticText: React.FC<{ text: string; size: number; color: string; font: string; weight: number; stagger: number; highlight?: string | null; accent: string }> = ({
  text, size, color, font, weight, stagger, highlight, accent,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const words = text.split(/\s+/).filter(Boolean);
  return (
    <div style={{ fontFamily: font, fontSize: size, fontWeight: weight, lineHeight: 1.08, letterSpacing: "-0.02em", color, display: "flex", flexWrap: "wrap", columnGap: "0.26em" }}>
      {words.map((w, i) => {
        const p = spring({ frame: frame - i * stagger, fps, config: { damping: 200, stiffness: 180, mass: 0.6 } });
        const isKey = highlight && w.replace(/[^\p{L}\p{N}]/gu, "") === highlight;
        return (
          <span key={i} style={{ display: "inline-block", opacity: p, transform: `translateY(${(1 - p) * 24}px)`, color: isKey ? accent : color, ...(isKey ? { textDecoration: "underline", textDecorationThickness: "0.08em", textUnderlineOffset: "0.14em" } : {}) }}>
            {w}
          </span>
        );
      })}
    </div>
  );
};

/** Preview-only marker for beats that will be covered by real footage in the edit. */
const FootageSlot: React.FC<{ note: string; ctx: Ctx }> = ({ note, ctx }) => {
  if (ctx.mode !== "preview") return null;
  const { safe, brand } = ctx;
  return (
    <AbsoluteFill style={{ padding: `${safe.top * H + 90}px ${safe.right * W}px 0 ${safe.left * W}px` }}>
      <div style={{ border: `2px dashed ${brand.colors.muted}`, borderRadius: 18, padding: "22px 26px", fontFamily: brand.fonts.body, fontSize: 28, lineHeight: 1.3, color: brand.colors.muted, maxWidth: 760 }}>
        <div style={{ fontSize: 22, letterSpacing: "0.14em", textTransform: "uppercase", marginBottom: 8 }}>Footage slot · real</div>
        {note}
      </div>
    </AbsoluteFill>
  );
};

const HookBeat: React.FC<{ beat: Extract<Beat, { type: "hook" }>; ctx: Ctx; frames: number }> = ({ beat, ctx, frames }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const { safe, brand } = ctx;
  return (
    <AbsoluteFill style={{ opacity: fadeOut(frame, frames, fps) }}>
      {beat.footageNote ? <FootageSlot note={beat.footageNote} ctx={ctx} /> : null}
      <AbsoluteFill style={{ justifyContent: "flex-end", padding: `0 ${safe.right * W}px ${safe.bottom * H + 120}px ${safe.left * W}px` }}>
        <KineticText text={beat.text} size={92} weight={800} color={brand.colors.text} font={brand.fonts.heading} stagger={3} accent={brand.colors.accent} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

const LineBeat: React.FC<{ beat: Extract<Beat, { type: "line" }>; ctx: Ctx; frames: number }> = ({ beat, ctx, frames }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const { safe, brand } = ctx;
  // Spread the line across the beat so reading pace follows narration (≈ even word timing).
  const words = beat.text.split(/\s+/).length;
  const stagger = Math.max(2, Math.min(8, Math.floor((frames * 0.6) / words)));
  return (
    <AbsoluteFill style={{ opacity: fadeOut(frame, frames, fps) }}>
      {beat.footageNote ? <FootageSlot note={beat.footageNote} ctx={ctx} /> : null}
      <AbsoluteFill style={{ justifyContent: "flex-end", padding: `0 ${safe.right * W}px ${safe.bottom * H + 40}px ${safe.left * W}px` }}>
        <KineticText text={beat.text} size={60} weight={700} color={brand.colors.text} font={brand.fonts.body} stagger={stagger} accent={brand.colors.accent} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

const ListBeat: React.FC<{ beat: Extract<Beat, { type: "list" }>; ctx: Ctx; frames: number }> = ({ beat, ctx, frames }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const { safe, brand } = ctx;
  const step = Math.floor((frames * 0.7) / beat.items.length);
  return (
    <AbsoluteFill style={{ opacity: fadeOut(frame, frames, fps), justifyContent: "center", padding: `${safe.top * H}px ${safe.right * W}px ${safe.bottom * H}px ${safe.left * W}px` }}>
      <div style={{ display: "flex", flexDirection: "column", gap: 54 }}>
        {beat.items.map((item, i) => {
          const local = frame - i * step;
          const p = spring({ frame: local, fps, config: { damping: 200, stiffness: 160 } });
          const rule = interpolate(local, [0, 0.5 * fps], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });
          const active = i === Math.min(beat.items.length - 1, Math.floor(Math.max(0, frame) / step));
          return (
            <div key={i} style={{ opacity: p * (active ? 1 : 0.55), transform: `translateX(${(1 - p) * -40}px)` }}>
              <div style={{ fontFamily: brand.fonts.heading, fontSize: 30, fontWeight: 700, letterSpacing: "0.16em", color: brand.colors.accent, marginBottom: 10 }}>
                {String(i + 1).padStart(2, "0")}
              </div>
              <div style={{ height: 3, width: `${rule * 100}%`, background: brand.colors.muted, opacity: 0.5, marginBottom: 18 }} />
              <div style={{ fontFamily: brand.fonts.heading, fontSize: 66, fontWeight: 800, lineHeight: 1.08, letterSpacing: "-0.02em", color: brand.colors.text }}>{item}</div>
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

const CtaBeat: React.FC<{ beat: Extract<Beat, { type: "cta" }>; ctx: Ctx; frames: number }> = ({ beat, ctx }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const { safe, brand } = ctx;
  const p = spring({ frame: frame - 6, fps, config: { damping: 200 } });
  return (
    <AbsoluteFill>
      {beat.footageNote ? <FootageSlot note={beat.footageNote} ctx={ctx} /> : null}
      <AbsoluteFill style={{ justifyContent: "flex-end", padding: `0 ${safe.right * W}px ${safe.bottom * H + 60}px ${safe.left * W}px` }}>
        <KineticText text={beat.text} size={74} weight={800} color={brand.colors.text} font={brand.fonts.heading} stagger={3} highlight={beat.keyword} accent={brand.colors.accent} />
        {brand.logo ? (
          <Img src={staticFile(brand.logo)} style={{ marginTop: 48, height: 72, width: "auto", objectFit: "contain", alignSelf: "flex-start", opacity: p }} />
        ) : null}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

const ProgressBar: React.FC<{ ctx: Ctx }> = ({ ctx }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const { safe, brand } = ctx;
  const w = W * (1 - safe.left - safe.right);
  return (
    <div style={{ position: "absolute", top: safe.top * H, left: safe.left * W, width: w, height: 4, background: `${brand.colors.muted}33`, borderRadius: 2 }}>
      <div style={{ width: `${(frame / (durationInFrames - 1)) * 100}%`, height: "100%", background: brand.colors.accent, borderRadius: 2 }} />
    </div>
  );
};

const PreviewBadge: React.FC<{ ctx: Ctx; jobId: string }> = ({ ctx, jobId }) => {
  if (ctx.mode !== "preview") return null;
  const { safe, brand } = ctx;
  return (
    <div style={{ position: "absolute", top: safe.top * H + 22, left: safe.left * W, fontFamily: brand.fonts.body, fontSize: 20, letterSpacing: "0.12em", textTransform: "uppercase", color: brand.colors.muted }}>
      {brand.isPlaceholder ? "Preview · brand tokens pending · " : "Preview · "}
      {jobId}
    </div>
  );
};

export const VerticalReel: React.FC<VerticalReelProps> = ({ jobId, mode, brand, beats, safeArea }) => {
  const { fps } = useVideoConfig();
  const ctx: Ctx = { brand, mode, safe: safeArea };
  return (
    <AbsoluteFill style={{ background: mode === "overlay" ? "transparent" : brand.colors.background }}>
      {beats.map((beat, i) => {
        const from = Math.round(beat.startS * fps);
        const frames = Math.max(1, Math.round(beat.endS * fps) - from);
        return (
          <Sequence key={i} from={from} durationInFrames={frames} name={`${beat.type} ${beat.startS}-${beat.endS}s`}>
            {beat.type === "hook" ? <HookBeat beat={beat} ctx={ctx} frames={frames} /> : null}
            {beat.type === "line" ? <LineBeat beat={beat} ctx={ctx} frames={frames} /> : null}
            {beat.type === "list" ? <ListBeat beat={beat} ctx={ctx} frames={frames} /> : null}
            {beat.type === "cta" ? <CtaBeat beat={beat} ctx={ctx} frames={frames} /> : null}
            {beat.type === "footage" ? <FootageSlot note={beat.footageNote} ctx={ctx} /> : null}
          </Sequence>
        );
      })}
      {mode === "preview" ? <ProgressBar ctx={ctx} /> : null}
      <PreviewBadge ctx={ctx} jobId={jobId} />
    </AbsoluteFill>
  );
};
