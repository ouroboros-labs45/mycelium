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
const LOOPS = new Set(["cell", "team", "payments", "complaints", "kitchen", "buying", "credit", "tax", "prices", "uteam", "uteam2", "visas", "hotels", "sales"]);
export const isLoop = (clip: string) => LOOPS.has(clip);
export const videoUrl = (s: Shot) => vids[`./clips/${s.clip}_${s.fmt}.mp4`];
export const posterUrl = (s: Shot, last = false) => imgs[`./clips/${s.clip}_${s.fmt}_${last ? 1 : 0}.jpg`];
export const anchors = (clip: string, fmt: Fmt) => jsons[`./clips/${clip}_${fmt}.json`]?.helpers ?? {};

/** helper kind (from the API) → the name the film gives that helper */
export const FILM_KEY: Record<string, string> = {
  ratings_sleuth: "complaints", payout_reconciler: "payments", prep_forecaster: "kitchen",
  procurement_haggler: "buying", udhaar: "credit", dubai_compliance: "tax", council: "prices",
  visa_desk: "visas", hotels_desk: "hotels", seasonal_sales: "sales", hotels_makkah: "makkah", hotels_madinah: "madinah",
};
/** a helper has a shot of its own when its two pictures are there (the two halves of Hotels share the team shot) */
export const HAS_SHOT = (key: string) => !!(imgs[`./clips/${key}_wide_0.jpg`] && imgs[`./clips/${key}_tall_0.jpg`]);

/** how a video fills the window: cover, with fx/fy saying which part to keep when something is cropped */
export function fit(fmt: Fmt, W: number, H: number, fx = 0.5, fy = 0.5): { w: number; h: number; l: number; t: number; gap?: "y" | "x" } {
  const [vw, vh] = SIZE[fmt];
  // a phone taller than the tall picture would cut helpers off at the sides: show the whole width, pinned to the top, and let the player fill the gap
  if (fmt === "tall" && W / H < vw / vh) { const s = W / vw; return { w: W, h: vh * s, l: 0, t: 0, gap: "y" }; }
  // a portrait tablet wider than the tall picture: whole picture by height (nothing cut top or bottom, every name stays on screen), sides filled from its own edge columns
  if (fmt === "tall" && W / H >= vw / vh && W <= H * 1.0) { const s = H / vh; return { w: vw * s, h: H, l: (W - vw * s) / 2, t: 0, gap: "x" }; }
  const s = Math.max(W / vw, H / vh); const w = vw * s, h = vh * s;
  return { w, h, l: (W - w) * fx, t: (H - h) * fy };
}
export type Fit = ReturnType<typeof fit>;
export const at = (f: Fit, p: Pt): Pt => [f.l + p[0] * f.w, f.t + p[1] * f.h];

/** colour of the bottom edge of a tall picture, used to fill the strip under it on very tall phones */
export const bgOf = (clip: string, last = false): string => { const j = jsons[`./clips/${clip}_tall.json`] as any; return (last ? j?.bg1 : j?.bg) ?? "#E58A14"; };
