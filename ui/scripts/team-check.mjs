// Automated checks for ?view=team: overlaps, duplicate names, console errors, keyboard, slow-phone timing.
// node scripts/team-check.mjs [baseUrl]   (default: prod preview on 5198)
import { chromium } from "playwright-core";
const BASE = process.argv[2] ?? "http://127.0.0.1:5198";
const sizes = [[360, 740], [390, 844], [768, 1024], [1440, 900]].filter((z) => !process.env.W || process.env.W.split(",").includes(String(z[0])));
const BIZ = process.env.B ?? "biryani"; const Q = `?view=team&b=${BIZ}`;
const NAMES = BIZ === "umrah" ? ["Visas", "Hotels", "Sales"] : ["Payments", "Reviews", "Kitchen", "Buying", "Credit", "Tax", "Prices"];
const fails = []; const log = (...a) => console.log(...a);
const b = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });

const probe = (NAMES) => {
  const vw = innerWidth, vh = innerHeight;
  const vis = (el) => { for (let e = el; e && e !== document.body; e = e.parentElement) { const c = getComputedStyle(e); if (c.display === "none" || c.visibility === "hidden" || +c.opacity < 0.05) return false; } return true; };
  const items = [];
  const w = document.createTreeWalker(document.querySelector(".tm"), NodeFilter.SHOW_TEXT);
  for (let n; (n = w.nextNode()); ) {
    const t = n.textContent.trim(); const el = n.parentElement;
    if (!t || !vis(el) || el.closest("canvas,[aria-hidden=true]")) continue;
    if (el.closest(".tm-strip") && el.closest(".tm-stamp")) continue;
    const r = document.createRange(); r.selectNodeContents(n);
    for (const q of r.getClientRects()) {
      if (q.width < 1 || q.bottom < 0 || q.top > vh) continue;
      const top = document.elementFromPoint(Math.min(vw - 1, Math.max(0, q.x + q.width / 2)), Math.min(vh - 1, Math.max(0, q.y + q.height / 2)));
      if (top && !(el.contains(top) || top.contains(el))) continue;          // covered by something opaque (e.g. the paper)
      items.push({ id: el, t, x: q.x, y: q.y, w: q.width, h: q.height });
    }
  }
  const out = []; const ov = (a, c) => Math.min(a.x + a.w, c.x + c.w) - Math.max(a.x, c.x) > 1.5 && Math.min(a.y + a.h, c.y + c.h) - Math.max(a.y, c.y) > 1.5;
  for (let i = 0; i < items.length; i++) for (let j = i + 1; j < items.length; j++)
    if (items[i].id !== items[j].id && ov(items[i], items[j])) out.push(`text/text: "${items[i].t.slice(0, 24)}" x "${items[j].t.slice(0, 24)}"`);
  // text vs helper (3D) rects and the cell
  const sc = window.__team?.scene; const opened = document.querySelector(".tm-strip");
  const rects = [];
  if (sc) sc.L.slots.forEach((_, i) => { if (!opened || i === sc.focusIdx) { const r = sc.screenRect(i); rects.push({ n: "helper" + i, ...r }); } });
  if (sc && !opened) { const c = sc.L.cell; rects.push({ n: "cell", x: c.x - c.r, y: c.y - c.r - sc.scrollY, w: 2 * c.r, h: 2 * c.r }); }
  for (const it of items) for (const r of rects) {
    if (it.id.closest(".tm-foot-note") && getComputedStyle(it.id.closest(".tm-foot-note")).backgroundColor !== "rgba(0, 0, 0, 0)") continue;   // opaque bar: puppets scroll under it
    const rr = { x: r.x, y: r.y, w: r.w, h: r.h };
    if (r.n.startsWith("helper")) { rr.x += rr.w * 0.1; rr.w *= 0.8; rr.y += rr.h * 0.02; rr.h *= 0.98; }   // the puppet's silhouette, not its box
    if (ov(it, rr)) out.push(`text/${r.n}: "${it.t.slice(0, 24)}"`);
  }
  // each helper's name appears at most once on the screen (case-sensitive whole word)
  const dup = [];
  for (const nm of NAMES) { const re = new RegExp("\\b" + nm + "\\b", "g"); let c = 0; for (const it of items.filter((x) => !x.id.closest(".tm-cta"))) c += (it.t.match(re) ?? []).length; if (c > 1) dup.push(nm + "x" + c); }
  const over = document.documentElement.scrollWidth > vw + 1;
  return { out, dup, over, n: items.length };
};

async function check(p, tag, size, names = NAMES) {
  const r = await p.evaluate(probe, names);
  const bad = [...r.out, ...r.dup.map((d) => "name twice: " + d), ...(r.over ? ["horizontal scroll"] : [])];
  log(`${size.join("x")} ${tag}: ${bad.length ? "FAIL " + bad.slice(0, 4).join(" | ") : "ok"} (${r.n} text boxes)`);
  bad.forEach((x) => fails.push(`${size.join("x")} ${tag}: ${x}`));
}

