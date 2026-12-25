// Easing and geometry helpers. Ease curves come from tokens (ease-grow, ease-split, ease-exit).
export const clamp = (v: number, a = 0, b = 1) => Math.min(b, Math.max(a, v));
export const prog = (t: number, a: number, b: number) => clamp((t - a) / (b - a));
export const lerp = (a: number, b: number, k: number) => a + (b - a) * k;

export function bezier(x1: number, y1: number, x2: number, y2: number) {
  const cx = 3 * x1, bx = 3 * (x2 - x1) - cx, ax = 1 - cx - bx;
  const cy = 3 * y1, by = 3 * (y2 - y1) - cy, ay = 1 - cy - by;
  const X = (s: number) => ((ax * s + bx) * s + cx) * s;
  const Y = (s: number) => ((ay * s + by) * s + cy) * s;
  const dX = (s: number) => (3 * ax * s + 2 * bx) * s + cx;
  return (x: number) => {
    if (x <= 0) return 0;
    if (x >= 1) return 1;
    let s = x;
    for (let i = 0; i < 8; i++) {
      const e = X(s) - x;
      if (Math.abs(e) < 1e-6) return Y(s);
      const d = dX(s);
      if (Math.abs(d) < 1e-6) break;
      s -= e / d;
    }
    let lo = 0, hi = 1;
    s = x;
    for (let i = 0; i < 24; i++) {
      const e = X(s);
      if (Math.abs(e - x) < 1e-6) break;
      if (e < x) lo = s; else hi = s;
      s = (lo + hi) / 2;
    }
    return Y(s);
  };
}

export const easeGrow = bezier(0.22, 1, 0.36, 1);
export const easeSplit = bezier(0.65, 0, 0.35, 1);
export const easeExit = bezier(0.4, 0, 1, 1);

// ---- geometry
export type P = [number, number];
export type Cubic = [P, P, P, P];

export const addP = (a: P, b: P): P => [a[0] + b[0], a[1] + b[1]];
export const lerpP = (a: P, b: P, k: number): P => [lerp(a[0], b[0], k), lerp(a[1], b[1], k)];
export const lerpCubic = (a: Cubic, b: Cubic, k: number): Cubic =>
  [lerpP(a[0], b[0], k), lerpP(a[1], b[1], k), lerpP(a[2], b[2], k), lerpP(a[3], b[3], k)];

export function cubicAt(c: Cubic, t: number): P {
  const u = 1 - t;
  const w = [u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t];
  return [
    w[0] * c[0][0] + w[1] * c[1][0] + w[2] * c[2][0] + w[3] * c[3][0],
    w[0] * c[0][1] + w[1] * c[1][1] + w[2] * c[2][1] + w[3] * c[3][1],
  ];
}
export function cubicTan(c: Cubic, t: number): P {
  const u = 1 - t;
  const d = (i: number) =>
    3 * u * u * (c[1][i] - c[0][i]) + 6 * u * t * (c[2][i] - c[1][i]) + 3 * t * t * (c[3][i] - c[2][i]);
  const x = d(0), y = d(1), l = Math.hypot(x, y) || 1;
  return [x / l, y / l];
}
export const cubicD = (c: Cubic) =>
  `M${c[0][0].toFixed(2)} ${c[0][1].toFixed(2)}C${c[1][0].toFixed(2)} ${c[1][1].toFixed(2)} ${c[2][0].toFixed(2)} ${c[2][1].toFixed(2)} ${c[3][0].toFixed(2)} ${c[3][1].toFixed(2)}`;

export const straight = (a: P, b: P): Cubic => [a, lerpP(a, b, 1 / 3), lerpP(a, b, 2 / 3), b];

/** Organic hypha between two points: bend is a signed fraction of the length. */
export function hypha(a: P, b: P, bend: number): Cubic {
  const dx = b[0] - a[0], dy = b[1] - a[1];
  const len = Math.hypot(dx, dy) || 1;
  const nx = -dy / len, ny = dx / len;
  const c1: P = [a[0] + dx * 0.32 + nx * bend * len, a[1] + dy * 0.32 + ny * bend * len];
  const c2: P = [a[0] + dx * 0.74 + nx * bend * len * 0.3, a[1] + dy * 0.74 + ny * bend * len * 0.3];
  return [a, c1, c2, b];
}

// tiny deterministic PRNG for decorative bits
export function rng(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
