// Grow screen against the REAL sandbox (backend on 8801 serving ui/dist, MYCELIUM_LLM=stub, MYCELIUM_BUSINESSES=biryani,umrah).
// Walks the core path at 1440 and 390 and saves the moments the PM asked for. Each flow uses its own
// X-Forwarded-For so the 2-places-per-visitor limit doesn't trip, and gives its place back at the end.
// usage: node brand/v3/qa/grow-live.mjs [outdir] [only-moment-substring]
import { createRequire } from "node:module"; import { readdirSync, existsSync, mkdirSync } from "node:fs";
import { homedir } from "node:os"; import path from "node:path";
const require = createRequire(path.resolve("ui/node_modules/x.js"));
const { chromium } = require("playwright-core");
const root = path.join(homedir(), ".cache/ms-playwright"); let exe;
for (const d of readdirSync(root).filter((x) => x.startsWith("chromium-")).sort().reverse())
  for (const c of ["chrome-linux/chrome", "chrome-linux64/chrome"]) if (!exe && existsSync(path.join(root, d, c))) exe = path.join(root, d, c);
const out = process.argv[2] ?? "out/brand/grow-v2"; mkdirSync(out, { recursive: true });
const only = process.argv[3] ?? "";
const URL = "http://127.0.0.1:8801/?view=grow";
const b = await chromium.launch({ executablePath: exe, args: ["--no-sandbox"] });
let fail = 0, ip = 10;
const JARGON = /zomato|swiggy|\bcell\b|partition|token|fission|gain_per_cost|undefined|NaN|\d\d:\d\d/i;

async function flow(w, h, name, steps, { url = URL, reduce = false, ipOverride } = {}) {
  if (only && !name.includes(only)) return;
  const ctx = await b.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: w < 500 ? 2 : 1, reducedMotion: reduce ? "reduce" : "no-preference",
    extraHTTPHeaders: { "x-forwarded-for": ipOverride ?? `10.9.${w}.${ip++}` } });
  const p = await ctx.newPage(); const errs = [];
  p.on("pageerror", (e) => errs.push(String(e))); p.on("console", (m) => m.type() === "error" && errs.push(m.text()));
  const shots = [];
  const snap = async (label) => {
    await p.waitForTimeout(350);
    const r = await p.evaluate(() => ({ sx: document.documentElement.scrollWidth - innerWidth, t: document.body.innerText, h1: document.querySelector("h1")?.textContent }));
    const bad = JARGON.exec(r.t);
    const ok = r.sx <= 1 && !bad && !errs.length; if (!ok) fail++;
    console.log(ok ? "PASS" : "FAIL", w, label, "|", r.h1, r.sx > 1 ? `sideways ${r.sx}` : "", bad?.[0] ?? "", errs.slice(0, 2).join(" ; "));
    await p.screenshot({ path: `${out}/${w}-${label}.png`, fullPage: true });
    await p.screenshot({ path: `${out}/${w}-${label}-fold.png` });
    shots.push(label);
  };
  await p.goto(url, { waitUntil: "load" });
  await p.waitForSelector("text=Would you send this offer to the hotel?", { timeout: 60000 }).catch(() => {});
  try { await steps(p, snap); } catch (e) { fail++; console.log("FAIL", w, name, String(e).slice(0, 300)); await p.screenshot({ path: `${out}/${w}-${name}-error.png`, fullPage: true }); }
  await p.evaluate(() => dispatchEvent(new Event("pagehide"))).catch(() => {});
  await p.waitForTimeout(300); await ctx.close();
}
const click = (p, re) => p.getByRole("button", { name: re }).first().click();
const answer = async (p, d) => { await click(p, d === "r" ? /^Reject it$/ : /^Send this offer$/); await p.waitForFunction(() => !document.querySelector(".gs-act button:disabled"), null, { timeout: 30000 }); await p.waitForTimeout(200); };

for (const [w, h] of [[1440, 900], [390, 844]]) {
  // core path: first offer → reject, send, reject (7 of 7) → end the week → split → after → quiet weeks → Sales asleep → enquiry
  await flow(w, h, "core offer before-split after-split weeks resting awake", async (p, snap) => {
    await snap("1-first-offer");
    await answer(p, "r"); await answer(p, "a"); await answer(p, "r");
    await snap("2-before-split");
    await click(p, /End the week/);
    await p.waitForSelector("text=split the hotel helper", { timeout: 60000 }); await p.waitForTimeout(3600);
    await snap("4-after-split");
    await click(p, /Answer the Madinah helper/); await snap("4b-madinah-offer");
    await answer(p, "a");
    for (let i = 0; i < 9; i++) {
      await click(p, /Move one week forward/);
      await p.waitForFunction(() => !document.querySelector("button:disabled"), null, { timeout: 60000 });
      if (i === 1) await snap("5-sales-busy-week");
      if (await p.getByText("Sales is resting").count()) break;
    }
    await snap("6-sales-resting");
    await click(p, /wake Sales/); await p.waitForSelector("text=Sales woke up", { timeout: 30000 });
    await snap("7-sales-awake");
  });
  await flow(w, h, "split-halfway", async (p, snap) => {
    await answer(p, "r"); await answer(p, "r");
    await click(p, /End the week/); await p.waitForSelector("text=split the hotel helper", { timeout: 60000 });
    await snap("3-split-halfway");
  }, { url: URL + "&freeze=0.5" });
  await flow(w, h, "same", async (p, snap) => {
    await answer(p, "a");
    await click(p, /End the week/); await p.waitForSelector("text=Nothing changed", { timeout: 60000 });
    await snap("8-nothing-changed");
  });
}
await b.close(); console.log(fail, "failed");
