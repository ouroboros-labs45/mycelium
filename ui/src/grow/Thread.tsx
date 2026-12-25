// The team as one living thread (SVG). It grows out of the logo mark; each helper is a round node on it.
// Busy helpers get a thick thread with paper slips travelling along it; resting helpers a thin, still one.
// The split: the thread into Hotel booking swells, slips pile up, then it divides into Madinah and Makkah.
// Two fixed geometries (wide for desktop, tall for phones), both rendered; CSS shows one.

type P = { x: number; y: number };
export type Pace = "busy" | "quiet" | "asleep";
export type ThreadProps = {
  split: number;        // 0 = one hotel helper, 1 = two city helpers fully grown
  swell: number;        // 0..1 extra thickness on the thread into Hotel booking
  pile: number;         // paper slips piled at Hotel booking (rejected offers counted)
  sales: Pace;
  flow: "hotel" | "madinah" | "sales" | "none";
  calm: boolean;
  pre?: boolean;        // before any split: crop away the empty room kept for the city helpers        // no motion (reduced motion, or before the page is live)
  dark?: boolean;
  hotelDesc: string;
  salesDesc: string;
};

const curveH = (a: P, b: P) => `M${a.x} ${a.y}C${(a.x + b.x) / 2} ${a.y} ${(a.x + b.x) / 2} ${b.y} ${b.x} ${b.y}`;
const curveV = (a: P, b: P) => `M${a.x} ${a.y}C${a.x} ${(a.y + b.y) / 2} ${b.x} ${(a.y + b.y) / 2} ${b.x} ${b.y}`;
const cubic = (a: P, c1: P, c2: P, b: P) => `M${a.x} ${a.y}C${c1.x} ${c1.y} ${c2.x} ${c2.y} ${b.x} ${b.y}`;

type Label = { x: number; y: number; anchor: "start" | "middle" | "end" };
type Geo = {
  w: number; h: number; L: P; name: number; desc: number; r: number;
  C: P; V: P; S: P; H: P; M1: P; M2: P;
  spine1: string; spine2: string; shootV: string; shootS: string; branch1: string; branch2: string;
  lab: Record<"C" | "V" | "S" | "H" | "M1" | "M2", Label>;
  pile: { x: number; y: number; dx: number; dy: number };
};

const WIDE: Geo = (() => {
  const L = { x: 70, y: 190 }, C = { x: 270, y: 330 }, V = { x: 500, y: 120 }, S = { x: 520, y: 530 };
  const H = { x: 900, y: 330 }, M1 = { x: 1150, y: 160 }, M2 = { x: 1150, y: 500 };
  return {
    w: 1400, h: 620, L, name: 46, desc: 25, r: 22, C, V, S, H, M1, M2,
    spine1: curveH({ x: L.x + 36, y: L.y + 36 }, C), spine2: `M${C.x} ${C.y}L${H.x} ${H.y}`,
    shootV: curveV({ x: 420, y: 330 }, V), shootS: curveV({ x: 460, y: 330 }, S),
    branch1: curveH(H, M1), branch2: curveH(H, M2),
    lab: {
      C: { x: 270, y: 400, anchor: "middle" }, V: { x: 545, y: 120, anchor: "start" }, S: { x: 565, y: 530, anchor: "start" },
      H: { x: 878, y: 405, anchor: "end" }, M1: { x: 1195, y: 160, anchor: "start" }, M2: { x: 1195, y: 500, anchor: "start" },
    },
    pile: { x: H.x + 14, y: H.y - 58, dx: 4, dy: -15 },
  };
})();

const TALL: Geo = (() => {
  const L = { x: 110, y: 70 }, C = { x: 110, y: 220 }, V = { x: 250, y: 400 }, S = { x: 250, y: 540 };
  const H = { x: 110, y: 700 }, M1 = { x: 300, y: 890 }, M2 = { x: 150, y: 1010 };
  return {
    w: 640, h: 1080, L, name: 44, desc: 26, r: 22, C, V, S, H, M1, M2,
    spine1: curveV({ x: L.x + 36, y: L.y + 36 }, C), spine2: `M${C.x} ${C.y}L${H.x} ${H.y}`,
    shootV: curveH({ x: 110, y: 300 }, V), shootS: curveH({ x: 110, y: 380 }, S),
    branch1: cubic(H, { x: 110, y: 810 }, { x: 300, y: 780 }, M1), branch2: cubic(H, { x: 110, y: 830 }, { x: 150, y: 900 }, M2),
    lab: {
      C: { x: 155, y: 220, anchor: "start" }, V: { x: 295, y: 400, anchor: "start" }, S: { x: 295, y: 540, anchor: "start" },
      H: { x: 155, y: 668, anchor: "start" }, M1: { x: 345, y: 890, anchor: "start" }, M2: { x: 195, y: 1010, anchor: "start" },
    },
    pile: { x: 22, y: H.y - 40, dx: 3, dy: -15 },
  };
})();

