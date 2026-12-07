/**
 * Test B — integrates an existing generated clip (the Pollo/Veo cinematic pilot) into a Remotion composition.
 * 1080x1920, 30 fps. The clip is conformed first by FFmpeg (scripts/conform-clip.sh: CFR 30 fps, yuv420p, 1080x1920),
 * then placed with a slow push-in, followed by the official LULLIA end card. No generation, no credits.
 */
import React from "react";
import { AbsoluteFill, Audio, Easing, interpolate, OffthreadVideo, Sequence, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { z } from "zod";
import { LULLIA, useLulliaFonts } from "../../brand/lullia";
import { LulliaLockup } from "../../brand/Logo";

export const polloPilotCutSchema = z.object({
  clip: z.string(),
  clipS: z.number().positive(),
  endCardS: z.number().positive(),
  crossfadeS: z.number().min(0),
  descriptor: z.string(),
  url: z.string(),
  audio: z.string().nullable(),
  /** Shown in the corner when the clip is a stand-in used only to dry-run the pipeline. */
  standInLabel: z.string().nullable(),
});
export type PolloPilotCutProps = z.infer<typeof polloPilotCutSchema>;

export const defaultPolloPilotCutProps: PolloPilotCutProps = {
  clip: "brands/lullia/footage/pollo_pilot_conformed.mp4",
  clipS: 6,
  endCardS: 4,
  crossfadeS: 0.6,
  descriptor: "Estratégia de IA e transformação de negócios",
  url: "lullia.com.br",
  audio: "brands/lullia/audio/test-b-sound.wav",
  standInLabel: null,
};

const C = LULLIA.colors;
const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const outExpo = Easing.bezier(0.16, 1, 0.3, 1);

export const PolloPilotCut: React.FC<PolloPilotCutProps> = (p) => {
  useLulliaFonts();
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const clipF = Math.round(p.clipS * fps);
  const xf = Math.round(p.crossfadeS * fps);
  const push = interpolate(frame, [0, clipF], [1, 1.045]);
  const clipOpacity = interpolate(frame, [0, 6, clipF - xf, clipF], [0, 1, 1, 0], clamp);
  const cardStart = clipF - xf;
  const r = interpolate(frame, [cardStart + xf, cardStart + xf + 1.2 * fps], [0, 1], { ...clamp, easing: outExpo });
  const sub = interpolate(frame, [cardStart + xf + 0.6 * fps, cardStart + xf + 1.4 * fps], [0, 1], { ...clamp, easing: outExpo });

  return (
    <AbsoluteFill style={{ background: C.black }}>
      {p.audio ? <Audio src={staticFile(p.audio)} /> : null}
      <Sequence durationInFrames={clipF}>
        <AbsoluteFill style={{ opacity: clipOpacity, transform: `scale(${push})` }}>
          <OffthreadVideo src={staticFile(p.clip)} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        </AbsoluteFill>
        {/* Gentle bottom vignette for legibility continuity with the end card. */}
        <AbsoluteFill style={{ background: `linear-gradient(180deg, transparent 60%, ${C.black}aa 100%)`, opacity: clipOpacity }} />
      </Sequence>
      <Sequence from={cardStart}>
        <AbsoluteFill style={{ background: C.nero, opacity: interpolate(frame, [cardStart, cardStart + xf], [0, 1], clamp), alignItems: "center", justifyContent: "center", gap: 48, padding: "192px 130px 384px 65px" }}>
          <div style={{ transform: `translateY(${(1 - r) * 18}px)` }}><LulliaLockup height={92} reveal={r} /></div>
          <div style={{ height: 1, width: 260 * sub, background: C.latao }} />
          <div style={{ opacity: sub, fontFamily: LULLIA.fonts.sans, fontWeight: 300, fontSize: 30, letterSpacing: "0.05em", color: C.pedra, textAlign: "center" }}>{p.descriptor}</div>
          <div style={{ opacity: sub, fontFamily: LULLIA.fonts.sans, fontWeight: 400, fontSize: 22, letterSpacing: "0.32em", textTransform: "uppercase", color: C.pedra }}>{p.url}</div>
        </AbsoluteFill>
      </Sequence>
      {p.standInLabel ? (
        <div style={{ position: "absolute", top: 40, right: 40, padding: "10px 18px", border: "2px solid #e5484d", color: "#e5484d", fontFamily: "Jost, sans-serif", fontSize: 24, letterSpacing: "0.12em", textTransform: "uppercase" }}>{p.standInLabel}</div>
      ) : null}
    </AbsoluteFill>
  );
};
