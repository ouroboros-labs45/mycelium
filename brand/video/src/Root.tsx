import React from "react";
import { Composition } from "remotion";
import { Sting } from "./Sting";
import { LAYOUTS } from "./layouts";
import { DURATION, FPS } from "./timeline.mjs";

const comps = [
  { id: "Sting", key: "16x9" },
  { id: "Sting-1x1", key: "1x1" },
  { id: "Sting-9x16", key: "9x16" },
] as const;

export const Root: React.FC = () => (
  <>
    {comps.map((c) => (
      <Composition
        key={c.id}
        id={c.id}
        component={Sting}
        durationInFrames={DURATION * FPS}
        fps={FPS}
        width={LAYOUTS[c.key].w}
        height={LAYOUTS[c.key].h}
        defaultProps={{ layout: c.key }}
      />
    ))}
  </>
);
