// Front-page QA: 1440 + 390, before/after both buttons, reduced motion, keyboard.
// usage (from worktree root): node brand/v3/qa/front-qa.mjs http://127.0.0.1:8791 out/brand/front-v4
// The target must be an isolated public-mode backend (it is reset between runs).
import { createRequire } from "node:module"; import { readdirSync, existsSync, mkdirSync, writeFileSync } from "node:fs";
import { homedir } from "node:os"; import path from "node:path";
const require = createRequire(path.resolve("ui/node_modules/x.js"));
const { chromium } = require("playwright-core");
const root = path.join(homedir(), ".cache/ms-playwright"); let exe;
for (const d of readdirSync(root).filter((x) => x.startsWith("chromium-")).sort().reverse())
  for (const s of ["chrome-linux/chrome", "chrome-linux-arm64/chrome"]) if (!exe && existsSync(path.join(root, d, s))) exe = path.join(root, d, s);
const [base, out] = process.argv.slice(2); mkdirSync(out, { recursive: true });
import { spawn } from "node:child_process"; import { copyFileSync, rmSync } from "node:fs";
// Each run gets a fresh copy of a seeded db (.qa/seed.db) behind its own backend process.
const PY = "/home/herd/work/.wt/mycelium/mycelium-v0-interfaces-sign-off-8/.venv/bin/python", PORT = new URL(base).port;
let srv = null;
// never test against somebody else's backend: refuse to start if the port already answers
if (await fetch(base + "/api/health").then(() => true, () => false)) throw new Error(`port ${PORT} is already in use by another backend; pick a free one`);
const reset = async () => {
  if (srv) { srv.kill(); await new Promise((r) => srv.once("exit", r)); }
  for (const s of ["-wal", "-shm"]) rmSync(`.qa/qa.db${s}`, { force: true });
  copyFileSync(".qa/seed.db", ".qa/qa.db");
  srv = spawn("nice", [PY, "-m", "mycelium.api.run"], { cwd: "backend", stdio: "ignore",
    env: { ...process.env, MYCELIUM_PORT: PORT, MYCELIUM_DB: path.resolve(".qa/qa.db"), MYCELIUM_UI_DIST: path.resolve("ui/dist") } });
  for (let i = 0; i < 120; i++) { try { if ((await fetch(base + "/api/health")).ok) return; } catch {} await new Promise((r) => setTimeout(r, 250)); }
  throw new Error("backend did not start");
};
const b = await chromium.launch({ executablePath: exe, args: ["--no-sandbox"] });
const report = []; let fail = 0;
const check = (name, ok, info = "") => { report.push(`${ok ? "PASS" : "FAIL"} ${name}${info ? " — " + info : ""}`); if (!ok) fail++; };

async function layout(p, tag) {
  const r = await p.evaluate(() => {
    const sx = document.documentElement.scrollWidth - document.documentElement.clientWidth;
    const box = (e) => e.getBoundingClientRect();
    const li = [...document.querySelectorAll("#jb li")].map(box);
    let ov = 0; for (let i = 0; i < li.length; i++) for (let j = i + 1; j < li.length; j++) {
      const a = li[i], c = li[j]; if (a.left < c.right - 1 && c.left < a.right - 1 && a.top < c.bottom - 1 && c.top < a.bottom - 1) ov++; }
    // text clipping: any element whose content overflows its box horizontally
    const clip = [...document.querySelectorAll("h1,h2,h3,p,li,.ln,.sum,button,.row,nav a")].filter((e) => e.scrollWidth > e.clientWidth + 2 && getComputedStyle(e).overflow !== "visible").length;
    const h1 = document.getElementById("h"), bill = document.getElementById("b");
    const hb = h1 && box(h1), bb = bill && box(bill);
    const heroOv = hb && bb && hb.right > bb.left + 4 && hb.bottom > bb.top && hb.top < bb.bottom && innerWidth > 920;
    return { sx, ov, clip, heroOv, n: li.length };
  });
  check(`${tag}: no sideways scroll`, r.sx <= 0, `overflow ${r.sx}px`);
  check(`${tag}: 8 job cards, none overlap`, r.n === 8 && r.ov === 0, `${r.n} cards, ${r.ov} overlaps`);
  check(`${tag}: no clipped text`, r.clip === 0, `${r.clip}`);
  check(`${tag}: headline clear of bill`, !r.heroOv);
}

