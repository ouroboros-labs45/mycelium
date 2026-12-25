// The shots: pre-rendered by the film's own engine (wide 1280x720, tall 720x1280, 30 fps).
// A shot is a clip name + format. Pictures (first and last frame) and anchors (where each helper's
// head and feet are, 0..1) sit next to the videos in ./clips; a video that is not there yet is simply
// not used, the picture stands in for it.
export type Fmt = "wide" | "tall";
export type Pt = [number, number];
export type Shot = { clip: string; fmt: Fmt; fx?: number };

const vids = import.meta.glob("./clips/*.mp4", { eager: true, query: "?url", import: "default" }) as Record<string, string>;
const imgs = import.meta.glob("./clips/*.jpg", { eager: true, query: "?url", import: "default" }) as Record<string, string>;
const jsons = import.meta.glob("./clips/*.json", { eager: true, import: "default" }) as Record<string, { helpers: Record<string, { head: Pt; feet: Pt }> }>;

export const SIZE: Record<Fmt, Pt> = { wide: [1280, 720], tall: [720, 1280] };
/** the clips that loop (L); every other clip plays once (T) and hands over to a loop */
const LOOPS = new Set(["cell", "team", "payments", "complaints", "kitchen", "buying", "credit", "tax", "prices"]);
export const isLoop = (clip: string) => LOOPS.has(clip);
export const videoUrl = (s: Shot) => vids[`./clips/${s.clip}_${s.fmt}.mp4`];
export const posterUrl = (s: Shot, last = false) => imgs[`./clips/${s.clip}_${s.fmt}_${last ? 1 : 0}.jpg`];
export const anchors = (clip: string, fmt: Fmt) => jsons[`./clips/${clip}_${fmt}.json`]?.helpers ?? {};

/** helper kind (from the API) → the name the film gives that helper */
export const FILM_KEY: Record<string, string> = {
  ratings_sleuth: "complaints", payout_reconciler: "payments", prep_forecaster: "kitchen",
  procurement_haggler: "buying", udhaar: "credit", dubai_compliance: "tax", council: "prices",
};
/** the helper shots rendered so far (checkpoint 1: Payments) */
export const HAS_SHOT = (key: string) => !!(imgs[`./clips/${key}_wide_0.jpg`] && imgs[`./clips/${key}_tall_0.jpg`]);

/** how a video fills the window: cover, with fx/fy saying which part to keep when something is cropped */
export function fit(fmt: Fmt, W: number, H: number, fx = 0.5, fy = 0.5) {
  const [vw, vh] = SIZE[fmt]; const s = Math.max(W / vw, H / vh); const w = vw * s, h = vh * s;
  return { w, h, l: (W - w) * fx, t: (H - h) * fy };
}
export type Fit = ReturnType<typeof fit>;
export const at = (f: Fit, p: Pt): Pt => [f.l + p[0] * f.w, f.t + p[1] * f.h];