const ease = (t: number) => (t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t));

function Node({ p, r, ink, paper, asleep, scale = 1 }: { p: P; r: number; ink: string; paper: string; asleep?: boolean; scale?: number }) {
  if (scale <= 0) return null;
  return (
    <g transform={`translate(${p.x} ${p.y}) scale(${scale})`}>
      {asleep
        ? <circle r={r - 3} fill={paper === "#FBFAF6" ? "none" : "none"} stroke={ink} strokeWidth={5} />
        : <><circle r={r} fill={ink} /><circle r={r * 0.36} fill={paper} /></>}
    </g>
  );
}

function Name({ l, name, desc, g, ink, op = 1 }: { l: Label; name: string; desc: string; g: Geo; ink: string; op?: number }) {
  if (op <= 0) return null;
  return (
    <g opacity={op} fill={ink}>
      <text x={l.x} y={l.y - 4} textAnchor={l.anchor} fontSize={g.name} fontWeight={800} className="tn">{name}</text>
      <text x={l.x} y={l.y + g.desc + 8} textAnchor={l.anchor} fontSize={g.desc} fontWeight={500} opacity={0.8}>{desc}</text>
    </g>
  );
}

function Slips({ id, n, dur, calm }: { id: string; n: number; dur: number; calm: boolean }) {
  if (calm) return null;
  return (
    <>
      {Array.from({ length: n }, (_, i) => (
        <g key={i} className="slip">
          <rect x={-17} y={-12} width={34} height={24} rx={2} fill="#FBFAF6" stroke="#2A0A1F" strokeWidth={2} />
          <path d="M-9 -3H9M-9 4H4" stroke="#2A0A1F" strokeWidth={2} />
          <animateMotion dur={`${dur}s`} begin={`-${(i * dur) / n + 0.01}s`} repeatCount="indefinite" rotate="auto" keyPoints="0;1" keyTimes="0;1" calcMode="linear">
            <mpath href={`#${id}`} />
          </animateMotion>
        </g>
      ))}
    </>
  );
}

