/**
 * Test A — Remotion baseline (16:9, 1920x1080, 30 fps, 12 s).
 * Validates: brand typography (official Bodoni Moda + Jost), frame-exact timing, spring/eased animation,
 * @remotion/transitions (fade + slide), and audio sync (sound hits on timeline.json cues; a latão rule starts
 * drawing on the same frame — measured afterwards by scripts/verify-av-sync.py).
 */
import React from "react";
import { AbsoluteFill, Audio, Easing, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { linearTiming, TransitionSeries } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { slide } from "@remotion/transitions/slide";
import { z } from "zod";
import { LULLIA, useLulliaFonts } from "../../brand/lullia";
import { LulliaLockup } from "../../brand/Logo";
import timeline from "./timeline.json";

export const lulliaBaselineSchema = z.object({
  title: z.string(),
  steps: z.array(z.object({ n: z.string(), title: z.string(), body: z.string() })).length(3),
  url: z.string(),
  audio: z.string().nullable(),
});
export type LulliaBaselineProps = z.infer<typeof lulliaBaselineSchema>;

export const defaultLulliaBaselineProps: LulliaBaselineProps = {
  title: "Da estratégia à execução",
  steps: [
    { n: "01", title: "Diagnóstico", body: "Onde a IA gera valor mensurável no seu negócio." },
    { n: "02", title: "Estratégia", body: "Prioridades, governança e métricas antes da tecnologia." },
    { n: "03", title: "Implementação", body: "Processos redesenhados, equipes preparadas, resultados acompanhados." },
  ],
  url: "lullia.com.br",
  audio: "brands/lullia/audio/test-a-sound.wav",
};

const C = LULLIA.colors;
const T = timeline.transitionS;
const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

/** Hairline in latão that draws from 0 to full width, starting exactly at `startS` (an audio cue). */
const Rule: React.FC<{ startS: number; width: number }> = ({ startS, width }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  // Width is 0 one frame before the cue, so the first visible frame of the rule is exactly the cue frame
  // (the visual onset measured by scripts/verify-av-sync.py).
  const startF = Math.round(startS * fps);
  const p = interpolate(frame, [startF - 1, startF - 1 + 0.6 * fps], [0, 1], { ...clamp, easing: Easing.bezier(0.22, 1, 0.36, 1) });
  return <div style={{ height: 3, width: width * p, background: C.lataoL }} />;
};

const Rise: React.FC<{ delayS: number; children: React.ReactNode; distance?: number }> = ({ delayS, children, distance = 28 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const p = spring({ frame: frame - delayS * fps, fps, config: { damping: 200, stiffness: 120, mass: 0.8 } });
  return <div style={{ opacity: p, transform: `translateY(${(1 - p) * distance}px)` }}>{children}</div>;
};

const Frame: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <AbsoluteFill style={{ background: `radial-gradient(120% 90% at 30% 40%, ${C.nero2} 0%, ${C.nero} 55%, ${C.black} 100%)`, padding: "0 180px", justifyContent: "center" }}>
    {children}
  </AbsoluteFill>
);

const Opening: React.FC<{ title: string }> = ({ title }) => {
  const firstCue = timeline.cues[0];
  return (
    <Frame>
      <Rise delayS={firstCue}>
        <div style={{ fontFamily: LULLIA.fonts.sans, fontWeight: 400, fontSize: 26, letterSpacing: "0.32em", textTransform: "uppercase", color: C.pedra, marginBottom: 28 }}>Método LULLIA</div>
      </Rise>
      <Rule startS={firstCue} width={220} />
      <Rise delayS={firstCue + 0.25}>
        <div style={{ fontFamily: LULLIA.fonts.display, fontWeight: 400, fontSize: 112, lineHeight: 1.04, color: C.osso, marginTop: 36, letterSpacing: "-0.01em" }}>{title}</div>
      </Rise>
    </Frame>
  );
};

const Step: React.FC<{ n: string; title: string; body: string }> = ({ n, title, body }) => (
  // Inside a TransitionSeries sequence frame 0 = start of the incoming transition; the cue is at +T.
  <Frame>
    <div style={{ display: "flex", alignItems: "flex-start", gap: 80 }}>
      <Rise delayS={T}>
        <div style={{ fontFamily: LULLIA.fonts.display, fontStyle: "italic", fontSize: 150, lineHeight: 1, color: C.latao, width: 230 }}>{n}</div>
      </Rise>
      <div style={{ paddingTop: 22 }}>
        <Rule startS={T} width={520} />
        <Rise delayS={T + 0.12}>
          <div style={{ fontFamily: LULLIA.fonts.display, fontSize: 92, lineHeight: 1.05, color: C.osso, marginTop: 30 }}>{title}</div>
        </Rise>
        <Rise delayS={T + 0.3}>
          <div style={{ fontFamily: LULLIA.fonts.sans, fontWeight: 300, fontSize: 40, lineHeight: 1.35, color: C.pedra, marginTop: 22, maxWidth: 1080 }}>{body}</div>
        </Rise>
      </div>
    </div>
  </Frame>
);

const EndCard: React.FC<{ url: string }> = ({ url }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const p = spring({ frame: frame - T * fps, fps, config: { damping: 200, stiffness: 90 } });
  return (
    <AbsoluteFill style={{ background: C.nero, alignItems: "center", justifyContent: "center", gap: 46 }}>
      <div style={{ transform: `scale(${0.96 + 0.04 * p})` }}>
        <LulliaLockup height={120} reveal={p} />
      </div>
      <Rule startS={T} width={260} />
      <div style={{ opacity: interpolate(frame, [(T + 0.5) * fps, (T + 1.1) * fps], [0, 1], clamp), fontFamily: LULLIA.fonts.sans, fontWeight: 400, fontSize: 28, letterSpacing: "0.3em", textTransform: "uppercase", color: C.pedra }}>{url}</div>
    </AbsoluteFill>
  );
};

export const LulliaBaseline: React.FC<LulliaBaselineProps> = ({ title, steps, url, audio }) => {
  useLulliaFonts();
  const { fps } = useVideoConfig();
  const f = (s: number) => Math.round(s * fps);
  const [s0, s1, s2, s3, s4] = timeline.scenes;
  const tr = linearTiming({ durationInFrames: f(T) });
  return (
    <AbsoluteFill style={{ background: C.black }}>
      {audio ? <Audio src={staticFile(audio)} /> : null}
      <TransitionSeries>
        <TransitionSeries.Sequence durationInFrames={f(s0)}><Opening title={title} /></TransitionSeries.Sequence>
        <TransitionSeries.Transition presentation={fade()} timing={tr} />
        <TransitionSeries.Sequence durationInFrames={f(s1)}><Step {...steps[0]} /></TransitionSeries.Sequence>
        <TransitionSeries.Transition presentation={slide({ direction: "from-right" })} timing={tr} />
        <TransitionSeries.Sequence durationInFrames={f(s2)}><Step {...steps[1]} /></TransitionSeries.Sequence>
        <TransitionSeries.Transition presentation={slide({ direction: "from-right" })} timing={tr} />
        <TransitionSeries.Sequence durationInFrames={f(s3)}><Step {...steps[2]} /></TransitionSeries.Sequence>
        <TransitionSeries.Transition presentation={fade()} timing={tr} />
        <TransitionSeries.Sequence durationInFrames={f(s4)}><EndCard url={url} /></TransitionSeries.Sequence>
      </TransitionSeries>
    </AbsoluteFill>
  );
};
