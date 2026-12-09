/**
 * GeoNarratedReel — 9:16 narrated explainer for the GEO brief (LULLIA brand).
 *
 * Everything is driven by `timeline` (per-sentence narration timings measured from the synthesized audio by
 * the job's narrate step), so picture, subtitles and voice share one clock: a scene or subtitle starts on the
 * exact frame its sentence starts. Beats: hook → demo (generic AI-assistant chat, no third-party logos) →
 * thesis → three-item list → CTA (comment keyword) → signature (official lockup + URL).
 *
 * Brand: official LULLIA tokens/fonts/lockup only (src/brand/lullia.ts). On-screen copy comes from props.
 */
import React from "react";
import { AbsoluteFill, Audio, Easing, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { z } from "zod";
import { LULLIA, useLulliaFonts } from "../../brand/lullia";
import { LulliaLockup } from "../../brand/Logo";

const segment = z.object({ id: z.string(), beat: z.enum(["hook", "demo", "thesis", "list", "cta"]), pt: z.string(), en: z.string(), startS: z.number(), endS: z.number() });
export const geoNarratedReelSchema = z.object({
  durationS: z.number().positive(),
  segments: z.array(segment).min(5),
  narration: z.string(),
  bed: z.string().nullable(),
  bedVolume: z.number().min(0).max(1),
  hook: z.tuple([z.string(), z.string()]),
  chat: z.object({ assistantLabel: z.string(), prompt: z.string(), answers: z.array(z.string()).length(3), missing: z.string() }),
  thesis: z.tuple([z.string(), z.string(), z.string()]),
  listTitle: z.string(),
  items: z.array(z.string()).length(3),
  geo: z.object({ word: z.string(), expansion: z.string() }),
  cta: z.object({ action: z.string(), keyword: z.string(), reward: z.string() }),
  descriptor: z.string(),
  url: z.string(),
  disclosure: z.string(),
  subtitles: z.boolean(),
});
export type GeoNarratedReelProps = z.infer<typeof geoNarratedReelSchema>;

const C = LULLIA.colors;
const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const outExpo = Easing.bezier(0.16, 1, 0.3, 1);
const SAFE = { top: 0.1, bottom: 0.2, left: 0.06, right: 0.12 }; // config/qa-thresholds.yaml (9:16)

const useT = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return { frame, fps, t: frame / fps };
};
const ease = (t: number, a: number, b: number) => interpolate(t, [a, b], [0, 1], { ...clamp, easing: outExpo });

/** Scene container: fades in at `from`, out over the last 0.35 s before `to`, slight upward settle. */
const Scene: React.FC<{ from: number; to: number; children: React.ReactNode }> = ({ from, to, children }) => {
  const { t } = useT();
  if (t < from - 0.01 || t >= to) return null;
  const i = ease(t, from, from + 0.45);
  const o = interpolate(t, [to - 0.35, to], [1, 0], { ...clamp, easing: Easing.in(Easing.quad) });
  return (
    <AbsoluteFill style={{ opacity: Math.min(i, o), transform: `translateY(${(1 - i) * 24}px)`, padding: `${SAFE.top * 1920}px ${SAFE.right * 1080}px ${SAFE.bottom * 1920 + 40}px ${SAFE.left * 1080 + 20}px`, justifyContent: "center" }}>
      {children}
    </AbsoluteFill>
  );
};

