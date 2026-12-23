import React from "react";
import { Composition } from "remotion";
import { Sting } from "./Sting";
import { DemoEdit, calcDemo } from "./Demo";
import { KB_DURATION, KB_FORMATS, KitBreeze } from "./KitBreeze";
import { LAYOUTS } from "./layouts";
import { DURATION, FPS } from "./timeline.mjs";

const comps = [
  { id: "Sting", key: "16x9" },
  { id: "Sting-1x1", key: "1x1" },
  { id: "Sting-9x16", key: "9x16" },
] as const;

export const Root: React.FC = () => (
  <>
    {(["4x5", "9x16"] as const).map((fmt) => (
      <Composition
        key={fmt}
        id={`KitBreeze-${fmt}`}
        component={KitBreeze}
        durationInFrames={KB_DURATION * FPS}
        fps={FPS}
        width={KB_FORMATS[fmt].w}
        height={KB_FORMATS[fmt].h}
        defaultProps={{ format: fmt }}
      />
    ))}
    {["demo-3min", "demo-5min"].map((e) => (
      <Composition key={e} id={`DemoEdit-${e}`} component={DemoEdit as any} durationInFrames={30} fps={FPS} width={1920} height={1080}
        defaultProps={{ edit: e, bed: `bed-${e.slice(5)}` }} calculateMetadata={calcDemo as any} />
    ))}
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
