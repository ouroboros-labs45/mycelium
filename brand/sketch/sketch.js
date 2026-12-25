// Mycelium sketch layer: turns plain SVG shapes into hand-drawn (rough.js) doodles.
// Mark any <path|circle|ellipse|line|rect|polyline> inside an <svg> with data-rough, e.g.
//   <path d="..." data-rough stroke="var(--my-text)" data-r="1.4" data-bow="1.2"/>
//   <circle cx cy r data-rough data-fill="var(--my-accent)" data-fs="hachure"/>
// Options (data-*): r roughness (1.2), bow bowing (1), sw stroke width (1.6), fill, fs fillStyle
// (hachure | solid | zigzag | cross-hatch | dots), gap hachureGap (5), seed (stable per element).
// Boil: <svg data-boil> redraws with 3 seeds and cycles them every 125 ms (8 fps), unless
// prefers-reduced-motion or html.still. Draw-on: add data-draw="delayMs" to animate strokes in.
// Classic script (works from file:// too). Load rough.js first: <script src="rough.js"></script><script src="sketch.js"></script>
(function () {

const BOIL_FRAMES = 3, BOIL_MS = 125;

function css(el, v) {
  // resolve var(--x) so rough.js gets a real colour
  if (!v || !v.startsWith("var(")) return v;
  const name = v.slice(4, -1).split(",")[0].trim();
  return getComputedStyle(el).getPropertyValue(name).trim() || "currentColor";
}

function hash(s) { let h = 2166136261; for (const c of s) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return (h >>> 0) % 100000 + 1; }

function opts(el, seed) {
  const d = el.dataset, stroke = css(el, el.getAttribute("stroke") || "var(--my-text)");
  const o = {
    seed, roughness: +(d.r ?? 1.2), bowing: +(d.bow ?? 1), stroke,
    strokeWidth: +(d.sw ?? el.getAttribute("stroke-width") ?? 1.6),
    disableMultiStroke: d.single === "", preserveVertices: false,
  };
  if (d.fill) { o.fill = css(el, d.fill); o.fillStyle = d.fs || "hachure"; o.hachureGap = +(d.gap ?? 5); o.fillWeight = +(d.fw ?? 1.2); o.hachureAngle = +(d.angle ?? -41); }
  if (d.dash) o.strokeLineDash = d.dash.split(",").map(Number);
  return o;
}

function draw(rc, el, o) {
  const a = (n) => +el.getAttribute(n);
  switch (el.tagName.toLowerCase()) {
    case "path": return rc.path(el.getAttribute("d"), o);
    case "circle": return rc.circle(a("cx"), a("cy"), a("r") * 2, o);
    case "ellipse": return rc.ellipse(a("cx"), a("cy"), a("rx") * 2, a("ry") * 2, o);
    case "line": return rc.line(a("x1"), a("y1"), a("x2"), a("y2"), o);
    case "rect": return rc.rectangle(a("x"), a("y"), a("width"), a("height"), o);
    case "polyline": return rc.linearPath(el.getAttribute("points").trim().split(/\s+/).map((p) => p.split(",").map(Number)), o);
  }
}

function drawOn(g, delay) {
  for (const p of g.querySelectorAll("path")) {
    if (p.getAttribute("fill") && p.getAttribute("fill") !== "none") { p.style.opacity = 0; p.style.transition = `opacity 400ms ${delay + 500}ms`; requestAnimationFrame(() => requestAnimationFrame(() => (p.style.opacity = 1))); continue; }
    const L = p.getTotalLength(); p.style.strokeDasharray = L; p.style.strokeDashoffset = L;
    p.style.transition = `stroke-dashoffset 900ms cubic-bezier(.22,1,.36,1) ${delay}ms`;
    requestAnimationFrame(() => requestAnimationFrame(() => (p.style.strokeDashoffset = 0)));
  }
}

function sketchify(root = document) {
  const still = document.documentElement.classList.contains("still") || matchMedia("(prefers-reduced-motion: reduce)").matches;
  for (const svg of root.querySelectorAll("svg")) {
    const els = [...svg.querySelectorAll("[data-rough]")];
    if (!els.length) continue;
    const rc = rough.svg(svg), boil = svg.hasAttribute("data-boil") && !still;
    const frames = []; let maxDraw = -1;
    for (const el of els) {
      const base = +(el.dataset.seed || hash(el.outerHTML));
      const group = document.createElementNS("http://www.w3.org/2000/svg", "g");
      for (const c of el.classList) group.classList.add(c);
      for (let f = 0; f < (boil ? BOIL_FRAMES : 1); f++) {
        const g = draw(rc, el, opts(el, base + f * 7919));
        g.dataset.boil = f; if (f) g.style.display = "none";
        group.appendChild(g);
      }
      el.replaceWith(group);
      if (el.dataset.draw !== undefined && !still) { const dl = +el.dataset.draw || 0; drawOn(group.firstChild, dl); maxDraw = Math.max(maxDraw, dl); }
      frames.push(group);
    }
    if (boil) {
      let f = 0;
      setTimeout(() => setInterval(() => { f = (f + 1) % BOIL_FRAMES; for (const g of frames) for (const k of g.children) k.style.display = +k.dataset.boil === f ? "" : "none"; }, BOIL_MS), maxDraw < 0 ? 0 : maxDraw + 1100);
    }
  }
}

window.sketchify = sketchify;
if (!document.currentScript || !document.currentScript.hasAttribute("data-manual")) {
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", () => sketchify());
  else sketchify();
}
})();