/** Words reveal in step with the narration (linear in character position across the spoken sentence). */
const SyncedWords: React.FC<{ text: string; from: number; to: number; size: number; italic?: boolean; color?: string; foil?: boolean }> = ({ text, from, to, size, italic, color = C.osso, foil }) => {
  const { t } = useT();
  const words = text.split(" ");
  const total = text.length;
  let acc = 0;
  return (
    <div style={{ fontFamily: LULLIA.fonts.display, fontStyle: italic ? "italic" : "normal", fontSize: size, lineHeight: 1.12, letterSpacing: "-0.01em", display: "flex", flexWrap: "wrap", columnGap: size * 0.26 }}>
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

/** Generic AI-assistant chat mock (no third-party UI or logos). */
const ChatCard: React.FC<{ p: GeoNarratedReelProps; s2: number; s2e: number; s3: number; s4: number }> = ({ p, s2, s2e, s3, s4 }) => {
  const { t } = useT();
  const typed = Math.floor(interpolate(t, [s2, s2e - 0.1], [0, p.chat.prompt.length], clamp));
  const caret = Math.floor(t * 2.2) % 2 === 0 && typed < p.chat.prompt.length;
  const thinking = t >= s2e - 0.1 && t < s3;
  const missP = ease(t, s4, s4 + 0.6);
  const pulse = 0.55 + 0.45 * Math.abs(Math.sin((t - s4) * 3.2));
  return (
    <div style={{ width: "100%", borderRadius: 44, background: C.nero2, border: `1px solid rgba(155,155,147,.22)`, padding: "44px 44px 52px", boxShadow: "0 40px 120px rgba(0,0,0,.45)" }}>
      <div style={{ display: "flex", alignItems: "center", gap: 16, marginBottom: 40 }}>
        <div style={{ width: 18, height: 18, borderRadius: 9, background: C.latao }} />
        <div style={{ fontFamily: LULLIA.fonts.sans, fontSize: 30, letterSpacing: "0.12em", textTransform: "uppercase", color: C.pedra }}>{p.chat.assistantLabel}</div>
      </div>
      <div style={{ display: "flex", justifyContent: "flex-end", marginBottom: 40 }}>
        <div style={{ maxWidth: "86%", background: C.osso, color: C.nero, borderRadius: "30px 30px 8px 30px", padding: "26px 32px", fontFamily: LULLIA.fonts.sans, fontSize: 40, lineHeight: 1.3, minHeight: 52 }}>
          {p.chat.prompt.slice(0, typed)}
          <span style={{ opacity: caret ? 1 : 0, color: C.latao }}>|</span>
        </div>
      </div>
      {thinking ? (
        <div style={{ display: "flex", gap: 12, paddingLeft: 8 }}>
          {[0, 1, 2].map((k) => (<div key={k} style={{ width: 14, height: 14, borderRadius: 7, background: C.pedra, opacity: 0.35 + 0.65 * Math.abs(Math.sin(t * 6 - k * 0.8)) }} />))}
        </div>
      ) : null}
      <div style={{ display: "flex", flexDirection: "column", gap: 22 }}>
        {p.chat.answers.map((a, k) => {
          const q = ease(t, s3 + k * 0.32, s3 + k * 0.32 + 0.6);
          return (
            <div key={a} style={{ opacity: q, transform: `translateX(${(1 - q) * -30}px)`, display: "flex", alignItems: "center", gap: 22, padding: "20px 26px", borderRadius: 22, background: C.nero }}>
              <div style={{ fontFamily: LULLIA.fonts.display, fontSize: 40, color: C.latao, width: 40 }}>{k + 1}</div>
              <div style={{ fontFamily: LULLIA.fonts.sans, fontSize: 36, color: C.osso, flex: 1 }}>{a}</div>
              <div style={{ width: 120, height: 14, borderRadius: 7, background: "rgba(155,155,147,.25)" }} />
            </div>
          );
        })}
        <div style={{ opacity: missP, transform: `scale(${0.96 + 0.04 * missP})`, display: "flex", alignItems: "center", gap: 22, padding: "20px 26px", borderRadius: 22, border: `2px dashed ${C.latao}`, background: `rgba(169,131,74,${0.06 + 0.08 * pulse})` }}>
          <div style={{ fontFamily: LULLIA.fonts.display, fontSize: 40, color: C.latao, width: 40 }}>?</div>
          <div style={{ fontFamily: LULLIA.fonts.display, fontStyle: "italic", fontSize: 40, color: C.lataoL }}>{p.chat.missing}</div>
        </div>
      </div>
    </div>
  );
};

const Subtitle: React.FC<{ segments: GeoNarratedReelProps["segments"] }> = ({ segments }) => {
  const { t } = useT();
  const s = segments.find((x) => t >= x.startS && t < x.endS + 0.12);
  if (!s) return null;
  const i = ease(t, s.startS, s.startS + 0.18);
  return (
    <AbsoluteFill style={{ justifyContent: "flex-end", alignItems: "center", paddingBottom: SAFE.bottom * 1920 + 10, paddingLeft: SAFE.left * 1080, paddingRight: SAFE.right * 1080 }}>
      <div style={{ opacity: i, maxWidth: "100%", textAlign: "center", fontFamily: LULLIA.fonts.sans, fontWeight: 500, fontSize: 44, lineHeight: 1.25, color: C.osso, background: "rgba(10,13,16,.78)", borderRadius: 14, padding: "14px 26px", boxDecorationBreak: "clone" }}>{s.en}</div>
    </AbsoluteFill>
  );
};

export const GeoNarratedReel: React.FC<GeoNarratedReelProps> = (p) => {
  useLulliaFonts();
  const { t, frame, fps } = useT();
  const { durationInFrames } = useVideoConfig();
  const S = Object.fromEntries(p.segments.map((s) => [s.id, s]));
  const by = (b: string) => p.segments.filter((s) => s.beat === b);
  const first = (b: string) => by(b)[0].startS;
  const hookEnd = first("demo"), demoEnd = first("thesis"), thesisEnd = first("list"), listEnd = first("cta");
  const demo = by("demo"), thesis = by("thesis"), list = by("list"), cta = by("cta");
  const sig = cta[cta.length - 1];
  const drift = interpolate(frame, [0, durationInFrames], [24, 46]);
  const progress = frame / (durationInFrames - 1);

  return (
    <AbsoluteFill style={{ background: `radial-gradient(150% 85% at ${drift}% 34%, ${C.nero2} 0%, ${C.nero} 50%, ${C.black} 100%)`, color: C.osso }}>
      <Audio src={staticFile(p.narration)} />
      {p.bed ? <Audio src={staticFile(p.bed)} volume={p.bedVolume} /> : null}

      {/* Persistent frame: symbol watermark + progress hairline. */}
      <AbsoluteFill style={{ padding: `${SAFE.top * 1920 - 110}px ${SAFE.right * 1080}px 0 ${SAFE.left * 1080 + 20}px` }}>
        <div style={{ display: "flex", alignItems: "center", gap: 28, opacity: t < sig.startS ? 0.9 : 0 }}>
          <LulliaLockup height={52} />
        </div>
        <div style={{ marginTop: 26, height: 2, width: 1080 * (1 - SAFE.left - SAFE.right) - 20, background: "rgba(155,155,147,.18)" }}>
          <div style={{ height: 2, width: `${progress * 100}%`, background: C.latao }} />
        </div>
      </AbsoluteFill>

      {/* 1 · Hook */}
      <Scene from={0} to={hookEnd}>
        <Kicker text="GEO · IA" at={0} />
        <SyncedWords text={p.hook[0]} from={S.s01.startS - 0.3} to={S.s01.startS + (S.s01.endS - S.s01.startS) * 0.62} size={104} />
        <SyncedWords text={p.hook[1]} from={S.s01.startS + (S.s01.endS - S.s01.startS) * 0.6} to={S.s01.endS} size={104} italic foil />
      </Scene>

      {/* 2 · Demo */}
      <Scene from={hookEnd} to={demoEnd}>
        <ChatCard p={p} s2={demo[0].startS} s2e={demo[0].endS} s3={demo[1].startS} s4={demo[2].startS} />
      </Scene>

      {/* 3 · Thesis */}
      <Scene from={demoEnd} to={thesisEnd}>
        <Kicker text="O diagnóstico" at={demoEnd} />
        <SyncedWords text={p.thesis[0]} from={thesis[0].startS} to={thesis[0].endS} size={84} />
        <div style={{ height: 40 }} />
        <SyncedWords text={p.thesis[1]} from={thesis[1].startS} to={thesis[1].startS + (thesis[1].endS - thesis[1].startS) * 0.45} size={84} />
        <SyncedWords text={p.thesis[2]} from={thesis[1].startS + (thesis[1].endS - thesis[1].startS) * 0.45} to={thesis[1].endS} size={84} italic foil />
      </Scene>

      {/* 4 · Three-item list */}
      <Scene from={thesisEnd} to={listEnd}>
        <Kicker text={p.listTitle} at={list[0].startS} />
        <div style={{ display: "flex", flexDirection: "column", gap: 46 }}>
          {p.items.map((it, k) => {
            const at = list[k + 1].startS;
            const q = spring({ frame: frame - Math.round(at * fps), fps, config: { damping: 200, stiffness: 120 } });
            const line = ease(t, at + 0.1, at + 0.9);
            return (
              <div key={it} style={{ opacity: q, transform: `translateX(${(1 - q) * 60}px)` }}>
                <div style={{ display: "flex", alignItems: "baseline", gap: 34 }}>
                  <div style={{ fontFamily: LULLIA.fonts.display, fontStyle: "italic", fontSize: 92, color: C.latao, width: 110 }}>{String(k + 1).padStart(2, "0")}</div>
                  <div style={{ fontFamily: LULLIA.fonts.sans, fontWeight: 400, fontSize: 56, lineHeight: 1.2, color: C.osso, flex: 1 }}>{it}</div>
                </div>
                <div style={{ marginTop: 26, height: 1, width: `${line * 100}%`, background: "rgba(169,131,74,.55)" }} />
              </div>
            );
          })}
        </div>
      </Scene>

      {/* 5 · CTA */}
      <Scene from={listEnd} to={sig.startS}>
        {(() => {
          const g = spring({ frame: frame - Math.round(cta[0].startS * fps), fps, config: { damping: 18, stiffness: 90, mass: 0.9 } });
          const ex = ease(t, cta[0].startS + 0.9, cta[0].startS + 1.8);
          const c = spring({ frame: frame - Math.round(cta[1].startS * fps), fps, config: { damping: 16, stiffness: 110 } });
          const pulse = 1 + 0.025 * Math.sin(Math.max(0, t - cta[1].startS) * 5);
          return (
            <div style={{ display: "flex", flexDirection: "column", alignItems: "flex-start" }}>
              <div style={{ fontFamily: LULLIA.fonts.display, fontWeight: 500, fontSize: 260, lineHeight: 1, letterSpacing: "0.02em", color: "transparent", backgroundImage: LULLIA.foil, WebkitBackgroundClip: "text", backgroundClip: "text", transform: `scale(${(0.8 + 0.2 * g) * (1 + 0.006 * Math.max(0, t - cta[0].startS))})`, transformOrigin: "left center", opacity: Math.min(1, g * 1.4) }}>{p.geo.word}</div>
              <div style={{ opacity: ex, fontFamily: LULLIA.fonts.sans, fontWeight: 300, fontSize: 44, lineHeight: 1.3, color: C.pedra, marginTop: 10, maxWidth: 820 }}>{p.geo.expansion}</div>
              <div style={{ marginTop: 80, opacity: Math.min(1, c * 1.3), transform: `translateY(${(1 - c) * 50}px) scale(${pulse})`, transformOrigin: "left center" }}>
                <div style={{ position: "relative", background: C.osso, color: C.nero, borderRadius: "36px 36px 36px 8px", padding: "34px 44px", boxShadow: "0 30px 80px rgba(0,0,0,.4)" }}>
                  <div style={{ fontFamily: LULLIA.fonts.sans, fontWeight: 500, fontSize: 52, lineHeight: 1.15 }}>
                    {p.cta.action} <span style={{ fontFamily: LULLIA.fonts.display, fontWeight: 500, color: C.lataoD }}>{p.cta.keyword}</span>
                  </div>
                  <div style={{ fontFamily: LULLIA.fonts.sans, fontWeight: 300, fontSize: 38, marginTop: 10, color: C.pedraD }}>{p.cta.reward}</div>
                </div>
              </div>
            </div>
          );
        })()}
      </Scene>

      {/* 6 · Signature */}
      {t >= sig.startS ? (
        <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", gap: 44, padding: `${SAFE.top * 1920}px ${SAFE.right * 1080}px ${SAFE.bottom * 1920}px ${SAFE.left * 1080}px` }}>
          {(() => {
            const r = ease(t, sig.startS, sig.startS + 1.2);
            const sub = ease(t, sig.startS + 0.6, sig.startS + 1.5);
            return (
              <>
                <div style={{ transform: `translateY(${(1 - r) * 20}px) scale(${1 + 0.008 * Math.max(0, t - sig.startS)})` }}><LulliaLockup height={96} reveal={r} /></div>
                <div style={{ height: 1, width: 300 * sub, background: C.latao }} />
                <div style={{ opacity: sub, fontFamily: LULLIA.fonts.display, fontStyle: "italic", fontSize: 56, color: C.osso, textAlign: "center", lineHeight: 1.2 }}>{p.descriptor}</div>
                <div style={{ opacity: sub, fontFamily: LULLIA.fonts.sans, fontWeight: 400, fontSize: 34, letterSpacing: "0.3em", textTransform: "uppercase", color: C.lataoL }}>{p.url}</div>
                <div style={{ opacity: sub, marginTop: 24, display: "flex", alignItems: "center", gap: 14, border: `1px solid ${C.latao}`, borderRadius: 999, padding: "16px 34px", fontFamily: LULLIA.fonts.sans, fontSize: 34, color: C.osso }}>
                  {p.cta.action} <span style={{ fontFamily: LULLIA.fonts.display, fontWeight: 500, color: C.lataoL }}>{p.cta.keyword}</span> <span style={{ color: C.pedra }}>· checklist</span>
                </div>
                <div style={{ opacity: sub * 0.7, marginTop: 10, fontFamily: LULLIA.fonts.sans, fontWeight: 300, fontSize: 24, color: C.pedra }}>{p.disclosure}</div>
              </>
            );
          })()}
        </AbsoluteFill>
      ) : null}

      {p.subtitles ? <Subtitle segments={p.segments} /> : null}
    </AbsoluteFill>
  );
};
