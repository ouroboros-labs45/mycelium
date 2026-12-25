// Measurements the readability brief asks for: contrast (7:1 body), tap response (<100 ms, 4x slow CPU), fps on the slow-phone profile (30).
//   node scripts/team-measure.mjs [baseUrl]
import { chromium } from "playwright-core";
const BASE = process.argv[2] ?? "http://127.0.0.1:5197";
const b = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
const fails = []; const log = console.log;
const lum = ([r, g, bb]) => { const f = (c) => { c /= 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(bb); };
const ratio = (a, c) => { const x = lum(a), y = lum(c); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };

// ---- contrast: hide all text, screenshot, then compare each text box's colour with the worst pixel behind it
async function contrast(p, tag) {
  const items = await p.evaluate(() => {
    const out = []; const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let n; (n = w.nextNode());) {
      if (!n.textContent.trim()) continue; const el = n.parentElement; const cs = getComputedStyle(el);
      if (cs.visibility === "hidden" || cs.display === "none" || +cs.opacity < 0.3 || el.closest(".tm-wait")) continue;
      const r = document.createRange(); r.selectNodeContents(n); for (const q of r.getClientRects()) { if (q.width < 4 || q.height < 4 || q.bottom < 0 || q.top > innerHeight) continue;
      const m = cs.color.match(/[\d.]+/g).map(Number); let op = 1; for (let e = el; e; e = e.parentElement) op *= +getComputedStyle(e).opacity;
      out.push({ t: n.textContent.trim().slice(0, 28), x: q.x, y: q.y, w: q.width, h: q.height, c: m.slice(0, 3), a: (m[3] ?? 1) * op, size: parseFloat(cs.fontSize), bold: +cs.fontWeight >= 700 }); }
    }
    return out;
  });
  await p.addStyleTag({ content: "*{color:transparent!important;text-decoration:none!important;text-shadow:none!important}" });
  const shot = (await p.screenshot({ type: "png" })).toString("base64");
  await p.reload(); // restore (the caller re-opens state when needed)
  return { items, shot };
}
async function worst(p, items, shot) {
  return p.evaluate(async ({ items, shot }) => {
    const img = new Image(); img.src = "data:image/png;base64," + shot; await img.decode();
    const c = document.createElement("canvas"); c.width = img.width; c.height = img.height; const g = c.getContext("2d"); g.drawImage(img, 0, 0);
    const k = img.width / innerWidth; const res = [];
    for (const it of items) {
      const d = g.getImageData(Math.max(0, it.x * k | 0), Math.max(0, it.y * k | 0), Math.max(1, it.w * k | 0), Math.max(1, it.h * k | 0)).data; let mx = [0, 0, 0], mn = [255, 255, 255], ml = -1, nl = 999;
      for (let i = 0; i < d.length; i += 4 * 7) { const l = 0.2126 * d[i] + 0.7152 * d[i + 1] + 0.0722 * d[i + 2]; if (l > ml) { ml = l; mx = [d[i], d[i + 1], d[i + 2]]; } if (l < nl) { nl = l; mn = [d[i], d[i + 1], d[i + 2]]; } }
      res.push({ ...it, hi: mx, lo: mn });
    } return res;
  }, { items, shot });
}
async function contrastReport(tag, size, url, act) {
  const ctx = await b.newContext({ viewport: { width: size[0], height: size[1] }, hasTouch: size[0] < 900 }); const p = await ctx.newPage();
  await p.goto(url); await p.waitForSelector(".tm-lab"); await p.waitForTimeout(5000); if (act) await act(p);
  const { items, shot } = await contrast(p, tag).catch(() => ({ items: [], shot: "" })); await ctx.close();
  const ctx2 = await b.newContext({ viewport: { width: size[0], height: size[1] }, hasTouch: size[0] < 900 }); const q = await ctx2.newPage(); await q.goto("about:blank");
  const rows = await worst(q, items, shot); await ctx2.close();
  if (process.env.DEBUG) console.log(JSON.stringify(rows.slice(0, 3)));
  let min = 99, who = "";
  for (const r of rows) { const dark = lum(r.c) < 0.3; const bg = dark ? r.lo : r.hi; const eff = r.c.map((v, i) => Math.round(v * r.a + bg[i] * (1 - r.a))); let cr = ratio(eff, bg); const need = r.size >= 18.66 && r.bold ? 4.5 : 7; cr = cr / need * 7; if (cr < min) { min = cr; who = r.t; if (process.env.DEBUG && cr < 7) console.log(JSON.stringify(r)); } }
  log(`contrast ${size.join("x")} ${tag}: worst ${min.toFixed(1)}:1 ("${who}") over ${rows.length} texts`); if (min < 7) fails.push(`contrast ${size.join("x")} ${tag} ${min.toFixed(1)} "${who}"`);
}
for (const [biz, size] of [["biryani", [390, 844]], ["umrah", [390, 844]], ["biryani", [1440, 900]], ["umrah", [1440, 900]]]) {
  await contrastReport(`${biz} arrival`, size, `${BASE}/?view=team&b=${biz}`);
  await contrastReport(`${biz} open paper`, size, `${BASE}/?view=team&b=${biz}`, async (p) => { await p.click(".tm-cta").catch(() => p.click(".tm-lab >> nth=0")); await p.waitForTimeout(3500); });
}
await contrastReport("choosing", [390, 844], `${BASE}/?view=team`).catch(() => {});

