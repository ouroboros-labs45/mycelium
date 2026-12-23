// Sketch layer for Remotion: rough.js generator -> React <path>s, seeded, "boiling" (seed cycles every 3 frames).
// The same look as brand/sketch/sketch.js, but deterministic per frame so renders are reproducible.
import React from "react";
import rough from "roughjs";
import { easeGrow, lerp, prog } from "./anim";

export const KALAM = '"Kalam", "Comic Sans MS", cursive';
const gen = rough.generator();

/** boil: three variants of every doodle, cycling every 3 frames. */
export const boil = (frame: number, base: number) => base + (Math.floor(frame / 3) % 3);

type Piece = { d: string; stroke: string; fill: string; sw: number };
type Opts = { seed: number; roughness?: number; bowing?: number; fill?: boolean; color: string; sw: number };

const cache = new Map<string, Piece[]>();
function split(d: string, stroke: string, fill: string, sw: number): Piece[] {
  // one piece per sub-path so each gets its own pathLength for draw-on
  return d.split(/(?=M)/).filter(Boolean).map((s) => ({ d: s, stroke, fill, sw }));
}
function pieces(key: string, make: () => any, o: Opts): Piece[] {
  const k = key + "|" + o.seed + "|" + (o.roughness ?? 1.2) + "|" + (o.fill ? 1 : 0) + "|" + o.color + "|" + o.sw;
  let v = cache.get(k);
  if (!v) {
    const dr = make();
    v = gen.toPaths(dr).flatMap((p: any) => split(p.d, p.stroke === "none" ? "none" : o.color, p.fill && p.fill !== "none" ? o.color : "none", p.strokeWidth));
    if (cache.size > 4000) cache.clear();
    cache.set(k, v);
  }
  return v;
}
const base = (o: Opts) => ({ seed: o.seed, roughness: o.roughness ?? 1.2, bowing: o.bowing ?? 1, stroke: o.color, strokeWidth: o.sw, ...(o.fill ? { fill: o.color, fillStyle: "solid" } : {}) });

function Draw({ ps, p = 1, opacity = 1, dash, cap = "round" }: { ps: Piece[]; p?: number; opacity?: number; dash?: string; cap?: "round" | "butt" }) {
  if (p <= 0.002 || opacity <= 0.002) return null;
  return (
    <g opacity={opacity}>
      {ps.map((q, i) => (
        <path key={i} d={q.d} fill={q.fill} stroke={q.stroke} strokeWidth={q.sw} strokeLinecap={cap} strokeLinejoin="round"
          {...(dash ? { strokeDasharray: dash } : p < 0.999 ? { pathLength: 1, strokeDasharray: 1, strokeDashoffset: 1 - p } : {})} />
      ))}
    </g>
  );
}

type Common = { frame: number; id: number; color: string; sw: number; p?: number; opacity?: number; roughness?: number };

export const RPath: React.FC<Common & { d: string; dash?: string; cap?: "round" | "butt" }> = ({ d, frame, id, color, sw, p, opacity, roughness, dash, cap }) => {
  const o = { seed: boil(frame, id), color, sw, roughness };
  return <Draw ps={pieces("p" + d, () => gen.path(d, base(o)), o)} p={p} opacity={opacity} dash={dash} cap={cap} />;
};

export const RLine: React.FC<Common & { x1: number; y1: number; x2: number; y2: number }> = ({ x1, y1, x2, y2, frame, id, color, sw, p, opacity, roughness }) => {
  const o = { seed: boil(frame, id), color, sw, roughness };
  const r = (n: number) => Math.round(n * 2) / 2;
  return <Draw ps={pieces(`l${r(x1)},${r(y1)},${r(x2)},${r(y2)}`, () => gen.line(x1, y1, x2, y2, base(o)), o)} p={p} opacity={opacity} />;
};

export const RCircle: React.FC<Common & { cx: number; cy: number; r: number; solid?: boolean }> = ({ cx, cy, r, solid, frame, id, color, sw, p, opacity, roughness }) => {
  if (r <= 0.05) return null;
  const o = { seed: boil(frame, id), color, sw, roughness, fill: solid };
  const q = (n: number) => Math.round(n * 4) / 4;
  return <Draw ps={pieces(`c${q(cx)},${q(cy)},${q(r)}`, () => gen.circle(cx, cy, r * 2, base(o)), o)} p={p} opacity={opacity} />;
};

export const REllipse: React.FC<Common & { cx: number; cy: number; rx: number; ry: number; solid?: boolean }> = ({ cx, cy, rx, ry, solid, frame, id, color, sw, p, opacity, roughness }) => {
  if (rx <= 0.05 || ry <= 0.05) return null;
  const o = { seed: boil(frame, id), color, sw, roughness, fill: solid };
  const q = (n: number) => Math.round(n * 2) / 2;
  return <Draw ps={pieces(`e${q(cx)},${q(cy)},${q(rx)},${q(ry)}`, () => gen.ellipse(cx, cy, rx * 2, ry * 2, base(o)), o)} p={p} opacity={opacity} />;
};

