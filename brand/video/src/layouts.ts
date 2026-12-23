// Per-aspect layouts. Same story and topology; positions, type sizes and
// caption zones are reflowed per format (not cropped).
import type { P } from "./anim";

export type NodeId = "R" | "J1" | "P" | "Pr" | "J3" | "Ra" | "S" | "J2" | "C" | "M" | "T";
export type Lbl = { dx: number; dy: number; anchor?: "start" | "middle" | "end"; lines?: string[] };
export type Align = "left" | "center" | "right";

export interface Layout {
  key: "16x9" | "1x1" | "9x16";
  w: number;
  h: number;
  netScale?: number; // extra network zoom (fraction), eases to 0 at the morph
  u: number; // UI scale for dots, strokes and labels
  nodes: Record<NodeId, P>;
  labels: Partial<Record<NodeId, Lbl>>;
  ringLabel: Lbl; // relative to P
  proc: Lbl; // relative to S
  chiliVec: P; // from Credit cell to end of red line
  chiliLabel: Lbl; // relative to chili line midpoint
  mistBulge: number;
  text: { lines: string[]; size: number; mode: "beside" | "below"; gap: number };
  caption: { x: number; y: number; align: Align; size: number };
  counter: { x: number; y: number; align: Align; numSize: number; labelSize: number; label: string[] };
  lockup: { mark: { s: number; ox: number; oy: number }; word: { k: number; ox: number; oy: number } };
  lift: number;
  tagline: { lines: string[]; size: number; y: number };
  signoff: { y: number; size: number };
}

// ---- lockup geometry (wordmark units: baseline y=0, width 3316; mark art 893 wide at scale 24)
const WORD_W = 3316;
const MARK_W = (41.6 - 4.4) * 24; // 892.8
const GAP = 190;

function hLockup(k: number, cx: number, cy: number) {
  const left = cx - ((MARK_W + GAP + WORD_W) * k) / 2;
  return {
    mark: { s: 24 * k, ox: left - 24 * 4.4 * k, oy: cy - 690 * k },
    word: { k, ox: left + (MARK_W + GAP) * k, oy: cy + 270 * k },
  };
}
function vLockup(ms: number, kw: number, cx: number, cy: number, gap: number) {
  const markH = 26.6 * ms, wordH = 930 * kw;
  const total = markH + gap + wordH;
  const top = cy - total / 2;
  const markCy = top + 13.3 * ms;
  const wordBase = top + markH + gap + 730 * kw;
  return {
    mark: { s: ms, ox: cx - 23 * ms, oy: markCy - 28.3 * ms },
    word: { k: kw, ox: cx - (WORD_W * kw) / 2, oy: wordBase },
  };
}

const L = "Every business starts as one person";
const SYN = "SHORT PAYOUTS FOUND · 139/139 · SYNTHETIC DATA";

// ---------------------------------------------------------------- 16:9
const nodes169: Record<NodeId, P> = {
  R: [330, 480], J1: [610, 400], P: [800, 262], Pr: [860, 530], J3: [1130, 322], Ra: [1450, 440],
  S: [1190, 660], J2: [570, 640], C: [700, 780], M: [1350, 585], T: [1350, 760],
};
export const L169: Layout = {
  key: "16x9", w: 1920, h: 1080, u: 1,
  nodes: nodes169,
  labels: {
    P: { dx: 0, dy: -34 }, Pr: { dx: 0, dy: 44 }, Ra: { dx: 26, dy: 8, anchor: "start" }, C: { dx: -26, dy: 8, anchor: "end" },
    S: { dx: 0, dy: 44 }, M: { dx: 0, dy: -30 }, T: { dx: 0, dy: 44 },
  },
  ringLabel: { dx: 0, dy: -68 },
  proc: { dx: 90, dy: 190, anchor: "middle" },
  chiliVec: [210, 0],
  chiliLabel: { dx: 0, dy: 50 },
  mistBulge: 0.34,
  text: { lines: [L, "doing everything."], size: 84, mode: "beside", gap: 92 },
  caption: { x: 154, y: 912, align: "left", size: 64 },
  counter: { x: 1766, y: 912, align: "right", numSize: 150, labelSize: 21, label: [SYN] },
  lockup: hLockup(0.25, 960, 540),
  lift: 150,
  tagline: { lines: ["The AI team that grows inside your business."], size: 76, y: 700 },
  signoff: { y: 800, size: 32 },
};