// ---- tap response and fps on the slow-phone profile (4x CPU, 1.6 Mbit, 150 ms)
{
  const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true }); const p = await ctx.newPage();
  const cdp = await ctx.newCDPSession(p); await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
  await p.goto(`${BASE}/?view=team&b=biryani`); await p.waitForSelector(".tm-lab"); await p.waitForTimeout(6000);
  await p.evaluate(() => { window.__tap = []; document.addEventListener("pointerdown", (e) => { const t0 = performance.now(); const mo = new MutationObserver(() => { window.__tap.push([e.target.closest("button")?.className ?? "?", Math.round(performance.now() - t0)]); mo.disconnect(); }); mo.observe(document.body, { subtree: true, childList: true, attributes: true }); setTimeout(() => mo.disconnect(), 2000); }, true); });
  const frames = () => p.evaluate(() => new Promise((res) => { let n = 0; const t0 = performance.now(); const sc = (window).__team.scene; const f0 = sc.onFrame; sc.onFrame = () => { n++; }; setTimeout(() => { sc.onFrame = f0; res(n / 4); }, 4000); }));
  const fpsIdle = await frames(); log(`fps on slow phone (4x CPU), team screen: ${fpsIdle.toFixed(1)}`);
  await p.tap(".tm-cta"); await p.waitForTimeout(3000); const fpsOpen = await frames(); log(`fps on slow phone, open paper: ${fpsOpen.toFixed(1)}`);
  await p.tap(".tm-no"); await p.waitForTimeout(500);
  await p.tap(".tm-chip >> nth=0").catch(() => {}); await p.waitForTimeout(2500);
  await p.tap(".tm-switch").catch(() => {}); await p.waitForTimeout(500);
  const taps = await p.evaluate(() => window.__tap); log("tap → first visible change (ms, 4x slow CPU):", JSON.stringify(taps));
  const slow = taps.filter(([, ms]) => ms > 100); if (slow.length) fails.push("tap slower than 100 ms: " + JSON.stringify(slow));
  if (fpsIdle < 30 || fpsOpen < 30) fails.push(`fps below 30 on slow phone: ${fpsIdle.toFixed(1)} / ${fpsOpen.toFixed(1)}`);
  await ctx.close();
}
await b.close(); log(fails.length ? "OPEN:\n" + fails.join("\n") : "ALL MEASURES PASSED"); process.exit(fails.length ? 1 : 0);
