// Shared bits for the edits: camera over a screen recording, caption plate, chips, mark ident.
import React from "react";
import { OffthreadVideo, staticFile } from "remotion";
import { tokens as K } from "../../tokens/tokens";
import { WORDMARK_D, WORDMARK_CELL } from "./generated/wordmark";
import { MARK_SEGS } from "./Sting";
import { LAYOUTS } from "./layouts";
import { clamp, cubicD, easeGrow, easeSplit, lerp, prog, Cubic, P } from "./anim";

export const COL = {
  soil: K["soil-900"], bone: K["bone-900"], bone3: K["bone-300"], spore: K["spore-400"],
  saffron: K["saffron-400"], chili: K["chili-400"], mist: K["mist-400"],
};
export const SERIF = K["font-display"], SANS = K["font-sans"], MONO = K["font-mono"];

export type Cam = { x: number; y: number; scale: number };
export type Camera = { type: "hold" | "push" | "pan"; from: Cam; to: Cam };

/** the recordings are 1440x900 with an old caption burned into y>~800: only the top WORK_H rows are ever shown */
export const SRC_W = 1440, SRC_H = 900, WORK_H = 790;

export function camAt(cam: Camera, k: number): Cam {
  if (cam.type === "hold") return cam.from;
  const e = easeGrow(k);
  return { x: lerp(cam.from.x, cam.to.x, e), y: lerp(cam.from.y, cam.to.y, e), scale: lerp(cam.from.scale, cam.to.scale, e) };
}

/** cover-fit the working area of the recording into w x h, then apply the camera (focus x,y in 0..1 of that area) */
export const Screen: React.FC<{ src: string; startFrom: number; w: number; h: number; cam: Cam; muted?: boolean }> = ({ src, startFrom, w, h, cam, muted = true }) => {
  const bs = Math.max(w / SRC_W, h / WORK_H);
  const W = SRC_W * bs, H = WORK_H * bs;
  const c = Math.max(1, cam.scale);
  const tx = clamp(w / 2 - c * cam.x * W, w - c * W, 0);
  const ty = clamp(h / 2 - c * cam.y * H, h - c * H, 0);
  return (
    <div style={{ position: "absolute", left: 0, top: 0, width: w, height: h, overflow: "hidden", background: COL.soil }}>
      <div style={{ position: "absolute", left: 0, top: 0, width: W, height: SRC_H * bs, transform: `translate(${tx}px, ${ty}px) scale(${c})`, transformOrigin: "0 0" }}>
        <OffthreadVideo src={staticFile(src)} startFrom={startFrom} muted={muted} style={{ width: W, height: SRC_H * bs }} />
      </div>
    </div>
  );
};

export const CaptionPlate: React.FC<{ text: string; opacity: number; bottom: number; w: number; size?: number; maxW?: number }> = ({ text, opacity, bottom, w, size = 34, maxW = 1500 }) => (
  <div style={{ position: "absolute", left: 0, width: w, bottom, display: "flex", justifyContent: "center", opacity, transform: `translateY(${(1 - opacity) * 12}px)` }}>
    <div style={{ maxWidth: maxW, background: "rgba(17,19,16,0.94)", color: COL.bone, fontFamily: SANS, fontSize: size, lineHeight: 1.28, fontWeight: 500, padding: `${size * 0.4}px ${size * 0.75}px`, borderRadius: 14, textAlign: "center", border: "1px solid rgba(236,232,223,0.10)", textWrap: "balance" as any }}>
      {text}
    </div>
  </div>
);

export const SyntheticChip: React.FC<{ top: number; right: number; opacity?: number; size?: number }> = ({ top, right, opacity = 1, size = 15 }) => (
  <div style={{ position: "absolute", top, right, opacity, fontFamily: MONO, fontSize: size, letterSpacing: "0.14em", textTransform: "uppercase", color: COL.mist, background: "rgba(17,19,16,0.88)", border: `1px solid ${COL.mist}55`, borderRadius: 999, padding: `${size * 0.45}px ${size * 0.9}px` }}>
    Synthetic data
  </div>
);

