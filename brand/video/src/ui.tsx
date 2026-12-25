// Shared bits for the edits: camera over a screen recording, caption plate, chips, mark ident, doodle callouts.
import React from "react";
import { OffthreadVideo, staticFile } from "remotion";
import { tokens as K } from "../../tokens/tokens";
import { WORDMARK_D, WORDMARK_CELL } from "./generated/wordmark";
import { MARK_SEGS } from "./Sting";
import { LAYOUTS } from "./layouts";
import { clamp, cubicD, easeGrow, easeSplit, lerp, prog, Cubic, P } from "./anim";
import { KALAM, Note, RArrow, REllipse, RPath } from "./rough";

export const COL = {
  soil: K["soil-900"], bone: K["bone-900"], bone3: K["bone-300"], spore: K["spore-400"],
  saffron: K["saffron-400"], chili: K["chili-400"], mist: K["mist-400"],
};
export const SERIF = K["font-display"], SANS = K["font-sans"], MONO = K["font-mono"];

export type Cam = { x: number; y: number; scale: number };
export type Camera = { type: "hold" | "push" | "pan"; from: Cam; to: Cam };
export type CalloutColor = "spore" | "saffron" | "chili" | "mist" | "bone";
export type Callout = {
  /** center of target UI element, normalized 0..1 of SRC_W x WORK_H */
  x: number; y: number;
  /** ellipse radii in source pixels (of 1440 x 790) */
  rx: number; ry: number;
  /** Kalam note position, normalized 0..1 of SRC_W x WORK_H */
  nx: number; ny: number;
  /** hand-written note text (\n for line breaks) */
  note: string;
  color?: CalloutColor;
  /** seconds into the beat when the callout enters (default 2.4) */
  at?: number;
};

/** the recordings are 1440x900 with an old caption burned into y>~800: only the top WORK_H rows are ever shown */
export const SRC_W = 1440, SRC_H = 900, WORK_H = 790;

export function camAt(cam: Camera, k: number): Cam {
  if (cam.type === "hold") return cam.from;
  const e = easeGrow(k);
  return { x: lerp(cam.from.x, cam.to.x, e), y: lerp(cam.from.y, cam.to.y, e), scale: lerp(cam.from.scale, cam.to.scale, e) };
}

export function screenTransform(w: number, h: number, cam: Cam) {
  const bs = Math.max(w / SRC_W, h / WORK_H);
  const W = SRC_W * bs, H = WORK_H * bs;
  const c = Math.max(1, cam.scale);
  const tx = clamp(w / 2 - c * cam.x * W, w - c * W, 0);
  const ty = clamp(h / 2 - c * cam.y * H, h - c * H, 0);
  return { bs, W, H, c, tx, ty };
}

/** cover-fit the working area of the recording into w x h, then apply the camera (focus x,y in 0..1 of that area) */
export const Screen: React.FC<{ src: string; startFrom: number; w: number; h: number; cam: Cam; muted?: boolean }> = ({ src, startFrom, w, h, cam, muted = true }) => {
  const { bs, W, c, tx, ty } = screenTransform(w, h, cam);
  return (
    <div style={{ position: "absolute", left: 0, top: 0, width: w, height: h, overflow: "hidden", background: COL.soil }}>
      <div style={{ position: "absolute", left: 0, top: 0, width: W, height: SRC_H * bs, transform: `translate(${tx}px, ${ty}px) scale(${c})`, transformOrigin: "0 0" }}>
        <OffthreadVideo src={staticFile(src)} startFrom={startFrom} muted={muted} style={{ width: W, height: SRC_H * bs }} />
      </div>
    </div>
  );
};

