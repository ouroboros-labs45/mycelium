// One deterministic layout, in page pixels (y down). The DOM labels and the 3D scene both read it,
// so a helper, its name and its line can never drift apart or overlap.
export type Pt = { x: number; y: number };
export type Slot = {
  bar: Pt;                 // where the puppet hangs from (centre of its cross-bar)
  join: Pt;                // where its branch leaves the main thread
  side: -1 | 1;            // which side of the thread it sits on (phone)
  label: { x: number; y: number; w: number; align: "left" | "center" };
};
export type Layout = {
  mode: "phone" | "wide"; vw: number; vh: number; pageH: number; S: number;
  cell: Pt & { r: number };
  thread: Pt[];            // main thread, cell outwards
  slots: Slot[];
  head: { x: number; y: number; w: number };
  focus: {                 // where the opened helper sits on screen (viewport px) and its zoom
    bar: Pt; zoom: number;
    name: { x: number; y: number; w: number; align: "left" | "center" };
    strip: { x: number; y: number; w: number; h: number; origin: "top" | "left" };
    hands: Pt;             // screen position of the hands, where the strip starts
  };
};

export const PUPPET_DOWN = 1.63;   // puppet height below its bar, in units of S

export function layout(vw: number, vh: number, n: number): Layout {
  return vw >= 900 ? wide(vw, vh, n) : phone(vw, vh, n);
}

function phone(vw: number, vh: number, n: number): Layout {
  const cx = vw / 2;
  const S = Math.max(172, Math.min(218, vw * 0.505));
  const H = Math.max(S * 3.1, vh * 0.68);                  // one helper per part of the screen
  const first = vh < 700 ? 340 : 396;
  const off = Math.min(vw * 0.27, 150, cx - 0.55 * S - 14);
  const textW = Math.min(250, vw / 2 - 40);
  const cell = { x: cx, y: vh < 700 ? 250 : 272, r: 34 };
  const slots: Slot[] = [];
  for (let i = 0; i < n; i++) {
    const side: -1 | 1 = i % 2 === 0 ? -1 : 1;             // first helper on the left
    const by = first + i * H;
    const bx = cx + side * off;
    slots.push({
      bar: { x: bx, y: by }, join: { x: cx + Math.sin(i * 1.3) * 6, y: by - 74 }, side,
      label: { x: side < 0 ? cx + 24 : cx - 24 - textW, y: by + S * 0.78, w: textW, align: "left" },
    });
  }
  const end = first + (n - 1) * H + S * 2.2;
  const thread: Pt[] = [{ x: cx, y: cell.y }, { x: cx - 4, y: cell.y + 70 }];
  for (let i = 0; i < n; i++) thread.push({ x: cx + Math.sin(i * 1.3) * 6, y: first + i * H - 74 });
  thread.push({ x: cx + 2, y: end });
  const Z = vw < 500 ? (vh < 800 ? 0.68 : 0.8) : 1.0;
  const fb = { x: Math.round(Math.max(vw * 0.25, 0.55 * S * Z + 8)), y: vh < 800 ? 46 : 64 };
  const handsY = fb.y + (PUPPET_DOWN - 0.13) * S * Z;
  const stripTop = Math.round(fb.y + PUPPET_DOWN * S * Z + 8);   // the paper starts just under the hem
  return {
    mode: "phone", vw, vh, pageH: end + 90, S, cell, thread, slots,
    head: { x: 20, y: 28, w: vw - 40 },
    focus: {
      bar: fb, zoom: Z,
      name: { x: fb.x + Math.round(0.4 * S * Z) + 12, y: vh < 800 ? 78 : 96, w: vw - fb.x - Math.round(0.4 * S * Z) - 24, align: "left" },
      strip: { x: 12, y: stripTop, w: vw - 24, h: vh - stripTop - 34, origin: "top" },
      hands: { x: fb.x, y: handsY },
    },
  };
}

function wide(vw: number, vh: number, n: number): Layout {
  const k = Math.max(0.8, Math.min(1.1, vh / 900));
  const S = 168 * k;
  const left = 300;
  const c = (vw - 28 - left) / (Math.max(1, n - 1) + 0.5);   // column width: the last label must fit on screen
  const right = left + Math.max(1, n - 1) * c;
  const cell = { x: 112, y: 372 * k, r: 40 };
  const arc = (t: number) => cell.y - 72 * k * Math.sin(Math.PI * Math.min(1, Math.max(0, t)) * 0.9 + 0.12) * 1; // gentle rise then settle
  const thread: Pt[] = [];
  const steps = 16;
  for (let i = 0; i <= steps; i++) { const t = i / steps; thread.push({ x: cell.x + (right + 40 - cell.x) * t, y: arc(t) }); }
  const slots: Slot[] = [];
  const colW = c;
  for (let i = 0; i < n; i++) {
    const x = left + i * colW;
    const t = (x - cell.x) / (right + 40 - cell.x);
    const ay = arc(t);
    const by = ay + 66 * k;
    slots.push({
      bar: { x, y: by }, join: { x, y: ay }, side: 1,
      label: { x: x - colW / 2 + 8, y: by + PUPPET_DOWN * S + 18 * k, w: colW - 16, align: "center" },
    });
  }
  const Z = 2.1;
  const fb = { x: 300, y: 72 * k };
  const handsY = fb.y + (PUPPET_DOWN - 0.52) * S * Z;
  const stripX = 540;
  return {
    mode: "wide", vw, vh, pageH: vh, S, cell, thread, slots,
    head: { x: 56, y: 40, w: Math.min(vw * 0.62, 900) },
    focus: {
      bar: fb, zoom: Z,
      name: { x: fb.x - 150, y: fb.y + PUPPET_DOWN * S * Z + 26, w: 300, align: "center" },
      strip: { x: stripX, y: 72 * k, w: Math.min(600, vw - stripX - 48), h: vh - 72 * k - 60, origin: "left" },
      hands: { x: stripX - 18, y: handsY },
    },
  };
}

/** The choosing screen: the cell alone, with two thread tips reaching towards two business names. */
export type Choice = { layout: Layout; tips: Pt[][]; labels: { x: number; y: number; w: number; align: "left" | "center" }[] };
export function chooseLayout(vw: number, vh: number): Choice {
  const base = layout(vw, vh, 1);
  const c = base.cell;
  const L: Layout = { ...base, slots: [], thread: [{ x: c.x, y: c.y }, { x: c.x + 24, y: c.y }], pageH: vh };
  if (L.mode === "phone") {
    const half = vw / 2, y = 470;
    const tip = (sd: number): Pt[] => [{ x: c.x, y: c.y }, { x: c.x + sd * 26, y: c.y + 90 }, { x: c.x + sd * 74, y: c.y + 150 }, { x: (sd < 0 ? 12 : vw / 2 + 12) + 22, y: y - 10 }];
    const w = half - 24;
    return { layout: L, tips: [tip(-1), tip(1)], labels: [{ x: 12, y, w, align: "left" }, { x: half + 12, y, w, align: "left" }] };
  }
  const k = Math.max(0.8, Math.min(1.1, vh / 900));
  const tip = (sd: number): Pt[] => [{ x: c.x, y: c.y }, { x: c.x + 170, y: c.y + sd * 14 * k }, { x: c.x + 340, y: c.y + sd * 120 * k }, { x: c.x + 446, y: c.y + sd * 150 * k - 10 }];
  return { layout: L, tips: [tip(-1), tip(1)], labels: [{ x: c.x + 460, y: c.y - 150 * k - 28, w: 420, align: "left" }, { x: c.x + 460, y: c.y + 150 * k - 28, w: 420, align: "left" }] };
}
