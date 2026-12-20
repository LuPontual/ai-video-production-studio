/**
 * LuluCloneReel — 9:16 pilot for "Lulu Clone" (Luciana Pontual's executive voice), LULLIA brand.
 *
 * Zero-generation baseline: Luciana's REAL recorded voice (edited, not synthesized) + one real event photo
 * (shown as a still, no fake camera move) + kinetic typography on her exact phrase timings.
 * It is the control version for a later avatar (lip-sync) test: same script, same edit, only the picture changes.
 *
 * Timings come from props.segments (phrase onsets/offsets measured on the edited voice file by ASR + silence
 * detection), so type, subtitles and voice share one clock. A per-frame loudness envelope drives the "voice"
 * indicator, so its motion is the real signal, not decoration.
 */
import React from "react";
import { AbsoluteFill, Audio, Easing, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { z } from "zod";
import { LULLIA, useLulliaFonts } from "../../brand/lullia";
import { LulliaLockup } from "../../brand/Logo";

const segment = z.object({ id: z.string(), pt: z.string(), startS: z.number(), endS: z.number(), sub: z.string().nullable() });
export const luluCloneReelSchema = z.object({
  durationS: z.number().positive(),
  voice: z.string(),
  bed: z.string().nullable(),
  bedVolume: z.number().min(0).max(1),
  envelope: z.array(z.number()), // one value per frame, 0..1
  photo: z.string(),
  photoCredit: z.string(),
  segments: z.array(segment).length(10),
  speaker: z.string(),
  role: z.string(),
  descriptor: z.string(),
  url: z.string(),
  disclosure: z.string(),
  subtitles: z.boolean(),
});
export type LuluCloneReelProps = z.infer<typeof luluCloneReelSchema>;

const C = LULLIA.colors;
const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const outExpo = Easing.bezier(0.16, 1, 0.3, 1);
const SAFE = { top: 0.1, bottom: 0.2, left: 0.06, right: 0.12 }; // config/qa-thresholds.yaml (9:16)
const W = 1080, H = 1920;

const useT = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return { frame, fps, t: frame / fps };
};
const ease = (t: number, a: number, b: number) => interpolate(t, [a, b], [0, 1], { ...clamp, easing: outExpo });

const Scene: React.FC<{ from: number; to: number; children: React.ReactNode; justify?: "center" | "flex-start" }> = ({ from, to, children, justify = "center" }) => {
  const { t } = useT();
  if (t < from - 0.01 || t >= to) return null;
  const i = ease(t, from, from + 0.45);
  const o = interpolate(t, [to - 0.3, to], [1, 0], { ...clamp, easing: Easing.in(Easing.quad) });
  return (
    <AbsoluteFill style={{ opacity: Math.min(i, o), transform: `translateY(${(1 - i) * 24}px)`, padding: `${SAFE.top * H + 60}px ${SAFE.right * W}px ${SAFE.bottom * H + 40}px ${SAFE.left * W + 20}px`, justifyContent: justify }}>
      {children}
    </AbsoluteFill>
  );
};

/** Words reveal in step with the voice (linear in character position across the spoken span). */
const SyncedWords: React.FC<{ text: string; from: number; to: number; size: number; italic?: boolean; color?: string; foil?: boolean; weight?: number; sans?: boolean }> = ({ text, from, to, size, italic, color = C.osso, foil, weight = 400, sans }) => {
  const { t } = useT();
  const words = text.split(" ");
  const total = text.length;
  let acc = 0;
  return (
    <div style={{ fontFamily: sans ? LULLIA.fonts.sans : LULLIA.fonts.display, fontWeight: weight, fontStyle: italic ? "italic" : "normal", fontSize: size, lineHeight: 1.12, letterSpacing: "-0.01em", display: "flex", flexWrap: "wrap", columnGap: size * 0.26 }}>
      {words.map((w, i) => {
        const at = from + ((to - from) * 0.92 * acc) / total;
        acc += w.length + 1;
        const p = ease(t, at - 0.05, at + 0.45);
        return (
          <span key={i} style={{ display: "inline-block", overflow: "hidden", paddingBottom: size * 0.1 }}>
            <span style={{ display: "inline-block", transform: `translateY(${(1 - p) * 105}%)`, opacity: Math.min(1, p * 1.6), color: foil ? "transparent" : color, backgroundImage: foil ? LULLIA.foil : undefined, WebkitBackgroundClip: foil ? "text" : undefined, backgroundClip: foil ? "text" : undefined }}>{w}</span>
          </span>
        );
      })}
    </div>
  );
};

