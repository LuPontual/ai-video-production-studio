import React from "react";
import { Composition } from "remotion";
import { VerticalReel } from "./compositions/VerticalReel/VerticalReel";
import { defaultVerticalReelProps, verticalReelSchema } from "./schema";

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
  </>
);