for (const size of sizes) {
  const ctx = await b.newContext({ viewport: { width: size[0], height: size[1] }, hasTouch: size[0] < 900 });
  const p = await ctx.newPage(); const errs = [];
  p.on("console", (m) => m.type() === "error" && errs.push(m.text())); p.on("pageerror", (e) => errs.push(String(e)));
  await p.goto(`${BASE}/${Q}`); await p.waitForSelector(".tm-lab"); await p.waitForTimeout(4500);
  await check(p, "arrival", size);
  if (size[0] < 900) {
    const H = await p.evaluate(() => document.documentElement.scrollHeight);
    for (let y = 500; y < H - size[1] + 600; y += 500) { await p.evaluate((v) => window.scrollTo(0, v), y); await p.waitForTimeout(500); await check(p, "scroll" + y, size); }
    await p.evaluate(() => window.scrollTo(0, 0)); await p.waitForTimeout(700);
  }
  // keyboard: Tab → CTA, Enter opens, Esc closes and returns focus, Enter on a label opens, Tab reaches Yes, Enter says yes
  await p.keyboard.press("Tab"); const f1 = await p.evaluate(() => document.activeElement?.className);
  await p.keyboard.press("Enter"); await p.waitForSelector(".tm-strip"); await p.waitForTimeout(3000);
  const f2 = await p.evaluate(() => document.activeElement?.className);
  await check(p, "open", size);
  await p.keyboard.press("Escape"); await p.waitForTimeout(600);
  const closed = await p.evaluate(() => !document.querySelector(".tm-strip")); const f3 = await p.evaluate(() => document.activeElement?.className);
  const kbd = f1 === "tm-cta" && f2 === "tm-yes" && closed && f3.includes("tm-lab");
  log(`${size.join("x")} keyboard: ${kbd ? "ok" : "FAIL " + [f1, f2, closed, f3]}`); if (!kbd) fails.push(`${size.join("x")} keyboard ${[f1, f2, closed, f3]}`);
  await p.keyboard.press("Enter"); await p.waitForSelector(".tm-strip"); await p.waitForTimeout(2500);
  await p.keyboard.press("Enter");                                   // focus is on Yes
  await p.waitForTimeout(450); await check(p, "stamp", size);
  await p.waitForTimeout(3900); await check(p, "after yes", size);
  const toast = await p.evaluate(() => document.querySelector(".tm-head p")?.textContent);
  log(`${size.join("x")} toast: ${toast?.slice(0, 60)}`); if (!toast) fails.push(`${size.join("x")} no toast after yes`);
  log(`${size.join("x")} console errors: ${errs.length}`); errs.forEach((e) => fails.push(`${size.join("x")} console: ${e}`));
  await ctx.close();
}

// slow phone: 4x CPU, slow 4g, cold cache; time to readable words
{
  const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true }); const p = await ctx.newPage();
  const cdp = await ctx.newCDPSession(p);
  await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 }); await cdp.send("Network.enable"); await cdp.send("Network.setCacheDisabled", { cacheDisabled: true });
  await cdp.send("Network.emulateNetworkConditions", { offline: false, latency: 150, downloadThroughput: (1.6 * 1024 * 1024) / 8, uploadThroughput: (750 * 1024) / 8 });
  const t0 = Date.now(); await p.goto(`${BASE}/${Q}`, { waitUntil: "commit" });
  await p.waitForSelector("#tm-shell-h, .tm-head h1", { state: "visible" }); const tw0 = Date.now() - t0; log(`  title + button readable at ${tw0} ms`); await p.waitForSelector(".tm-lab", { state: "visible" }); const tw = Date.now() - t0; log(`  words on screen at ${tw} ms`); await p.evaluate(() => document.fonts.ready);
  const t = tw0; log(`slow phone (4x CPU, 1.6 Mbit, 150 ms): first screen readable (title + button) at ${t} ms; first helper label at ${tw} ms`);
  if (t > 1500) fails.push(`slow phone first readable ${t} ms > 1500`);
  await ctx.close();
}
// the choosing screen: the cell alone, two names, nothing cut off, touching one opens that team
for (const size of sizes) {
  const ctx = await b.newContext({ viewport: { width: size[0], height: size[1] }, hasTouch: size[0] < 900 });
  const p = await ctx.newPage(); const errs = [];
  p.on("console", (m) => m.type() === "error" && errs.push(m.text())); p.on("pageerror", (e) => errs.push(String(e)));
  await p.goto(`${BASE}/?view=team`); await p.waitForSelector(".tm-pick"); await p.waitForTimeout(4000);
  const n = (await p.$$(".tm-pick")).length; if (n !== 2) fails.push(`${size.join("x")} choosing: ${n} names`);
  await check(p, "choosing", size, []);   // the two names wrap onto several lines on a phone, so the name-twice check does not apply here
  const cut = await p.evaluate(() => [...document.querySelectorAll(".tm-pick .tm-line")].filter((e) => /…|\.\.\./.test(e.textContent)).length); if (cut) fails.push(`${size.join("x")} choosing: text cut off`);
  await p.click(".tm-pick >> nth=1"); await p.waitForSelector(".tm-lab:not(.tm-pick)", { timeout: 15000 }); await p.waitForTimeout(3500);
  const url = p.url(); if (!/b=umrah/.test(url)) fails.push(`${size.join("x")} choosing: url ${url}`);
  await p.goBack(); await p.waitForSelector(".tm-pick", { timeout: 8000 }).catch(() => fails.push(`${size.join("x")} choosing: browser back did not return`));
  log(`${size.join("x")} choosing screen: ok=${!fails.some((f) => f.includes(size.join("x") + " choosing"))} errors ${errs.length}`); errs.forEach((e) => fails.push(`${size.join("x")} choosing console: ${e}`));
  await ctx.close();
}
await b.close();
log(fails.length ? "FAILS:\n" + fails.join("\n") : "ALL CHECKS PASSED");
process.exit(fails.length ? 1 : 0);