const Kicker: React.FC<{ text: string; at: number }> = ({ text, at }) => {
  const { t } = useT();
  const p = ease(t, at, at + 0.8);
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 18, marginBottom: 44, opacity: p }}>
      <div style={{ height: 2, width: 90 * p, background: C.latao }} />
      <div style={{ fontFamily: LULLIA.fonts.sans, fontWeight: 400, fontSize: 30, letterSpacing: "0.32em", textTransform: "uppercase", color: C.lataoL }}>{text}</div>
    </div>
  );
};

/** Speaker tag + 5-bar level meter driven by the measured loudness envelope of the real recording. */
const VoiceTag: React.FC<{ envelope: number[]; speaker: string }> = ({ envelope, speaker }) => {
  const { frame } = useT();
  const v = (k: number) => envelope[Math.max(0, Math.min(envelope.length - 1, frame - k))] ?? 0;
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 18 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 6, height: 40 }}>
        {[0, 2, 1, 3, 4].map((k, i) => (
          <div key={i} style={{ width: 6, borderRadius: 3, height: 8 + 32 * v(k) * (i === 2 ? 1 : 0.75), background: C.latao }} />
        ))}
      </div>
      <div style={{ fontFamily: LULLIA.fonts.sans, fontWeight: 400, fontSize: 28, letterSpacing: "0.22em", textTransform: "uppercase", color: C.osso }}>{speaker}</div>
    </div>
  );
};

const Subtitle: React.FC<{ segments: LuluCloneReelProps["segments"] }> = ({ segments }) => {
  const { t } = useT();
  const s = segments.find((x) => t >= x.startS && t < x.endS + 0.12);
  if (!s || !s.sub) return null;
  const i = ease(t, s.startS, s.startS + 0.18);
  return (
    <AbsoluteFill style={{ justifyContent: "flex-end", alignItems: "center", paddingBottom: SAFE.bottom * H + 10, paddingLeft: SAFE.left * W, paddingRight: SAFE.right * W }}>
      <div style={{ opacity: i, maxWidth: "100%", textAlign: "center", fontFamily: LULLIA.fonts.sans, fontWeight: 500, fontSize: 42, lineHeight: 1.25, color: C.osso, background: "rgba(10,13,16,.78)", borderRadius: 14, padding: "14px 26px" }}>{s.sub}</div>
    </AbsoluteFill>
  );
};

