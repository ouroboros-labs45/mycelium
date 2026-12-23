import React, { useEffect, useMemo, useState } from "react";
import { AbsoluteFill, Html5Audio, continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { tokens as K } from "../../tokens/tokens";
import { WORDMARK_D, WORDMARK_CELL } from "./generated/wordmark";
import { T } from "./timeline.mjs";
import {
  Cubic, P, cubicAt, cubicD, cubicTan, easeGrow, easeSplit, hypha, lerp, lerpCubic, lerpP, prog, rng, straight,
} from "./anim";
import { Layout, LAYOUTS, Lbl, NodeId } from "./layouts";
import { KALAM, Note, RArrow, RCircle, RLine, RPath, Swipe } from "./rough";

const C = {
  bg: K["soil-900"], bone: K["bone-900"], boneDim: K["bone-300"], spore: K["spore-400"], sporeGlow: K["spore-glow"],
  saffron: K["saffron-400"], chili: K["chili-400"], mist: K["mist-400"],
};
const SERIF = K["font-display"], SANS = K["font-sans"], MONO = K["font-mono"];

// ------------------------------------------------------------------ the m mark (brand/tools/wordmark.py MARK)
export const MARK_SEGS: Cubic[] = [
  straight([9, 36], [9, 22]),
  [[9, 22], [9, 15], [23, 15], [23, 22]],
  straight([23, 22], [23, 36]),
  [[23, 22], [23, 15], [37, 15], [37, 22]],
  straight([37, 22], [37, 36]),
];

// ------------------------------------------------------------------ network topology
type EdgeSpec = { id: string; from: NodeId; to: NodeId; bend: number; win: number[]; mark?: number };
const E = T.edges;
const EDGES: EdgeSpec[] = [
  { id: "trunk", from: "R", to: "J1", bend: 0.06, win: E.trunk, mark: 0 },
  { id: "P", from: "J1", to: "P", bend: -0.2, win: E.P, mark: 1 },
  { id: "Pr", from: "P", to: "Pr", bend: 0.08, win: E.Pr, mark: 2 },
  { id: "J3", from: "P", to: "J3", bend: -0.22, win: E.J3, mark: 3 },
  { id: "Ra", from: "J3", to: "Ra", bend: 0.1, win: E.Ra, mark: 4 },
  { id: "J2", from: "R", to: "J2", bend: 0.1, win: E.J2 },
  { id: "C", from: "J2", to: "C", bend: -0.12, win: E.C },
  { id: "S", from: "Pr", to: "S", bend: 0.12, win: E.S },
];
const TWIGS: { e: string; t: number; side: number; len: number }[] = [
  { e: "trunk", t: 0.35, side: 1, len: 0.95 }, { e: "trunk", t: 0.7, side: -1, len: 0.7 },
  { e: "P", t: 0.5, side: -1, len: 1.0 }, { e: "P", t: 0.8, side: 1, len: 0.7 },
  { e: "Pr", t: 0.55, side: 1, len: 0.9 }, { e: "J3", t: 0.55, side: 1, len: 1.0 },
  { e: "Ra", t: 0.45, side: -1, len: 0.8 }, { e: "Ra", t: 0.8, side: 1, len: 0.65 },
  { e: "C", t: 0.5, side: 1, len: 0.8 }, { e: "J2", t: 0.55, side: -1, len: 0.8 },
  { e: "S", t: 0.45, side: -1, len: 0.9 }, { e: "S", t: 0.75, side: 1, len: 0.6 },
];

function buildGeometry(L: Layout) {
  const N = L.nodes;
  const edges: Record<string, Cubic> = {};
  for (const e of EDGES) edges[e.id] = hypha(N[e.from], N[e.to], e.bend);
  const rand = rng(1123);
  const twigs = TWIGS.map((tw, i) => {
    const parent = edges[tw.e];
    const p0 = cubicAt(parent, tw.t);
    const tan = cubicTan(parent, tw.t);
    const ang = Math.atan2(tan[1], tan[0]) + tw.side * (0.75 + rand() * 0.5);
    const len = tw.len * 105 * L.u;
    const p1: P = [p0[0] + Math.cos(ang) * len, p0[1] + Math.sin(ang) * len];
    return { ...tw, i, cubic: hypha(p0, p1, tw.side * (0.12 + rand() * 0.1)), end: p1 };
  });
  // mist: Ratings -> Payouts, arcing over the top
  const a = N.Ra, b = N.P;
  const dx = b[0] - a[0], dy = b[1] - a[1], len = Math.hypot(dx, dy);
  let nx = -dy / len, ny = dx / len;
  if (ny > 0) { nx = -nx; ny = -ny; }
  const bulge = L.mistBulge * len;
  const mist: Cubic = [a, [a[0] + dx * 0.3 + nx * bulge, a[1] + dy * 0.3 + ny * bulge],
    [a[0] + dx * 0.7 + nx * bulge, a[1] + dy * 0.7 + ny * bulge], b];
  // mark in screen space
  const m = L.lockup.mark;
  const mp = (p: P): P => [m.ox + m.s * p[0], m.oy + m.s * p[1]];
  const markSegs = MARK_SEGS.map((c) => c.map(mp) as Cubic);
  const feet: P[] = [mp([9, 37]), mp([23, 37]), mp([37, 37])];
  // dust
  const r2 = rng(77);
  const dust = Array.from({ length: 38 }, () => ({
    x: r2() * L.w, y: r2() * L.h, r: 0.8 + r2() * 1.6, o: 0.06 + r2() * 0.14, v: 2 + r2() * 5, ph: r2() * 6.28,
  }));
  return { edges, twigs, mist, markSegs, feet, dust };
}

// ------------------------------------------------------------------ fonts
export function useBrandFonts() {
  const [handle] = useState(() => delayRender("brand fonts"));
  useEffect(() => {
    const face = (family: string, file: string, style = "normal", weight = "400") =>
      new FontFace(family, `url(${staticFile("fonts/" + file)})`, { style, weight });
    const faces = [
      face("Instrument Serif", "InstrumentSerif-Regular.ttf"),
      face("Instrument Serif", "InstrumentSerif-Italic.ttf", "italic"),
      face("Geist", "Geist-Variable.ttf", "normal", "100 900"),
      face("Geist Mono", "GeistMono-Variable.ttf", "normal", "100 900"),
      face("Kalam", "Kalam-Regular.ttf"),
      face("Kalam", "Kalam-Bold.ttf", "normal", "700"),
    ];
    Promise.all(faces.map((f) => f.load()))
      .then((l) => { l.forEach((f) => (document.fonts as any).add(f)); continueRender(handle); })
      .catch((e) => { console.error(e); continueRender(handle); });
  }, [handle]);
}

// ------------------------------------------------------------------ small pieces
function Label({ x, y, lbl, text, fill, size, opacity, base }: {
  x: number; y: number; lbl?: Lbl; text: string[]; fill: string; size: number; opacity: number; base?: Lbl;
}) {
  if (opacity <= 0.001) return null;
  const o = lbl ?? base ?? { dx: 0, dy: 0 };
  const lines = o.lines ?? text;
  return (
    <text x={x + o.dx} y={y + o.dy} textAnchor={o.anchor ?? "middle"} fill={fill} opacity={opacity}
      style={{ fontFamily: MONO, fontSize: size, letterSpacing: "0.14em", fontFeatureSettings: K["features-numbers"] }}>
      {lines.map((ln, i) => (
        <tspan key={i} x={x + o.dx} dy={i === 0 ? 0 : size * 1.4}>{ln}</tspan>
      ))}
    </text>
  );
}

const CharReveal: React.FC<{ lines: string[]; t: number; start: number; cps: number }> = ({ lines, t, start, cps }) => {
  let idx = 0;
  return (
    <>
      {lines.map((ln, li) => (
        <div key={li} style={{ whiteSpace: "pre" }}>
          {ln.split("").map((ch, ci) => {
            const i = idx++;
            const o = easeGrow(prog(t, start + i / cps, start + i / cps + 0.24));
            return <span key={ci} style={{ opacity: o }}>{ch}</span>;
          })}
        </div>
      ))}
    </>
  );
};

// ------------------------------------------------------------------ the scene
export const Sting: React.FC<{ layout: keyof typeof LAYOUTS; audio?: boolean }> = ({ layout, audio = true }) => {
  useBrandFonts();
  const L = LAYOUTS[layout];
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const G = useMemo(() => buildGeometry(L), [L]);
  const u = L.u;
  const N = L.nodes;
  const labelSize = 22 * u;
  const ns = layout === "9x16" ? 56 : 46; // Kalam note size (readable on a phone)
  const cx = L.w / 2, cy = L.h / 2;

  // ---- global timing
  const em = easeSplit(prog(t, T.morph[0], T.morph[1])); // 0 network -> 1 m
  const preCam = 1 + 0.04 * easeSplit(prog(t, T.push[0], T.push[1])) + 0.015 * prog(t, T.push[1], T.morph[0]);
  const cam0 = t < T.morph[0] ? preCam : lerp(preCam, 1, em);
  const cam = cam0 * (1 + (L.netScale ?? 0) * (1 - em));
  const liftY = -L.lift * easeGrow(prog(t, T.lift[0], T.lift[1]));
  const extrasOut = 1 - easeGrow(prog(t, T.extrasOut[0], T.extrasOut[1]));
  const retractP = (_i: number) => easeSplit(prog(t, T.retract[0], T.retract[1])); // one calm, simultaneous contraction

  // ---- spore cell
  const dockP = easeGrow(prog(t, T.dotDock[0], T.dotDock[1]));
  const dotP = easeGrow(prog(t, T.dotIn[0], T.dotIn[1]));
  const foot0 = G.feet[0];
  const markS = L.lockup.mark.s;
  let sporePos: P = lerpP([cx, cy], N.R, dockP);
  if (t >= T.morph[0]) sporePos = lerpP(N.R, foot0, em);
  const sporeR = lerp(14 * u, 4.6 * markS, em) * dotP;
  const breathe = 0.5 + 0.5 * Math.sin(((t - T.dotIn[0]) / 3.4) * Math.PI * 2);
  const pulseP = prog(t, T.pulse, T.pulse + 1.1);
  const bump = Math.sin(pulseP * Math.PI);
  const glowR = sporeR * (5.4 + 1.2 * breathe + 1.6 * bump);
  const glowO = easeGrow(prog(t, T.dotIn[0], T.dotIn[1] + 0.4)) * (0.78 + 0.22 * breathe + 0.25 * bump);

  // ---- text step 2
  const portrait = L.h > L.w;
  const txt = { ...L.text, lines: layout === "16x9" ? ["Day one: one cell", "doing everything."] : ["Day one:", "one cell doing", "everything."] };
  const SCRIBBLE = "payouts. prep. suppliers. mild panic.";
  const scribN = Math.max(0, Math.floor((t - T.scribble) * T.scribbleCps));
  const blockH = txt.lines.length * txt.size * 1.04;
  const scribTop = txt.mode === "beside" ? N.R[1] + blockH / 2 + 8 : N.R[1] + txt.gap + blockH + 6;
  const scribLeft = txt.mode === "beside" ? N.R[0] + txt.gap : 110;
  const textO = 1 - easeGrow(prog(t, T.textOut[0], T.textOut[1]));
  const textStyle: React.CSSProperties = txt.mode === "beside"
    ? { left: N.R[0] + txt.gap, top: N.R[1], transform: "translateY(-50%)", textAlign: "left" }
    : { left: 110, top: N.R[1] + txt.gap, textAlign: "left" };

  // ---- counter
  const count = Math.round(115 + 24 * easeSplit(prog(t, T.counterTick[0], T.counterTick[1])));
  const counterO = easeGrow(prog(t, T.counterIn[0], T.counterIn[1])) * extrasOut;
  const capO = easeGrow(prog(t, T.captionIn, T.captionIn + 0.7)) * (1 - easeGrow(prog(t, T.captionOut[0], T.captionOut[1]))) * extrasOut;

  // ---- split
  const splitP = easeSplit(prog(t, T.split[0], T.split[1]));
  const splitting = t >= T.split[0];

  const cellR = 9 * u;
  const strokeW = 2.2 * u;

  // cell with pop: rough disc, crossfades to a crisp disc when it becomes part of the m mark
  const crispK = Math.min(1, em * 8);
  let cellId = 100;
  const cell = (id: NodeId, pop: number, pos: P, r: number, scale = 1) => {
    const s0 = easeGrow(prog(t, pop, pop + 0.5)) * scale;
    const rp = prog(t, pop, pop + 0.9);
    const sid = cellId += 7;
    const isFoot = id === "Pr" || id === "Ra";
    return (
      <g key={id}>
        {rp > 0 && rp < 1 && (
          <RCircle cx={pos[0]} cy={pos[1]} r={r * (1 + 3.2 * easeGrow(rp))} frame={frame} id={sid + 1} color={C.bone}
            sw={1.4 * u} opacity={(1 - rp) * 0.5} />
        )}
        {s0 > 0.001 && <RCircle cx={pos[0]} cy={pos[1]} r={r * s0} solid frame={frame} id={sid} color={C.bone} sw={1.2 * u}
          roughness={1.4} opacity={isFoot ? 1 - crispK : 1} />}
        {isFoot && s0 > 0.001 && crispK > 0 && <circle cx={pos[0]} cy={pos[1]} r={r * s0} fill={C.bone} opacity={crispK} />}
      </g>
    );
  };
  const nameOpacity = (pop: number) => easeGrow(prog(t, pop + 0.15, pop + 0.65)) * extrasOut;

  // junction dots
  const junctions: NodeId[] = ["J1", "J3", "J2"];
  const junctionEdge: Record<string, string> = { J1: "trunk", J3: "J3", J2: "J2" };

  // ---- chili
  const cStart = N.C;
  const cv = L.chiliVec, cvl = Math.hypot(cv[0], cv[1]);
  const cdir: P = [cv[0] / cvl, cv[1] / cvl];
  const cA: P = [cStart[0] + cdir[0] * (cellR + 16 * u), cStart[1] + cdir[1] * (cellR + 16 * u)];
  const cB: P = [cStart[0] + cv[0], cStart[1] + cv[1]];
  const chiliP = easeGrow(prog(t, T.chili[0], T.chili[1]));
  const cE: P = lerpP(cA, cB, chiliP);
  const cPerp: P = [-cdir[1], cdir[0]];
  const chiliEnd = easeGrow(prog(t, T.chili[1] - 0.2, T.chili[1] + 0.3));
  const cMid: P = lerpP(cA, cB, 0.5);

  // ---- ring
  const ringP = easeGrow(prog(t, T.ring[0], T.ring[1]));
  const ringR = 27 * u;

  // ---- mist
  const mistDraw = easeGrow(prog(t, T.mist[0], T.mist[1]));
  const mistOut = 1 - easeGrow(prog(t, T.extrasOut[0] - 0.2, T.extrasOut[1]));
  const arrive = prog(t, T.mistArrive, T.mistArrive + 1.0);

  const markStroke = 2.6 * markS;
  const wordO = easeGrow(prog(t, T.wordIn[0], T.wordIn[1]));
  const taglineO = easeGrow(prog(t, T.tagline, T.tagline + 0.9));
  const swipeP = prog(t, T.swipe, T.swipe + 0.55);
  const signO = easeGrow(prog(t, T.signoff, T.signoff + 0.8));

  const dustParallax = 1 + (cam - 1) * 0.45;

  const alignStyle = (a: "left" | "center" | "right", x: number): React.CSSProperties =>
    a === "left" ? { left: x, textAlign: "left" } : a === "right" ? { right: L.w - x, textAlign: "right" }
      : { left: x, transform: "translateX(-50%)", textAlign: "center" };

  return (
    <AbsoluteFill style={{ background: C.bg, overflow: "hidden" }}>
      {audio && <Html5Audio src={staticFile("audio/sting.wav")} />}
      <svg width={L.w} height={L.h} viewBox={`0 0 ${L.w} ${L.h}`} style={{ position: "absolute", inset: 0 }}>
        <defs>
          <radialGradient id="glow">
            <stop offset="0%" stopColor={C.spore} stopOpacity={0.28} />
            <stop offset="100%" stopColor={C.spore} stopOpacity={0} />
          </radialGradient>
          <mask id="mistMask" maskUnits="userSpaceOnUse" x={0} y={0} width={L.w} height={L.h}>
            <path d={cubicD(G.mist)} fill="none" stroke="#fff" strokeWidth={14} strokeLinecap="round"
              pathLength={1} strokeDasharray={1} strokeDashoffset={1 - mistDraw} />
          </mask>
        </defs>

        {/* dust: soft parallax, very quiet */}
        <g transform={`translate(${cx} ${cy}) scale(${dustParallax}) translate(${-cx} ${-cy})`}>
          {G.dust.map((d, i) => (
            <circle key={i} cx={d.x + Math.sin(t * 0.3 + d.ph) * 6 - t * d.v * 0.4} cy={d.y - t * d.v * 0.25}
              r={d.r} fill={C.boneDim} opacity={d.o * easeGrow(prog(t, 1.5, 4))} />
          ))}
        </g>

        <g transform={`translate(${cx} ${cy}) scale(${cam}) translate(${-cx} ${-cy})`}>
          <g transform={`translate(0 ${liftY})`}>
            {/* twigs */}
            {G.twigs.map((tw) => {
              const parent = EDGES.find((e) => e.id === tw.e)!;
              const start = lerp(parent.win[0], parent.win[1], tw.t) + 0.05;
              const p = easeGrow(prog(t, start, start + 1.0)) * (1 - retractP(tw.i));
              if (p <= 0.002) return null;
              return (
                <g key={tw.i}>
                  <RPath d={cubicD(tw.cubic)} frame={frame} id={300 + tw.i * 5} color={C.bone} sw={strokeW * 0.7} opacity={0.5} p={p} roughness={1.6} />
                  {p > 0.98 && <circle cx={tw.end[0]} cy={tw.end[1]} r={2.4 * u} fill={C.boneDim} opacity={0.6} />}
                </g>
              );
            })}

            {/* hyphae */}
            {EDGES.map((e, i) => {
              const base = G.edges[e.id];
              let p = easeGrow(prog(t, e.win[0], e.win[1]));
              let c = base, w = strokeW;
              if (e.mark !== undefined) {
                c = lerpCubic(base, G.markSegs[e.mark], em);
                w = lerp(strokeW, markStroke, em);
              } else p *= 1 - retractP(i);
              if (p <= 0.002) return null;
              const k = e.mark !== undefined ? Math.min(1, em * 8) : 0;
              return (
                <g key={e.id}>
                  {k < 1 && <RPath d={cubicD(c)} frame={frame} id={200 + i * 13} color={C.bone} sw={w * 1.05} opacity={0.92 * (1 - k)} p={p} />}
                  {k > 0 && <path d={cubicD(c)} fill="none" stroke={C.bone} strokeWidth={w} opacity={k} strokeLinecap="round" strokeLinejoin="round" />}
                </g>
              );
            })}

            {/* split stems */}
            {splitting && (["M", "T"] as NodeId[]).map((id, i) => {
              const pos = lerpP(N.S, N[id], splitP);
              const rp = 1 - retractP(9 + i);
              if (rp <= 0.002) return null;
              return (
                <RPath key={id} d={cubicD(hypha(N.S, pos, i === 0 ? 0.1 : -0.1))} frame={frame} id={260 + i * 9} color={C.bone}
                  sw={strokeW * 1.05} opacity={0.92 * rp} />
              );
            })}

            {/* junction dots */}
            {junctions.map((id) => {
              const e = EDGES.find((x) => x.id === junctionEdge[id])!;
              const s = easeGrow(prog(t, e.win[1] - 0.05, e.win[1] + 0.4)) * (1 - easeSplit(prog(t, T.morph[0], T.morph[0] + 0.8)));
              if (s <= 0.002) return null;
              return <circle key={id} cx={N[id][0]} cy={N[id][1]} r={3.4 * u * s} fill={C.boneDim} opacity={0.8} />;
            })}

            {/* mist memory read: Ratings -> Payouts */}
            {mistDraw > 0.002 && (
              <g opacity={mistOut} mask="url(#mistMask)">
                <RPath d={cubicD(G.mist)} frame={frame} id={410} color={C.mist} sw={3.6 * u} dash={`0.1 ${13 * u}`} />
              </g>
            )}
            {arrive > 0 && arrive < 1 && (
              <RCircle cx={N.P[0]} cy={N.P[1]} r={cellR * (1.4 + 3.4 * easeGrow(arrive))} frame={frame} id={420} color={C.mist}
                sw={1.8 * u} opacity={(1 - arrive) * 0.7 * extrasOut} />
            )}

            {/* red line: Credit never chases family clients; scribbled out with an X */}
            {chiliP > 0.002 && (
              <g opacity={extrasOut}>
                <RLine x1={cA[0]} y1={cA[1]} x2={cE[0]} y2={cE[1]} frame={frame} id={430} color={C.chili} sw={2.8 * u} />
                {chiliEnd > 0.01 && <>
                  <RLine x1={cB[0] + cdir[0] * 6 * u - 20 * u} y1={cB[1] - 20 * u} x2={cB[0] + cdir[0] * 6 * u + 20 * u} y2={cB[1] + 20 * u}
                    frame={frame} id={440} color={C.chili} sw={4 * u} p={chiliEnd} />
                  <RLine x1={cB[0] + cdir[0] * 6 * u + 20 * u} y1={cB[1] - 20 * u} x2={cB[0] + cdir[0] * 6 * u - 20 * u} y2={cB[1] + 20 * u}
                    frame={frame} id={450} color={C.chili} sw={4 * u} p={easeGrow(prog(chiliEnd, 0.4, 1))} />
                </>}
              </g>
            )}

            {/* cells */}
            {cell("P", T.pops.P, N.P, cellR, 1 - easeSplit(prog(t, T.morph[0], T.morph[0] + 0.8)))}
            {cell("C", T.pops.C, N.C, cellR, 1 - retractP(6))}
            {cell("Pr", T.pops.Pr, lerpP(N.Pr, G.feet[1], em), lerp(cellR, 3 * markS, em))}
            {cell("Ra", T.pops.Ra, lerpP(N.Ra, G.feet[2], em), lerp(cellR, 3 * markS, em))}
            {!splitting && cell("S", T.pops.S, N.S, cellR, 1 - retractP(7))}
            {splitting && (["M", "T"] as NodeId[]).map((id, i) => {
              const pos = lerpP(N.S, N[id], splitP);
              const s = easeGrow(prog(t, T.split[0], T.split[0] + 0.25)) * (1 - retractP(9 + i));
              return s > 0.002 ? <circle key={id} cx={pos[0]} cy={pos[1]} r={cellR * s} fill={C.bone} /> : null;
            })}

            {/* saffron ring: a human decides */}
            {ringP > 0.002 && (
              <RCircle cx={N.P[0]} cy={N.P[1]} r={ringR} frame={frame} id={460} color={C.saffron} sw={2.8 * u} p={ringP}
                opacity={extrasOut * (1 - easeSplit(prog(t, T.morph[0], T.morph[0] + 0.6)))} roughness={1.5} />
            )}

            {/* labels */}
            <Label x={N.P[0]} y={N.P[1]} lbl={L.labels.P} text={["PAYOUTS"]} fill={C.boneDim} size={labelSize} opacity={nameOpacity(T.pops.P)} />
            <Label x={N.Pr[0]} y={N.Pr[1]} lbl={L.labels.Pr} text={["PREP"]} fill={C.boneDim} size={labelSize} opacity={nameOpacity(T.pops.Pr)} />
            <Label x={N.Ra[0]} y={N.Ra[1]} lbl={L.labels.Ra} text={["RATINGS"]} fill={C.boneDim} size={labelSize} opacity={nameOpacity(T.pops.Ra)} />
            <Label x={N.C[0]} y={N.C[1]} lbl={L.labels.C} text={["CREDIT"]} fill={C.boneDim} size={labelSize} opacity={nameOpacity(T.pops.C)} />
            <Label x={N.S[0]} y={N.S[1]} lbl={L.labels.S} text={["SUPPLIERS"]} fill={C.boneDim} size={labelSize}
              opacity={nameOpacity(T.pops.S) * (1 - easeGrow(prog(t, T.split[0] - 0.5, T.split[0] - 0.1)))} />
            {(() => {
              const o = easeGrow(prog(t, T.split[0] + 0.3, T.split[0] + 0.75)) * (1 - easeGrow(prog(t, T.procOut[0], T.procOut[1]))) * extrasOut;
              const nx = N.S[0] + (L.proc.dx), ny = N.S[1] + L.proc.dy;
              const ax1 = portrait ? nx - 20 * u : nx + 80 * u;
              const ay1 = ny - 48 * u - (portrait ? 30 * u : 0);
              return <>
                <Note x={nx} y={ny} lines={portrait ? ["swamped →", "splits in two"] : ["swamped → splits in two"]} color={C.bone} size={ns} opacity={o} />
                <RArrow x1={ax1} y1={ay1} x2={N.S[0] - (portrait ? -12 : 10) * u} y2={N.S[1] + 20 * u} frame={frame} id={470}
                  color={C.bone} sw={2.4 * u} p={prog(t, T.split[0] + 0.35, T.split[0] + 1.15)} opacity={o} head={15 * u} />
              </>;
            })()}
            <Label x={N.M[0]} y={N.M[1]} lbl={L.labels.M} text={["MEAT"]} fill={C.boneDim} size={labelSize}
              opacity={easeGrow(prog(t, T.splitLabels, T.splitLabels + 0.5)) * extrasOut} />
            <Label x={N.T[0]} y={N.T[1]} lbl={L.labels.T} text={["STAPLES"]} fill={C.boneDim} size={labelSize}
              opacity={easeGrow(prog(t, T.splitLabels, T.splitLabels + 0.5)) * extrasOut} />
            <Note x={N.P[0] + L.ringLabel.dx} y={N.P[1] + L.ringLabel.dy} lines={["waits for you"]} color={C.saffron} size={ns} opacity={easeGrow(prog(t, T.ringLabel, T.ringLabel + 0.4)) * (1 - easeGrow(prog(t, T.ringLabelOut[0], T.ringLabelOut[1]))) * extrasOut} rot={-3} />
            <Note x={cMid[0] + L.chiliLabel.dx} y={cMid[1] + L.chiliLabel.dy + 8} lines={L.chiliLabel.lines ? ["never chases", "your auntie"] : ["never chases your auntie"]} anchor={L.chiliLabel.anchor ?? "middle"}
              color="#F0644B" size={ns} opacity={easeGrow(prog(t, T.chiliLabel, T.chiliLabel + 0.4)) * (1 - easeGrow(prog(t, T.chiliLabelOut[0], T.chiliLabelOut[1]))) * extrasOut} rot={2} />
            {/* gossip */}
            {(() => {
              const mid = cubicAt(G.mist, 0.5);
              return <Note x={mid[0]} y={mid[1] - 26 * u} lines={["gossip"]} color={C.mist} size={ns} opacity={easeGrow(prog(t, T.captionIn, T.captionIn + 0.4)) * (1 - easeGrow(prog(t, T.captionOut[0], T.captionOut[1]))) * extrasOut} rot={-4} />;
            })()}

            {/* wordmark */}
            {wordO > 0.002 && (
              <g transform={`translate(${L.lockup.word.ox} ${L.lockup.word.oy}) scale(${L.lockup.word.k})`} opacity={wordO}>
                <path d={WORDMARK_D} fill={C.bone} />
                <circle cx={WORDMARK_CELL.cx} cy={WORDMARK_CELL.cy} r={WORDMARK_CELL.r} fill={C.spore} />
              </g>
            )}

            {/* the spore cell: always last, always one glow */}
            <circle cx={sporePos[0]} cy={sporePos[1]} r={glowR} fill="url(#glow)" opacity={glowO} />
            {pulseP > 0 && pulseP < 1 && (
              <RCircle cx={sporePos[0]} cy={sporePos[1]} r={sporeR * (1 + 4.2 * easeGrow(pulseP))} frame={frame} id={490}
                color={C.spore} sw={1.6 * u} opacity={(1 - pulseP) * 0.6} />
            )}
            {sporeR > 0.01 && <RCircle cx={sporePos[0]} cy={sporePos[1]} r={sporeR} solid frame={frame} id={480} color={C.spore} sw={1.2 * u} opacity={1 - crispK} roughness={1.3} />}
            {sporeR > 0.01 && crispK > 0 && <circle cx={sporePos[0]} cy={sporePos[1]} r={sporeR} fill={C.spore} opacity={crispK} />}
          </g>
        </g>
      </svg>

      {/* captions (not camera-scaled) */}
      {textO > 0.002 && (
        <div style={{ position: "absolute", fontFamily: SERIF, fontSize: txt.size, lineHeight: 1.04, color: C.bone,
          letterSpacing: K["tracking-display"], opacity: textO, ...textStyle }}>
          <CharReveal lines={txt.lines} t={t} start={T.typeStart} cps={T.typeCps} />
        </div>
      )}

      {textO > 0.002 && scribN > 0 && (
        <div style={{ position: "absolute", left: scribLeft, top: scribTop, fontFamily: KALAM, fontSize: layout === "9x16" ? 52 : 44, color: C.boneDim,
          opacity: textO, transform: "rotate(-1.5deg)", transformOrigin: "left top", whiteSpace: "pre" }}>
          {SCRIBBLE.slice(0, scribN)}
        </div>
      )}

      {counterO > 0.002 && (
        <div style={{ position: "absolute", top: L.counter.y, transform: `translateY(-100%)${L.counter.align === "center" ? " translateX(-50%)" : ""}`,
          opacity: counterO, ...(L.counter.align === "center" ? { left: L.counter.x, textAlign: "center" } : alignStyle(L.counter.align, L.counter.x)) }}>
          <div style={{ fontFamily: SERIF, fontSize: L.counter.numSize, lineHeight: 0.95, color: C.bone,
            letterSpacing: K["tracking-display"], fontVariantNumeric: "tabular-nums" }}>{count}</div>
          <div style={{ fontFamily: MONO, fontSize: L.counter.labelSize, color: C.mist, letterSpacing: K["tracking-eyebrow"],
            textTransform: "uppercase", marginTop: 14, lineHeight: 1.45 }}>
            {(portrait ? ["short payouts found", "synthetic data"] : ["short payouts found · synthetic data"]).map((ln, i) => <div key={i}>{ln}</div>)}
          </div>
        </div>
      )}

      {taglineO > 0.002 && (
        <div style={{ position: "absolute", left: 0, width: L.w, top: L.tagline.y, transform: `translateY(${(1 - taglineO) * 14}px)`,
          textAlign: "center", fontFamily: SERIF, fontSize: L.tagline.size, lineHeight: 1.12, color: C.bone,
          letterSpacing: K["tracking-display"], opacity: taglineO }}>
          {(portrait ? [["Your new hire"], ["is a ", "fungus", "."]] : [["Your new hire is a ", "fungus", "."]]).map((segs, i) => (
            <div key={i}>{segs.map((sg, j) => sg === "fungus"
              ? <span key={j} style={{ position: "relative", display: "inline-block", isolation: "isolate", padding: "0 0.08em" }}>
                  <Swipe frame={frame} p={swipeP} color={C.spore} />
                  <span style={{ color: C.bone }}>{sg}</span>
                  {swipeP > 0.002 && (
                    <span aria-hidden style={{ position: "absolute", inset: 0, padding: "0 0.08em", color: C.bg, clipPath: `inset(0 ${(1 - easeGrow(swipeP)) * 100}% 0 0)` }}>
                      {sg}
                    </span>
                  )}
                </span>
              : <span key={j}>{sg}</span>)}</div>
          ))}
        </div>
      )}
      {signO > 0.002 && (
        <div style={{ position: "absolute", left: 0, width: L.w, top: L.signoff.y, textAlign: "center", fontFamily: KALAM,
          fontSize: L.signoff.size, color: C.boneDim, letterSpacing: K["tracking-body"], opacity: signO,
          transform: `translateY(${(1 - signO) * 8}px)` }}>
          It grows on you.
        </div>
      )}
    </AbsoluteFill>
  );
};