export const ChapterCard: React.FC<{ n: number; title: string; t: number; len: number; left: number; bottom: number; scale?: number }> = ({ n, title, t, len, left, bottom, scale = 1 }) => {
  const inK = easeGrow(prog(t, 0.15, 0.75)), outK = 1 - easeGrow(prog(t, len - 0.5, len));
  const o = inK * outK;
  if (o <= 0.001) return null;
  return (
    <div style={{ position: "absolute", left, bottom, opacity: o, transform: `translateY(${(1 - inK) * 26}px)`, background: "rgba(17,19,16,0.94)", borderRadius: 14, padding: `${20 * scale}px ${30 * scale}px`, border: "1px solid rgba(236,232,223,0.10)", minWidth: 280 * scale }}>
      <div style={{ fontFamily: MONO, fontSize: 15 * scale, letterSpacing: "0.14em", color: COL.spore, textTransform: "uppercase" }}>{String(n).padStart(2, "0")}</div>
      <div style={{ height: 2, width: 64 * scale * inK, background: COL.spore, margin: `${10 * scale}px 0` }} />
      <div style={{ fontFamily: SERIF, fontSize: 52 * scale, lineHeight: 1.05, color: COL.bone }}>{title}</div>
    </div>
  );
};

/** spore -> m mark draws on -> wordmark. len seconds. */
export const Ident: React.FC<{ t: number; len: number }> = ({ t, len }) => {
  const L = LAYOUTS["16x9"], m = L.lockup.mark, wd = L.lockup.word;
  const mp = (p: P): P => [m.ox + m.s * p[0], m.oy + m.s * p[1]];
  const segs = MARK_SEGS.map((c) => c.map(mp) as Cubic);
  const dot = easeGrow(prog(t, 0.1, 0.8)), wordK = easeGrow(prog(t, 1.7, 2.4)), out = 1 - easeSplit(prog(t, len - 0.35, len));
  const feet: P[] = [mp([9, 37]), mp([23, 37]), mp([37, 37])];
  return (
    <svg width={1920} height={1080} style={{ position: "absolute", inset: 0, opacity: out }}>
      <defs>
        <radialGradient id="g2"><stop offset="0" stopColor={COL.spore} stopOpacity="0.34" /><stop offset="1" stopColor={COL.spore} stopOpacity="0" /></radialGradient>
      </defs>
      <rect width={1920} height={1080} fill={COL.soil} />
      {segs.map((c, i) => {
        const a = 0.6 + i * 0.2, k = easeSplit(prog(t, a, a + 0.55));
        return <path key={i} d={cubicD(c)} pathLength={1} strokeDasharray={1} strokeDashoffset={1 - k} fill="none" stroke={COL.bone} strokeWidth={2.6 * m.s} strokeLinecap="round" />;
      })}
      {feet.map((f, i) => i > 0 && <circle key={i} cx={f[0]} cy={f[1]} r={3 * m.s * easeGrow(prog(t, 1.45 + i * 0.2, 1.8 + i * 0.2))} fill={COL.bone} />)}
      <g transform={`translate(${wd.ox} ${wd.oy}) scale(${wd.k})`} opacity={wordK}>
        <path d={WORDMARK_D} fill={COL.bone} />
        <circle cx={WORDMARK_CELL.cx} cy={WORDMARK_CELL.cy} r={WORDMARK_CELL.r} fill={COL.spore} />
      </g>
      <circle cx={feet[0][0]} cy={feet[0][1]} r={m.s * 22} fill="url(#g2)" opacity={dot} />
      <circle cx={feet[0][0]} cy={feet[0][1]} r={4.6 * m.s * dot} fill={COL.spore} />
    </svg>
  );
};