export const LuluCloneReel: React.FC<LuluCloneReelProps> = (p) => {
  useLulliaFonts();
  const { t, frame, fps } = useT();
  const { durationInFrames } = useVideoConfig();
  const S = Object.fromEntries(p.segments.map((s) => [s.id, s]));
  const voiceEnd = S.p10.endS;
  const endCard = voiceEnd + 0.25;
  const drift = interpolate(frame, [0, durationInFrames], [24, 46]);
  const progress = frame / (durationInFrames - 1);
  // Scene boundaries derived from phrase timings.
  const s1End = S.p3.startS + 0.36;
  const s2End = (S.p4.endS + S.p5.startS) / 2;
  const s3End = (S.p5.endS + S.p6.startS) / 2;
  // In p1 the hook words start after "Quando falamos de inteligência artificial, por exemplo," (~45 % of the span).
  const p1Hook = S.p1.startS + (S.p1.endS - S.p1.startS) * 0.47;
  const strike = ease(t, S.p2.endS - 0.35, S.p2.endS + 0.25);

  return (
    <AbsoluteFill style={{ background: `radial-gradient(150% 85% at ${drift}% 34%, ${C.nero2} 0%, ${C.nero} 50%, ${C.black} 100%)`, color: C.osso }}>
      <Audio src={staticFile(p.voice)} />
      {p.bed ? <Audio src={staticFile(p.bed)} volume={p.bedVolume} /> : null}

      {/* Persistent frame: lockup + progress hairline + real-voice tag. */}
      <AbsoluteFill style={{ padding: `${SAFE.top * H - 110}px ${SAFE.right * W}px 0 ${SAFE.left * W + 20}px`, opacity: t < endCard ? 1 : 0 }}>
        <LulliaLockup height={52} />
        <div style={{ marginTop: 26, height: 2, width: W * (1 - SAFE.left - SAFE.right) - 20, background: "rgba(155,155,147,.18)" }}>
          <div style={{ height: 2, width: `${progress * 100}%`, background: C.latao }} />
        </div>
        <div style={{ marginTop: 34 }}>
          <VoiceTag envelope={p.envelope} speaker={p.speaker} />
        </div>
      </AbsoluteFill>

      {/* 1 · Hook: the wrong first question. */}
      <Scene from={0} to={s1End}>
        <Kicker text="Inteligência artificial" at={0.1} />
        <SyncedWords text="Quando falamos de inteligência artificial," from={S.p1.startS} to={p1Hook} size={52} sans weight={300} color={C.pedra} />
        <div style={{ height: 30 }} />
        <SyncedWords text="A primeira pergunta não deveria ser" from={p1Hook} to={S.p1.endS} size={92} />
        <div style={{ height: 28 }} />
        <div style={{ position: "relative", alignSelf: "flex-start", opacity: 1 - 0.55 * strike }}>
          <SyncedWords text="qual ferramenta vamos utilizar." from={S.p2.startS} to={S.p2.endS} size={92} italic color={C.pedra} />
          <div style={{ position: "absolute", left: 0, top: "50%", height: 6, width: `${strike * 100}%`, background: C.latao }} />
        </div>
      </Scene>

      {/* 2 · The right question. */}
      <Scene from={s1End} to={s2End}>
        <SyncedWords text="A pergunta deveria ser:" from={s1End} to={S.p3.endS} size={64} sans weight={300} color={C.pedra} />
        <div style={{ height: 36 }} />
        <SyncedWords text="qual problema queremos resolver?" from={S.p4.startS} to={S.p4.endS} size={118} italic foil />
      </Scene>

      {/* 3 · Diagnosis over a real photo (still; no simulated camera move). */}
      <Scene from={s2End} to={s3End} justify="flex-start">
        {(() => {
          const r = ease(t, s2End, s2End + 0.9);
          return (
            <div style={{ width: 860, height: 760, borderRadius: 28, overflow: "hidden", position: "relative", clipPath: `inset(0 ${(1 - r) * 100}% 0 0 round 28px)`, boxShadow: "0 40px 120px rgba(0,0,0,.45)", border: `1px solid rgba(169,131,74,.35)` }}>
              <Img src={staticFile(p.photo)} style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "50% 30%" }} />
              <div style={{ position: "absolute", left: 0, right: 0, bottom: 0, padding: "70px 32px 24px", background: "linear-gradient(transparent, rgba(10,13,16,.85))" }}>
                <div style={{ fontFamily: LULLIA.fonts.sans, fontSize: 30, color: C.osso, letterSpacing: "0.04em" }}>{p.speaker}</div>
                <div style={{ fontFamily: LULLIA.fonts.sans, fontWeight: 300, fontSize: 24, color: C.pedra, marginTop: 4 }}>{p.photoCredit}</div>
              </div>
            </div>
          );
        })()}
        <div style={{ height: 56 }} />
        <SyncedWords text="Muitas empresas começam pela tecnologia" from={S.p5.startS} to={S.p5.startS + (S.p5.endS - S.p5.startS) * 0.58} size={72} />
        <SyncedWords text="e esquecem da estratégia." from={S.p5.startS + (S.p5.endS - S.p5.startS) * 0.58} to={S.p5.endS} size={72} italic foil />
      </Scene>

      {/* 4 · The reverse path: three steps, each on its spoken word. */}
      <Scene from={s3End} to={endCard}>
        <Kicker text="O caminho contrário" at={S.p6.startS} />
        <SyncedWords text="Eu acredito exatamente no caminho contrário." from={S.p6.startS} to={S.p6.endS} size={64} sans weight={300} color={C.pedra} />
        <div style={{ height: 60 }} />
        <div style={{ display: "flex", flexDirection: "column", gap: 44 }}>
          {[
            { k: "p7", label: "Entender o negócio" },
            { k: "p8", label: "Identificar as oportunidades" },
            { k: "p9", label: "Escolher as tecnologias capazes de gerar impacto" },
          ].map((it, i) => {
            const at = S[it.k].startS;
            const q = spring({ frame: frame - Math.round(at * fps), fps, config: { damping: 200, stiffness: 120 } });
            const line = ease(t, at + 0.1, at + 0.9);
            const lit = i === 2 ? ease(t, S.p10.startS, S.p10.startS + 0.6) : 0;
            return (
              <div key={it.k} style={{ opacity: q, transform: `translateX(${(1 - q) * 60}px)` }}>
                <div style={{ display: "flex", alignItems: "baseline", gap: 34 }}>
                  <div style={{ fontFamily: LULLIA.fonts.display, fontStyle: "italic", fontSize: 92, color: C.latao, width: 110 }}>{String(i + 1).padStart(2, "0")}</div>
                  <div style={{ fontFamily: LULLIA.fonts.sans, fontWeight: 400, fontSize: 54, lineHeight: 1.2, color: lit > 0 ? C.lataoL : C.osso, flex: 1 }}>{it.label}</div>
                </div>
                <div style={{ marginTop: 24, height: 1 + lit * 2, width: `${line * 100}%`, background: lit > 0 ? C.latao : "rgba(169,131,74,.55)" }} />
              </div>
            );
          })}
        </div>
      </Scene>

      {/* 5 · Signature. */}
      {t >= endCard ? (
        <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", gap: 40, padding: `${SAFE.top * H}px ${SAFE.right * W}px ${SAFE.bottom * H}px ${SAFE.left * W}px` }}>
          {(() => {
            const r = ease(t, endCard, endCard + 1.1);
            const sub = ease(t, endCard + 0.5, endCard + 1.4);
            return (
              <>
                <div style={{ transform: `translateY(${(1 - r) * 20}px)` }}><LulliaLockup height={92} reveal={r} /></div>
                <div style={{ height: 1, width: 300 * sub, background: C.latao }} />
                <div style={{ opacity: sub, fontFamily: LULLIA.fonts.display, fontSize: 64, color: C.osso, textAlign: "center", lineHeight: 1.15 }}>{p.speaker}</div>
                <div style={{ opacity: sub, fontFamily: LULLIA.fonts.display, fontStyle: "italic", fontSize: 44, color: C.osso, textAlign: "center", lineHeight: 1.2 }}>{p.descriptor}</div>
                <div style={{ opacity: sub, fontFamily: LULLIA.fonts.sans, fontWeight: 300, fontSize: 30, color: C.pedra, textAlign: "center" }}>{p.role}</div>
                <div style={{ opacity: sub, marginTop: 10, fontFamily: LULLIA.fonts.sans, fontWeight: 400, fontSize: 34, letterSpacing: "0.3em", textTransform: "uppercase", color: C.lataoL }}>{p.url}</div>
                <div style={{ opacity: sub * 0.75, marginTop: 16, fontFamily: LULLIA.fonts.sans, fontWeight: 300, fontSize: 24, color: C.pedra }}>{p.disclosure}</div>
              </>
            );
          })()}
        </AbsoluteFill>
      ) : null}

      {p.subtitles ? <Subtitle segments={p.segments} /> : null}
    </AbsoluteFill>
  );
};
