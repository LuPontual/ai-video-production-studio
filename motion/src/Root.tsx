import React from "react";
import { Composition } from "remotion";
import { VerticalReel } from "./compositions/VerticalReel/VerticalReel";
import { defaultVerticalReelProps, verticalReelSchema } from "./schema";
import { defaultLulliaBaselineProps, LulliaBaseline, lulliaBaselineSchema } from "./compositions/LulliaBaseline/LulliaBaseline";
import baselineTimeline from "./compositions/LulliaBaseline/timeline.json";
import { ASPECTS, BRAND_MOTION_TIMELINE, defaultLulliaBrandMotionProps, LulliaBrandMotion, lulliaBrandMotionSchema } from "./compositions/LulliaBrandMotion/LulliaBrandMotion";
import { defaultPolloPilotCutProps, PolloPilotCut, polloPilotCutSchema } from "./compositions/PolloPilotCut/PolloPilotCut";
import { GeoNarratedReel, geoNarratedReelSchema } from "./compositions/GeoNarratedReel/GeoNarratedReel";
import geoDefaults from "./compositions/GeoNarratedReel/default-props.json";
import { LuluCloneReel, luluCloneReelSchema } from "./compositions/LuluCloneReel/LuluCloneReel";
import luluDefaults from "./compositions/LuluCloneReel/default-props.json";
import { CozyNightLoop, cozyNightLoopSchema, defaultCozyNightLoopProps } from "./compositions/CozyNightLoop/CozyNightLoop";

export const FPS = 30;

export const RemotionRoot: React.FC = () => (
  <>
    {/* Preset vertical_1080 (config/export-presets.yaml): 1080x1920, 30 fps. Duration comes from props. */}
    <Composition
      id="VerticalReel"
      component={VerticalReel}
      width={1080}
      height={1920}
      fps={FPS}
      durationInFrames={defaultVerticalReelProps.durationS * FPS}
      schema={verticalReelSchema}
      defaultProps={defaultVerticalReelProps}
      calculateMetadata={({ props }) => ({ durationInFrames: Math.round(props.durationS * FPS) })}
    />
    {/* Test A — baseline, preset horizontal_1080. */}
    <Composition
      id="LulliaBaseline"
      component={LulliaBaseline}
      width={1920}
      height={1080}
      fps={baselineTimeline.fps}
      durationInFrames={Math.round(baselineTimeline.durationS * baselineTimeline.fps)}
      schema={lulliaBaselineSchema}
      defaultProps={defaultLulliaBaselineProps}
    />
    {/* Tests C + E — one master; `aspect` selects 16:9 / 9:16 / 1:1. */}
    <Composition
      id="LulliaBrandMotion"
      component={LulliaBrandMotion}
      width={1080}
      height={1920}
      fps={FPS}
      durationInFrames={BRAND_MOTION_TIMELINE.durationS * FPS}
      schema={lulliaBrandMotionSchema}
      defaultProps={defaultLulliaBrandMotionProps}
      calculateMetadata={({ props }) => ({ width: ASPECTS[props.aspect].width, height: ASPECTS[props.aspect].height, durationInFrames: Math.round((props.durationS ?? BRAND_MOTION_TIMELINE.durationS) * FPS) })}
    />
    {/* Test B — existing generated pilot clip + end card, preset vertical_1080. */}
    <Composition
      id="PolloPilotCut"
      component={PolloPilotCut}
      width={1080}
      height={1920}
      fps={FPS}
      durationInFrames={(defaultPolloPilotCutProps.clipS + defaultPolloPilotCutProps.endCardS) * FPS}
      schema={polloPilotCutSchema}
      defaultProps={defaultPolloPilotCutProps}
      calculateMetadata={({ props }) => ({ durationInFrames: Math.round((props.clipS + props.endCardS - props.crossfadeS) * FPS) })}
    />
    {/* Test D — Cozy Dreams night loop, 1920x1080 @ 24 fps (matches the Cozy scene engine). */}
    <Composition
      id="CozyNightLoop"
      component={CozyNightLoop}
      width={1920}
      height={1080}
      fps={24}
      durationInFrames={defaultCozyNightLoopProps.durationS * 24}
      schema={cozyNightLoopSchema}
      defaultProps={defaultCozyNightLoopProps}
      calculateMetadata={({ props }) => ({ durationInFrames: Math.round(props.durationS * 24) })}
    />
    {/* GEO narrated reel (LULLIA), preset vertical_1080; duration from the measured narration timeline. */}
    <Composition
      id="GeoNarratedReel"
      component={GeoNarratedReel}
      width={1080}
      height={1920}
      fps={FPS}
      durationInFrames={Math.round(geoDefaults.durationS * FPS)}
      schema={geoNarratedReelSchema}
      defaultProps={geoDefaults as never}
      calculateMetadata={({ props }) => ({ durationInFrames: Math.round(props.durationS * FPS) })}
    />
  {/* Lulu Clone pilot (LULLIA): real recorded voice + kinetic type, preset vertical_1080; duration from props. */}
    <Composition
      id="LuluCloneReel"
      component={LuluCloneReel}
      width={1080}
      height={1920}
      fps={FPS}
      durationInFrames={Math.round(luluDefaults.durationS * FPS)}
      schema={luluCloneReelSchema}
      defaultProps={luluDefaults as never}
      calculateMetadata={({ props }) => ({ durationInFrames: Math.round(props.durationS * FPS) })}
    />
  </>
);