/** Camera-locked Excalidraw doodle callout: boiling rough circle/oval + overshooting arrow + Kalam note. */
export const DoodleCallout: React.FC<{ callout: Callout; cam: Cam; w: number; h: number; frame: number; lt: number; len: number; id: number; noteSize?: number }> = ({
  callout, cam, w, h, frame, lt, len, id, noteSize = 40,
}) => {
  const start = callout.at ?? Math.min(2.4, Math.max(0.8, len * 0.14));
  const out = 1 - easeGrow(prog(lt, len - 0.55, len - 0.05));
  if (lt < start || out <= 0.002) return null;

  const { bs, W, H, c, tx, ty } = screenTransform(w, h, cam);
  const cx = tx + c * callout.x * W;
  const cy = ty + c * callout.y * H;
  const rx = callout.rx * bs * c;
  const ry = callout.ry * bs * c;
  // keep note inside safe screen margins even under camera zoom
  const nx = clamp(tx + c * callout.nx * W, 170, w - 170);
  const ny = clamp(ty + c * callout.ny * H, 100, h - 220);

  // aim the arrow from outside the Kalam soil plate toward the nearest point on the ellipse perimeter
  const lines = callout.note.split("\n");
  const maxChars = Math.max(...lines.map((s) => s.length));
  const padX = 18, padY = 12;
  const halfW = (maxChars * noteSize * 0.50) / 2 + padX;
  const topY = ny - noteSize * 0.92 - padY;
  const botY = ny + (lines.length - 1) * noteSize * 1.18 + noteSize * 0.34 + padY;
  const plateW = halfW * 2;
  const plateH = botY - topY;
  const midY = (topY + botY) / 2;
  const dx = cx - nx, dy = cy - midY;
  const ang = Math.atan2(dy, dx);
  const tBox = Math.min(
    Math.abs(Math.cos(ang)) > 1e-4 ? (halfW + 8) / Math.abs(Math.cos(ang)) : 1e6,
    Math.abs(Math.sin(ang)) > 1e-4 ? (plateH / 2 + 8) / Math.abs(Math.sin(ang)) : 1e6,
  );
  const ax1 = nx + Math.cos(ang) * tBox;
  const ay1 = midY + Math.sin(ang) * tBox;
  const ax2 = cx - Math.cos(ang) * (rx + 14);
  const ay2 = cy - Math.sin(ang) * (ry + 14);

  const color = COL[callout.color ?? "spore"];
  const circP = easeGrow(prog(lt, start, start + 0.55));
  const arrowP = prog(lt, start + 0.25, start + 0.95);
  const noteO = easeGrow(prog(lt, start + 0.35, start + 0.85)) * out;
  const bend = dx >= 0 ? -0.16 : 0.16;
  const rot = dx >= 0 ? -2.0 : 1.8;
  const rise = (1 - noteO) * 10;

  return (
    <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
      <REllipse cx={cx} cy={cy} rx={rx} ry={ry} frame={frame} id={id} color={color} sw={4.2} p={circP} opacity={0.96 * out} roughness={1.8} />
      <RArrow x1={ax1} y1={ay1} x2={ax2} y2={ay2} bend={bend} head={18} frame={frame} id={id + 40} color={color} sw={3.4} p={arrowP} opacity={0.96 * out} roughness={1.5} />
      {noteO > 0.002 && (
        <g opacity={noteO} transform={`translate(0 ${rise}) rotate(${rot} ${nx} ${midY})`}>
          <rect x={nx - halfW} y={topY} width={plateW} height={plateH} rx={12} fill="rgba(10,11,9,0.82)" stroke="rgba(236,232,223,0.12)" strokeWidth={1.2} />
          <text x={nx} y={ny} textAnchor="middle" fill={color} style={{ fontFamily: KALAM, fontSize: noteSize, fontWeight: 700 }}>
            {lines.map((ln, i) => <tspan key={i} x={nx} dy={i === 0 ? 0 : noteSize * 1.18}>{ln}</tspan>)}
          </text>
        </g>
      )}
    </svg>
  );
};

export const CaptionPlate: React.FC<{ text: string; opacity: number; bottom: number; w: number; size?: number; maxW?: number }> = ({ text, opacity, bottom, w, size = 34, maxW = 1500 }) => (
  <div style={{ position: "absolute", left: 0, width: w, bottom, display: "flex", justifyContent: "center", opacity, transform: `translateY(${(1 - opacity) * 12}px)` }}>
    <div style={{ maxWidth: maxW, background: "rgba(17,19,16,0.94)", color: COL.bone, fontFamily: SANS, fontSize: size, lineHeight: 1.28, fontWeight: 500, padding: `${size * 0.4}px ${size * 0.75}px`, borderRadius: 14, textAlign: "center", border: "1px solid rgba(236,232,223,0.10)", textWrap: "balance" as any }}>
      {text}
    </div>
  </div>
);

export const SyntheticChip: React.FC<{ top: number; right: number; opacity?: number; size?: number }> = ({ top, right, opacity = 1, size = 16 }) => (
  <div style={{ position: "absolute", top, right, opacity, fontFamily: MONO, fontSize: size, letterSpacing: "0.14em", textTransform: "uppercase", color: COL.mist, background: "rgba(17,19,16,0.90)", border: `1px solid ${COL.mist}66`, borderRadius: 999, padding: `${size * 0.45}px ${size * 0.95}px` }}>
    Synthetic data
  </div>
);

/** Hand-written Kalam chapter note with a boiling rough.js underline. */
export const ChapterCard: React.FC<{ n: number; title: string; t: number; len: number; left: number; bottom: number; frame: number; scale?: number }> = ({ n, title, t, len, left, bottom, frame, scale = 1 }) => {
  const inK = easeGrow(prog(t, 0.12, 0.65)), outK = 1 - easeGrow(prog(t, len - 0.5, len));
  const o = inK * outK;
  if (o <= 0.001) return null;
  const uW = Math.max(180, Math.min(540, title.length * 24)) * scale;
  const uPath = `M 4 10 Q ${uW * 0.35} 3, ${uW * 0.68} 11 T ${uW - 4} 7`;
  return (
    <div style={{ position: "absolute", left, bottom, opacity: o, transform: `translateY(${(1 - inK) * 22}px) rotate(-1.4deg)`, background: "rgba(17,19,16,0.92)", borderRadius: 14, padding: `${16 * scale}px ${28 * scale}px ${14 * scale}px`, border: "1px solid rgba(236,232,223,0.12)", minWidth: 240 * scale }}>
      <div style={{ fontFamily: MONO, fontSize: 14 * scale, letterSpacing: "0.14em", color: COL.spore, textTransform: "uppercase", marginBottom: 4 * scale }}>{String(n).padStart(2, "0")}</div>
      <div style={{ fontFamily: KALAM, fontSize: 48 * scale, fontWeight: 700, lineHeight: 1.08, color: COL.bone }}>{title}</div>
      <svg width={uW} height={18 * scale} viewBox={`0 0 ${uW} 18`} style={{ display: "block", marginTop: 2 * scale, overflow: "visible" }}>
        <RPath d={uPath} frame={frame} id={700 + n * 19} color={COL.spore} sw={3.2 * scale} p={inK} roughness={1.6} />
      </svg>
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