/** Hand-drawn arrow whose tip overshoots the target and settles back. p: 0..1 time. */
export const RArrow: React.FC<Common & { x1: number; y1: number; x2: number; y2: number; bend?: number; head?: number }> = ({ x1, y1, x2, y2, bend = 0.18, head = 16, frame, id, color, sw, p = 1, opacity, roughness }) => {
  if (p <= 0.002) return null;
  // easeOutBack: overshoots 1 by ~10% then returns
  const c1 = 1.9, k = Math.min(1, p), s = 1 + (c1 + 1) * Math.pow(k - 1, 3) + c1 * Math.pow(k - 1, 2);
  const tx = x1 + (x2 - x1) * s, ty = y1 + (y2 - y1) * s;
  const dx = x2 - x1, dy = y2 - y1, len = Math.hypot(dx, dy) || 1;
  const cx = (x1 + tx) / 2 - (dy / len) * len * bend * s, cy = (y1 + ty) / 2 + (dx / len) * len * bend * s;
  const d = `M ${x1} ${y1} Q ${cx} ${cy} ${tx} ${ty}`;
  const ang = Math.atan2(ty - cy, tx - cx);
  const hx = (a: number) => tx - Math.cos(ang + a) * head, hy = (a: number) => ty - Math.sin(ang + a) * head;
  const showHead = easeGrow(prog(p, 0.45, 0.75));
  return (
    <g>
      <RPath d={d} frame={frame} id={id} color={color} sw={sw} opacity={opacity} roughness={roughness} />
      {showHead > 0.01 && (
        <>
          <RLine x1={tx} y1={ty} x2={hx(0.5)} y2={hy(0.5)} frame={frame} id={id + 11} color={color} sw={sw} opacity={(opacity ?? 1) * showHead} roughness={roughness} />
          <RLine x1={tx} y1={ty} x2={hx(-0.5)} y2={hy(-0.5)} frame={frame} id={id + 23} color={color} sw={sw} opacity={(opacity ?? 1) * showHead} roughness={roughness} />
        </>
      )}
    </g>
  );
};

/** Kalam margin note with a tiny rise and tilt. Optional dark halo keeps it legible over UI screenshots. */
export const Note: React.FC<{ x: number; y: number; lines: string[]; color: string; size: number; opacity: number; anchor?: "start" | "middle" | "end"; rot?: number; weight?: number; halo?: string }> = ({ x, y, lines, color, size, opacity, anchor = "middle", rot = -2.5, weight = 400, halo }) => {
  if (opacity <= 0.002) return null;
  const rise = (1 - opacity) * 10;
  return (
    <text x={x} y={y + rise} textAnchor={anchor} fill={color} opacity={opacity} transform={`rotate(${rot} ${x} ${y})`}
      stroke={halo ?? "none"} strokeWidth={halo ? Math.max(8, size * 0.28) : 0} strokeLinejoin="round" paintOrder="stroke"
      style={{ fontFamily: KALAM, fontSize: size, fontWeight: weight }}>
      {lines.map((ln, i) => <tspan key={i} x={x} dy={i === 0 ? 0 : size * 1.18}>{ln}</tspan>)}
    </text>
  );
};

/** Lime highlighter swipe, sized to its parent inline-block (sits low & strictly behind the word).
 *  Draws a rough, slightly crooked chisel-tipped marker swipe (~55% cap height) that wipes left->right. */
export const Swipe: React.FC<{ frame: number; p: number; color: string; id?: number }> = ({ frame, p, color, id = 901 }) => {
  if (p <= 0.002) return null;
  const k = easeGrow(p);
  const seed = boil(frame, id);
  const o = { seed, color, sw: 2.2, roughness: 1.8, fill: true };
  // slightly tilted, chisel-ended highlighter bar sitting low behind the word
  const pts: [number, number][] = [[8, 14], [196, 6], [192, 50], [3, 56]];
  const ps = pieces("swipeLow", () => gen.polygon(pts, { ...base(o), fillStyle: "solid", bowing: 1.3 }), o);
  const clipId = `swipe-clip-${id}`;
  return (
    <svg viewBox="0 0 200 60" preserveAspectRatio="none"
      style={{ position: "absolute", left: "-0.08em", top: "0.48em", width: "calc(100% + 0.16em)", height: "0.42em", zIndex: 0, overflow: "visible", pointerEvents: "none" }}>
      <defs>
        <clipPath id={clipId}>
          <rect x={-20} y={-20} width={240 * k} height={100} />
        </clipPath>
      </defs>
      <g clipPath={`url(#${clipId})`} opacity={0.62}>
        {ps.map((q, i) => (
          <path key={i} d={q.d} fill={q.fill} stroke={q.stroke} strokeWidth={q.sw} strokeLinecap="round" strokeLinejoin="round" />
        ))}
      </g>
    </svg>
  );
};

export { lerp };
