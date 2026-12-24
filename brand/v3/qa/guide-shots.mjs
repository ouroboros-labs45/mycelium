// Review shots: front page after "Ask for it back" (next step), and the inside view's first-visit guide.
// usage: node brand/v3/qa/guide-shots.mjs http://127.0.0.1:8792 outdir   (backend already running on a copy of .qa/seed.db)
import { createRequire } from "node:module"; import { readdirSync, existsSync, mkdirSync } from "node:fs";
import { homedir } from "node:os"; import path from "node:path";
const require = createRequire(path.resolve("ui/node_modules/x.js")); const { chromium } = require("playwright-core");
const root = path.join(homedir(), ".cache/ms-playwright"); let exe;
for (const d of readdirSync(root).filter((x) => x.startsWith("chromium-")).sort().reverse())
  for (const s of ["chrome-linux/chrome", "chrome-linux-arm64/chrome"]) if (!exe && existsSync(path.join(root, d, s))) exe = path.join(root, d, s);
const [base, out] = process.argv.slice(2); mkdirSync(out, { recursive: true });
const b = await chromium.launch({ executablePath: exe, args: ["--no-sandbox"] }); let fail = 0;
const ok = (c, m) => { console.log(c ? "PASS" : "FAIL", m); if (!c) fail++; };
for (const [w, h] of [[1440, 900], [390, 844]]) {
  const ctx = await b.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: w < 500 ? 2 : 1 });
  const p = await ctx.newPage();
  await p.goto(base + "/", { waitUntil: "load" }); await p.waitForFunction(() => document.documentElement.dataset.live === "1", null, { timeout: 60000 });
  if (w === 1440) {   // only one approve per backend run (the claim is spent after that)
    await p.click("#y"); await p.waitForSelector("#s:not([hidden])"); await p.waitForTimeout(600);
    const href = await p.getAttribute(".said .nx", "href");
    ok(/open=/.test(href ?? ""), `next step links to this claim (${href})`);
    await p.screenshot({ path: `${out}/${w}-front-next-step.png` });
    await p.click(".said .nx"); await p.waitForSelector("aside.panel", { timeout: 30000 }); await p.waitForTimeout(1200);
    await p.screenshot({ path: `${out}/${w}-deep-link.png` });
    ok(await p.locator(".guide").count() === 0, "guide waits while the claim panel is open");
    ok(await p.locator("aside.panel").count() === 1, "deep link opens this claim");
  }
  const g = await ctx.newPage(); await g.goto(base + "/?view=details", { waitUntil: "load" }); await g.waitForSelector(".guide", { timeout: 30000 }); await g.waitForTimeout(1500);
  for (let i = 1; i <= 3; i++) { await g.screenshot({ path: `${out}/${w}-guide-${i}.png` }); await g.click(".guide-next"); await g.waitForTimeout(250); }
  ok(await g.locator(".guide").count() === 0, "guide closes after step 3");
  await g.reload(); await g.waitForTimeout(2500); ok(await g.locator(".guide").count() === 0, "guide does not return");
  const n = await ctx.newPage(); await n.goto(base + "/?view=details", { waitUntil: "load" }); await n.waitForTimeout(2000);
  ok(await n.locator(".guide").count() === 0, "guide stays gone in a new tab");
  await ctx.close();
}
const c2 = await b.newContext(); const s = await c2.newPage(); await s.goto(base + "/?view=details"); await s.waitForSelector(".guide");
await s.click(".guide-skip"); await s.reload(); await s.waitForTimeout(2000); ok(await s.locator(".guide").count() === 0, "skip closes it for good");
await b.close(); console.log(fail, "failed");