for (const [w, h] of [[1440, 900], [390, 844]]) {
  for (const motion of ["no-preference", "reduce"]) {
    const tag = `${w}px${motion === "reduce" ? " reduced-motion" : ""}`;
    for (const action of ["yes", "no"]) {
      if (motion === "reduce" && action === "no") continue;
      await reset();
      const ctx = await b.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 1, reducedMotion: motion });
      const p = await ctx.newPage(); const errs = [];
      p.on("console", (m) => { if (m.type() === "error" || m.type() === "warning") errs.push(m.text()); });
      p.on("pageerror", (e) => errs.push(String(e)));
      p.on("response", (r) => { if (r.status() >= 400 && r.status() !== 409) errs.push(`${r.status()} ${r.url()}`); });
      // Flash watch: sample the stamp/bill state every animation frame from first paint.
      await p.addInitScript(() => { window.__flash = []; const tick = () => { const st = document.getElementById("st");
        if (st && !document.getElementById("b").classList.contains("done") && +getComputedStyle(st).opacity > 0.01) window.__flash.push("stamp visible before click");
        requestAnimationFrame(tick); }; requestAnimationFrame(tick); });
      await p.goto(base + "/", { waitUntil: "networkidle" });
      await p.waitForSelector("#jb li"); await p.evaluate(() => document.fonts.ready); await p.waitForTimeout(400);
      const txt = await p.evaluate(() => document.body.innerText);
      { const diff = await p.waitForFunction(() => document.documentElement.dataset.live === "1" && document.documentElement.dataset.seedDiff !== undefined, null, { timeout: 20000 }).then(() => p.evaluate(() => document.documentElement.dataset.seedDiff)).catch(() => "(live data never arrived)");
        check(`${tag}: first-paint values match the live data`, diff === "", diff); }
      { const want = [/5,528 orders/, /Found 14 mistakes/, /Wrote 10 reminders/, /29 supplier quotes/, /Drafted 24 more/, /₹29\.80/].filter((r) => !r.test(txt));
        check(`${tag} ${action}: live numbers on page`, want.length === 0, want.join(" ")); }
      check(`${tag} ${action}: no app brand names`, !/swiggy|zomato/i.test(txt));
      if (action === "yes") {
        await layout(p, tag);
        await p.screenshot({ path: `${out}/${w}${motion === "reduce" ? "-rm" : ""}-before-full.png`, fullPage: true });
        await p.screenshot({ path: `${out}/${w}${motion === "reduce" ? "-rm" : ""}-before-hero.png` });
      }
      // Keyboard: tab from the top to the action button, press Enter / Space.
      let k = 0; while (k++ < 12) { await p.keyboard.press("Tab"); if (await p.evaluate((id) => document.activeElement?.id === id, action === "yes" ? "y" : "n")) break;
        if (action === "no" && await p.evaluate(() => document.activeElement?.id === "y")) { await p.keyboard.press("Tab"); break; } }
      const focusOk = await p.evaluate((id) => document.activeElement?.id === id, action === "yes" ? "y" : "n");
      check(`${tag} ${action}: reachable by keyboard`, focusOk, `${k} tabs`);
      await p.keyboard.press("Enter");
      await p.waitForSelector("#ag", { timeout: 8000 });
      await p.waitForTimeout(500);
      const st = await p.evaluate(() => ({ h: document.getElementById("h").innerText, t: document.getElementById("s").innerText,
        focus: document.activeElement?.id, done: document.getElementById("b").classList.contains("done") }));
      const api = await (await fetch(base + "/api/decisions")).json();
      const d = api.find((x) => x.decision_type === "payout.dispute" && x.approval_status !== "pending");
      const pend = api.filter((x) => x.decision_type === "payout.dispute" && x.approval_status === "pending").length;
      if (action === "yes") {
        check(`${tag} yes: says done, stamp shown`, st.h === "Done. We asked for it." && st.done);
        check(`${tag} yes: live count "${pend} more"`, st.t.startsWith(`${pend} more to look at.`), st.t.replace(/\n/g, " "));
        check(`${tag} yes: backend approved`, ["approved","executed"].includes(d?.approval_status), d?.approval_status);
      } else {
        check(`${tag} no: says leaving it`, st.h === "Okay. Leaving it." && !st.done);
        check(`${tag} no: backend rejected`, d?.approval_status === "rejected", d?.approval_status);
      }
      check(`${tag} ${action}: focus on Start again`, st.focus === "ag");
      await layout(p, `${tag} after ${action}`);
      await p.evaluate(() => scrollTo(0, 0));
      await p.screenshot({ path: `${out}/${w}${motion === "reduce" ? "-rm" : ""}-after-${action}.png` });
      // Second click on the same claim after "Start again" -> already decided, plain voice, no crash.
      await p.click("#ag"); await p.click(action === "yes" ? "#y" : "#n"); await p.waitForSelector("#ag");
      const again = await p.evaluate(() => document.getElementById("h").innerText);
      check(`${tag} ${action}: repeat click handled`, /Already asked|already|Leaving it/.test(again), again);
      const flash = await p.evaluate(() => window.__flash.length);
      check(`${tag} ${action}: no pre-animation flash`, flash === 0, `${flash} frames`);
      const real = errs.filter((e) => !/409/.test(e));
      check(`${tag} ${action}: zero console errors/warnings`, real.length === 0, real.slice(0, 3).join(" | "));
      await ctx.close();
    }
  }
}
// Details view still loads.
{ const ctx = await b.newContext({ viewport: { width: 1440, height: 900 } }); const p = await ctx.newPage(); const errs = [];
  p.on("pageerror", (e) => errs.push(String(e))); await p.goto(base + "/?view=details", { waitUntil: "networkidle" }); await p.waitForTimeout(800);
  await p.screenshot({ path: `${out}/1440-details.png` });
  check("details view loads", errs.length === 0 && (await p.evaluate(() => document.body.innerText.length)) > 200, errs.join(" | ")); await ctx.close(); }
await b.close(); srv?.kill();
writeFileSync(`${out}/qa.txt`, report.join("\n") + `\n\n${fail} failed\n`); console.log(report.join("\n")); console.log(`\n${fail} failed`);
process.exit(fail ? 1 : 0);