function One({ g, k, p }: { g: Geo; k: string; p: ThreadProps }) {
  const ink = p.dark ? "#FBFAF6" : "#2A0A1F", paper = p.dark ? "#2A0A1F" : "#F7B50C", red = "#D9290F";
  const grow = ease((p.split - 0.05) / 0.6);            // branches draw
  const pop = ease((p.split - 0.55) / 0.35);            // new nodes and names arrive
  const pileOp = 1 - ease((p.split - 0.15) / 0.5);
  const spineW = 30, hotW = spineW + 34 * p.swell;
  const salesW = p.sales === "busy" ? 24 : p.sales === "quiet" ? 12 : 5;
  const id = (s: string) => `${k}-${s}`;
  const showPile = Math.min(p.pile, 7);
  const pre = p.pre ?? p.split === 0;
  const vb = k === "t" ? `0 0 ${g.w} ${pre ? 780 : g.h}` : pre ? "40 70 990 560" : `0 0 ${g.w} ${g.h}`;
  return (
    <svg viewBox={vb} className={`th th-${k}`} role="img"
      aria-label={p.split >= 1 ? "Your team: a coordinator, visa checks, package sales, and hotel booking, which now has one helper for Madinah and one for Makkah." : "Your team: a coordinator, visa checks, hotel booking and package sales."}>
      <defs>
        <path id={id("s1")} d={g.spine1} /><path id={id("s2")} d={g.spine2} /><path id={id("b1")} d={g.branch1} />
        <path id={id("sv")} d={g.shootV} /><path id={id("ss")} d={g.shootS} />
        <path id={id("toH")} d={`${g.spine1}${g.spine2.replace("M", "L").replace(/^L[^L]*/, "")}`} />
      </defs>
      {/* the logo mark the thread grows out of */}
      <g transform={`translate(${g.L.x - 48} ${g.L.y - 48}) scale(4)`}>
        <path d="M3 21L6 21A3 3 0 0 0 9 18A3 3 0 0 0 6 15A3 3 0 0 1 3 12L3 6A3 3 0 0 1 6 3A3 3 0 0 1 9 6A3 3 0 0 0 12 9A3 3 0 0 0 15 6A3 3 0 0 1 18 3A3 3 0 0 1 21 6L21 12A3 3 0 0 1 18 15A3 3 0 0 0 15 18A3 3 0 0 0 18 21L21 21" fill="none" stroke={ink} strokeWidth={3.5} strokeLinecap="round" strokeLinejoin="round" />
        <circle cx={3} cy={21} r={3} fill={red} />
      </g>
      <g fill="none" stroke={red} strokeLinecap="round">
        <path d={g.shootV} strokeWidth={20} />
        <path d={g.shootS} strokeWidth={salesW} className="tw" />
        <path d={g.spine1} strokeWidth={spineW} />
        <path d={g.spine2} strokeWidth={hotW} className="tw" />
        {p.split > 0 && <>
          <path d={g.branch1} strokeWidth={26 + 20 * p.swell} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - grow} />
          <path d={g.branch2} strokeWidth={26 + 20 * p.swell} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - grow} />
        </>}
      </g>
      <Slips id={id("sv")} n={1} dur={4.2} calm={p.calm} />
      {p.sales !== "asleep" && <Slips id={id("ss")} n={p.sales === "busy" ? 2 : 1} dur={p.sales === "busy" ? 2.6 : 5} calm={p.calm} />}
      {(p.flow === "hotel" || p.flow === "madinah") && <Slips id={id("s2")} n={2} dur={3.4} calm={p.calm} />}
      {p.flow === "madinah" && p.split >= 1 && <Slips id={id("b1")} n={2} dur={3} calm={p.calm} />}
      {/* rejected offers piling up at Hotel booking */}
      {pileOp > 0 && Array.from({ length: showPile }, (_, i) => (
        <g key={i} opacity={pileOp} transform={`translate(${g.pile.x + i * g.pile.dx + (i % 2) * 6} ${g.pile.y + i * g.pile.dy}) rotate(${((i * 37) % 17) - 8})`}>
          <rect x={-22} y={-14} width={44} height={28} rx={2} fill="#FBFAF6" stroke="#2A0A1F" strokeWidth={2.5} />
          <path d="M-12 -4H12M-12 5H5" stroke={red} strokeWidth={2.5} />
        </g>
      ))}
      <Node p={g.C} r={g.r} ink={ink} paper={paper} />
      <Node p={g.V} r={g.r} ink={ink} paper={paper} />
      <Node p={g.S} r={g.r} ink={ink} paper={paper} asleep={p.sales === "asleep"} />
      <Node p={g.H} r={g.r + 6 * p.swell} ink={ink} paper={paper} />
      <Node p={g.M1} r={g.r} ink={ink} paper={paper} scale={pop} />
      <Node p={g.M2} r={g.r} ink={ink} paper={paper} scale={pop} />
      <Name l={g.lab.C} g={g} ink={ink} name="Coordinator" desc="Shares out the work" />
      <Name l={g.lab.V} g={g} ink={ink} name="Visa checks" desc="Checks visa papers" />
      <Name l={g.lab.S} g={g} ink={ink} name="Package sales" desc={p.salesDesc} />
      <Name l={g.lab.H} g={g} ink={ink} name="Hotel booking" desc={p.hotelDesc} />
      <Name l={g.lab.M1} g={g} ink={ink} name="Madinah" desc="Madinah hotels only" op={pop} />
      <Name l={g.lab.M2} g={g} ink={ink} name="Makkah" desc="Makkah hotels only" op={pop} />
    </svg>
  );
}

export function Thread(p: ThreadProps) {
  return <div className={`thw${p.dark ? " dark" : ""}`}><One g={WIDE} k="w" p={p} /><One g={TALL} k="t" p={p} /></div>;
}