// ---------------------------------------------------------------- 1:1
const aff = (p: P): P => [130 + (p[0] - 330) * 0.7, 215 + (p[1] - 262) * 1.0];
const nodes11 = Object.fromEntries(
  (Object.keys(nodes169) as NodeId[]).map((k) => [k, aff(nodes169[k])])
) as Record<NodeId, P>;
export const L11: Layout = {
  key: "1x1", w: 1080, h: 1080, u: 0.8,
  nodes: nodes11,
  labels: {
    P: { dx: 0, dy: -30 }, Pr: { dx: 0, dy: 40 }, Ra: { dx: 0, dy: 40 }, C: { dx: 0, dy: -28 },
    S: { dx: 0, dy: 40 }, M: { dx: 0, dy: -28 }, T: { dx: 0, dy: 40 },
  },
  ringLabel: { dx: 0, dy: -60 },
  proc: { dx: 0, dy: 130, anchor: "middle" },
  chiliVec: [150, 0],
  chiliLabel: { dx: 0, dy: 44 },
  mistBulge: 0.34,
  text: { lines: ["Every business starts", "as one person", "doing everything."], size: 74, mode: "beside", gap: 84 },
  caption: { x: 86, y: 850, align: "left", size: 54 },
  counter: { x: 994, y: 955, align: "right", numSize: 92, labelSize: 17, label: [SYN] },
  lockup: vLockup(9, 0.2, 540, 540, 70),
  lift: 190,
  tagline: { lines: ["The AI team that grows", "inside your business."], size: 66, y: 700 },
  signoff: { y: 850, size: 30 },
};

// ---------------------------------------------------------------- 9:16
const nodes916: Record<NodeId, P> = {
  R: [200, 380], J1: [300, 560], P: [260, 720], Pr: [350, 960], J3: [700, 700], Ra: [840, 900],
  S: [600, 1060], J2: [520, 360], C: [840, 470], M: [400, 1170], T: [800, 1170],
};
export const L916: Layout = {
  netScale: 0.15,
  key: "9x16", w: 1080, h: 1920, u: 1,
  nodes: nodes916,
  labels: {
    P: { dx: 0, dy: -34 }, Pr: { dx: 0, dy: 44 }, Ra: { dx: 0, dy: 44 }, C: { dx: 0, dy: -32 },
    S: { dx: 0, dy: -30 }, M: { dx: 0, dy: 44 }, T: { dx: 0, dy: 44 },
  },
  ringLabel: { dx: 0, dy: -68 },
  proc: { dx: 0, dy: 215, anchor: "middle" },
  chiliVec: [0, 190],
  chiliLabel: { dx: -24, dy: 0, anchor: "end", lines: ["NEVER CHASES", "FAMILY CLIENTS"] },
  mistBulge: 0.3,
  text: { lines: ["Every business", "starts as one person", "doing everything."], size: 88, mode: "below", gap: 120 },
  caption: { x: 540, y: 1335, align: "center", size: 66 },
  counter: { x: 540, y: 1555, align: "center", numSize: 110, labelSize: 21, label: ["SHORT PAYOUTS FOUND", "139/139 · SYNTHETIC DATA"] },
  lockup: vLockup(11, 0.23, 540, 800, 80),
  lift: 260,
  tagline: { lines: ["The AI team that grows", "inside your business."], size: 84, y: 1060 },
  signoff: { y: 1280, size: 36 },
};

export const LAYOUTS = { "16x9": L169, "1x1": L11, "9x16": L916 } as const;
