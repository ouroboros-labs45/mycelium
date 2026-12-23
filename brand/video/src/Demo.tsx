import React from "react";
import { AbsoluteFill, Html5Audio, Sequence, staticFile, useCurrentFrame } from "remotion";
import { Sting, useBrandFonts } from "./Sting";
import { COL, Callout, Camera, CaptionPlate, ChapterCard, DoodleCallout, Ident, Screen, SyntheticChip, camAt } from "./ui";
import { clamp, easeGrow, prog } from "./anim";
import { FPS } from "./timeline.mjs";
import d3 from "./edits/demo-3min.json";
import d5 from "./edits/demo-5min.json";

export type Beat = { from: number; to: number; chapter: string; caption: string; camera: Camera; callout?: Callout; slot?: "FACE" | "VOICE" };
export type Edit = { src: string; title: string; beats: Beat[] };
export const EDITS: Record<string, Edit> = { "demo-3min": d3 as Edit, "demo-5min": d5 as Edit };

const IDENT = 3, END = 4, WHIP = 0.22;
const DUCK = Math.pow(10, -12 / 20);

function plan(e: Edit) {
  let t = IDENT;
  const items = e.beats.map((b, i) => {
    const start = t, len = b.to - b.from;
    t += len;
    const prev = e.beats[i - 1];
    const newChapter = !prev || prev.chapter !== b.chapter;
    return { b, i, start, len, newChapter };
  });
  // chapter numbers count chapter changes
  let n = 0;
  const numbered = items.map((it) => ({ ...it, n: it.newChapter ? ++n : n }));
  return { items: numbered, endStart: t, total: t + END };
}

export const calcDemo = ({ props }: { props: { edit: string } }) => ({ durationInFrames: Math.round(plan(EDITS[props.edit]).total * FPS) });

export const DemoEdit: React.FC<{ edit: string; bed: string }> = ({ edit, bed }) => {
  useBrandFonts();
  const E = EDITS[edit], P = plan(E);
  const frame = useCurrentFrame(), t = frame / FPS;
  // whip / blur between chapters: 220 ms centred on the cut
  let whip = 0;
  for (const it of P.items) if (it.newChapter && it.i > 0) whip = Math.max(whip, clamp(1 - Math.abs(t - it.start) / (WHIP / 2)));
  const cur = P.items.find((it) => t >= it.start && t < it.start + it.len);
  const inEnd = t >= P.endStart - 0.3;
  const volume = (f: number) => {
    const tt = f / FPS;
    let v = 0.5 * easeGrow(prog(tt, 0, 2)) * (1 - easeGrow(prog(tt, P.total - 3, P.total - 0.2)));
    // duck wherever a VOICE slot is marked (smoothed 0.4 s)
    let duck = 0;
    for (const it of P.items) if (it.b.slot === "VOICE") duck = Math.max(duck, prog(tt, it.start - 0.2, it.start + 0.2) * (1 - prog(tt, it.start + it.len - 0.2, it.start + it.len + 0.2)));
    return v * (1 - duck * (1 - DUCK));
  };
  return (
    <AbsoluteFill style={{ background: COL.soil }}>
      <Html5Audio src={staticFile(`audio/${bed}.wav`)} volume={volume} />
      <div style={{ position: "absolute", inset: 0, filter: `blur(${whip * 16}px)`, transform: `scale(${1 + whip * 0.025})` }}>
        {P.items.map((it) => (
          <Sequence key={it.i} from={Math.round(it.start * FPS)} durationInFrames={Math.round(it.len * FPS)} layout="none">
            <BeatLayer edit={E} it={it} />
          </Sequence>
        ))}
      </div>
      {cur && cur.newChapter && <ChapterCard n={cur.n} title={cur.b.chapter} t={t - cur.start} len={Math.min(3.4, cur.len)} left={96} bottom={236} frame={frame} />}
      {cur && <Caption it={cur} t={t} />}
      {t >= IDENT - 0.1 && !inEnd && <SyntheticChip top={40} right={48} opacity={easeGrow(prog(t, IDENT, IDENT + 0.5)) * (1 - easeGrow(prog(t, P.endStart - 0.3, P.endStart)))} />}
      <Sequence from={0} durationInFrames={IDENT * FPS}><Ident t={t} len={IDENT} /></Sequence>
      <Sequence from={Math.round((P.endStart - 0.3) * FPS)} durationInFrames={Math.round((END + 0.3) * FPS)}>
        <div style={{ position: "absolute", inset: 0, opacity: easeGrow(prog(t, P.endStart - 0.3, P.endStart + 0.1)) }}>
          <Sequence from={-681}><Sting layout="16x9" audio={false} /></Sequence>
        </div>
      </Sequence>
    </AbsoluteFill>
  );
};

const Caption: React.FC<{ it: ReturnType<typeof plan>["items"][number]; t: number }> = ({ it, t }) => {
  const lt = t - it.start;
  const o = easeGrow(prog(lt, 0.3, 0.8)) * (1 - easeGrow(prog(lt, it.len - 0.4, it.len)));
  return <CaptionPlate text={it.b.caption} opacity={o} bottom={72} w={1920} />;
};

const BeatLayer: React.FC<{ edit: Edit; it: ReturnType<typeof plan>["items"][number] }> = ({ edit, it }) => {
  const f = useCurrentFrame();
  const lt = f / FPS;
  const k = f / (it.len * FPS);
  const cam = camAt(it.b.camera, k);
  return (
    <>
      <Screen src={edit.src} startFrom={Math.round(it.b.from * FPS)} w={1920} h={1080} cam={cam} />
      {it.b.callout && <DoodleCallout callout={it.b.callout} cam={cam} w={1920} h={1080} frame={f} lt={lt} len={it.len} id={1100 + it.i * 97} />}
    </>
  );
};
