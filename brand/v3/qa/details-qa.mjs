// Details-view QA: every tab at 1440 and 390, demo menu open, console errors, sideways scroll, jargon.
// usage (from worktree root): node brand/v3/qa/details-qa.mjs http://127.0.0.1:8792 out/brand/details-v1
import { readFileSync } from "node:fs";
import { createRequire } from "node:module"; import { readdirSync, existsSync, mkdirSync, writeFileSync, copyFileSync, rmSync } from "node:fs";
import { homedir } from "node:os"; import path from "node:path"; import { spawn } from "node:child_process";
const require = createRequire(path.resolve("ui/node_modules/x.js"));
const { chromium } = require("playwright-core");
const root = path.join(homedir(), ".cache/ms-playwright"); let exe;
for (const d of readdirSync(root).filter((x) => x.startsWith("chromium-")).sort().reverse())
  for (const s of ["chrome-linux/chrome", "chrome-linux-arm64/chrome"]) if (!exe && existsSync(path.join(root, d, s))) exe = path.join(root, d, s);
const [base, out] = process.argv.slice(2); mkdirSync(out, { recursive: true });
const PY = "/home/herd/work/.wt/mycelium/mycelium-v0-interfaces-sign-off-8/.venv/bin/python", PORT = new URL(base).port;
for (const s of ["", "-wal", "-shm"]) rmSync(`.qa/qa2.db${s}`, { force: true });
// never test against somebody else's backend: refuse to start if the port already answers
if (await fetch(base + "/api/health").then(() => true, () => false)) throw new Error(`port ${PORT} is already in use by another backend; pick a free one`);
copyFileSync(".qa/seed.db", ".qa/qa2.db");
const srv = spawn("nice", [PY, "-m", "mycelium.api.run"], { cwd: "backend", stdio: "ignore",
  env: { ...process.env, MYCELIUM_PORT: PORT, MYCELIUM_DB: path.resolve(".qa/qa2.db"), MYCELIUM_UI_DIST: path.resolve("ui/dist") } });
let up = false;
for (let i = 0; i < 120 && !up; i++) { try { up = (await fetch(base + "/api/health")).ok; } catch {} if (!up) await new Promise((r) => setTimeout(r, 250)); }
if (!up) { srv.kill(); throw new Error("backend did not start"); }
const JARGON = new RegExp([
  "World Engine", "\\bcells?\\b", "\\bshadow\\b", "\\bdial\\b", "ledger", "capabilit", "synthetic", "fission", "council", "two rejections drop",
  "hyd-[a-z]+", "dubai-[a-z]+", "dept:", "branch:", "organism", "enforced in code", "data-residency", "allow-listed",
  "\\b(?:prep|payout|udhaar|procurement|ratings|compliance|price|vat)\\.[a-z_]+\\b",
  "ingest", "AUTHORS", "READERS", "Memory graph", "\\bINR\\b", "sim_", "\\b[0-9a-f]{10,}\\b",
  "p10", "p90", "MAE", "agmarknet", "Router", "baseline", "\\bstub\\b", "net gross", "Owner gated", "Estimated gain", "dissent", "aggregator", "leakage", "distinct item", "\\bedge\\b",
].join("|"), "i");
const b = await chromium.launch({ executablePath: exe, args: ["--no-sandbox"] });
const report = []; let fail = 0;
const check = (n, ok, info = "") => { report.push(`${ok ? "PASS" : "FAIL"} ${n}${info ? " — " + info : ""}`); if (!ok) fail++; };
for (const [w, h] of [[1440, 900], [390, 844]]) {
  const ctx = await b.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: w < 500 ? 2 : 1 });
  for (const tab of ["decisions", "org", "memory", "forecast", "council"]) {
    const p = await ctx.newPage(); const errs = [];
    p.on("console", (m) => m.type() === "error" && errs.push(m.text())); p.on("pageerror", (e) => errs.push(String(e))); p.on("response", (x) => x.status() >= 400 && errs.push(x.status() + " " + x.url()));
    await p.goto(`${base}/?view=details&tab=${tab}`, { waitUntil: "networkidle" }); await p.waitForTimeout(1200);
    const r = await p.evaluate((src) => {
      const re = new RegExp(src, "gi");
      // Technical wording is allowed inside "Show the details" and inside any closed <details>.
      const box = document.createElement("div"); box.style.cssText = "position:fixed;left:-99999px;top:0;width:1200px";
      const clone = document.body.cloneNode(true);
      clone.querySelectorAll("script,style,details.judge-details").forEach((n) => n.remove());
      clone.querySelectorAll("details:not([open])").forEach((n) => n.remove());
      box.appendChild(clone); document.body.appendChild(box);
      const txt = clone.innerText; box.remove();
      const hits = [...txt.matchAll(re)].map((m) => txt.slice(Math.max(0, m.index - 25), m.index + 30).replace(/\s+/g, " "));
      const wide = [...document.querySelectorAll("body *")].filter((e) => e.getBoundingClientRect().right > innerWidth + 1).slice(-3).map((e) => e.tagName + "." + String(e.className).slice(0, 40));
      return { sx: document.documentElement.scrollWidth - innerWidth, jargon: hits.join(" || "), wide: wide.join(", ") };
    }, JARGON.source);
    check(`${w} ${tab} no sideways scroll`, r.sx <= 1, `${r.sx}px ${r.wide}`);
    check(`${w} ${tab} no jargon`, !r.jargon, r.jargon);
    const brand = await p.evaluate(() => { const t = document.body.textContent + " " + [...document.querySelectorAll("[title]")].map((e) => e.getAttribute("title")).join(" "); return (t.match(/.{0,30}(zomato|swiggy).{0,30}/gi) || []).slice(0, 3).join(" || "); });
    check(`${w} ${tab} no delivery-app brand names (incl. details + tooltips)`, !brand, brand);
    const ov = await p.evaluate(() => {
      // rows in lists/tables must never overlap each other, and the front page's CSS must not be on this view
      const bad = [];
      for (const par of document.querySelectorAll("main tbody, main ul, main ol, main .ledger, main .mem-list, main [role=list]")) {
        const kids = [...par.children].filter((k) => k.getBoundingClientRect().height > 0);
        for (let i = 1; i < kids.length; i++) { const a = kids[i - 1].getBoundingClientRect(), c = kids[i].getBoundingClientRect();
          if (c.top < a.bottom - 2 && c.left < a.right - 2 && a.left < c.right - 2) { bad.push(String(kids[i].className || kids[i].tagName).slice(0, 30)); break; } }
      }
      // nothing may stick out past the right edge of the card it sits in
      const cut = [...document.querySelectorAll("main .card *")].filter((e) => { const card = e.closest(".card"); const r = e.getBoundingClientRect(), cr = card.getBoundingClientRect();
        return r.width > 0 && r.right > cr.right + 2 && getComputedStyle(e).position !== "fixed" && !e.closest("[class*=scroll], .table-wrap, svg, [role=tablist]"); }).slice(0, 2).map((e) => e.tagName + "." + String(e.className).slice(0, 30));
      return { front: !!document.querySelector("link[data-front]"), bad: bad.join(", "), cut: cut.join(", ") };
    });
    check(`${w} ${tab} front-page CSS not loaded`, !ov.front);
    check(`${w} ${tab} rows do not overlap`, !ov.bad, ov.bad);
    check(`${w} ${tab} nothing cut off at a card's right edge`, !ov.cut, ov.cut);
    check(`${w} ${tab} console clean`, errs.length === 0, errs.slice(0, 2).join(" | "));
    await p.screenshot({ path: `${out}/${w}-${tab}.png`, fullPage: tab === "decisions" });
    if (tab === "decisions") {
      const s = p.locator("summary", { hasText: /demo controls/i }).first();
      if (await s.count()) { await s.click(); await p.waitForTimeout(300); await p.screenshot({ path: `${out}/${w}-demo-menu-open.png` }); }
      check(`${w} demo controls menu present`, (await s.count()) > 0);
    }
    await p.close();
  }
  // Open one money-back claim per delivery app: panel (all details opened), tooltips and the "Export why" file must not name the apps.
  if (w === 1440) {
    const p = await ctx.newPage();
    await p.goto(`${base}/?view=details&tab=decisions`, { waitUntil: "networkidle" }); await p.waitForTimeout(1000);
    for (const app of ["Delivery app A", "Delivery app B"]) {
      const row = p.locator("tr.row", { hasText: app }).filter({ hasText: /money back/i }).first();
      const found = (await row.count()) > 0; check(`dispute row for ${app} present`, found); if (!found) continue;
      await row.click(); await p.waitForTimeout(1200);
      await p.evaluate(() => document.querySelectorAll("details").forEach((d) => (d.open = true)));
      const panelBrand = await p.evaluate(() => { const t = document.body.textContent + " " + [...document.querySelectorAll("[title]")].map((e) => e.getAttribute("title")).join(" "); return (t.match(/.{0,30}(zomato|swiggy).{0,30}/gi) || []).slice(0, 3).join(" || "); });
      check(`${app} detail panel: no brand names`, !panelBrand, panelBrand);
      const exp = p.locator("a", { hasText: "Export why" }).first();
      if (await exp.count()) {
        const [dl] = await Promise.all([p.waitForEvent("download", { timeout: 15000 }), exp.click()]);
        const txt = readFileSync(await dl.path(), "utf8");
        const hit = (txt.match(/.{0,30}(zomato|swiggy).{0,30}/gi) || []).slice(0, 3).join(" || ");
        check(`${app} Export why file: no brand names (${txt.length} chars)`, txt.length > 200 && !hit, hit);
      } else check(`${app} Export why present`, false);
      await p.screenshot({ path: `${out}/1440-dispute-${app.slice(-1)}.png` });
      await p.keyboard.press("Escape"); await p.waitForTimeout(400);
    }
    await p.close();
  }
  await ctx.close();
}
// after the Dubai shop's own helper is approved, the team picture grows sideways: it must still fit the card
{
  const evo = await (await fetch(base + "/api/evolution")).json();
  const fed = (Array.isArray(evo) ? evo : evo.items ?? []).find((r) => r.kind === "control.federated" && r.status === "proposed");
  check("Dubai change waiting to approve", !!fed);
  if (fed) {
    check("Dubai change approved", (await fetch(`${base}/api/evolution/${fed.id}/approve`, { method: "POST" })).ok);
    const ctx = await b.newContext({ viewport: { width: 1440, height: 900 } }); const p = await ctx.newPage();
    await p.goto(`${base}/?view=details&tab=org&noguide`, { waitUntil: "load" }); await p.waitForSelector(".org-node"); await p.waitForTimeout(1500);
    const r = await p.evaluate((src) => {
      const cut = [...document.querySelectorAll("main .card *")].filter((e) => { const c = e.closest(".card"), q = e.getBoundingClientRect(), cr = c.getBoundingClientRect();
        return q.width > 0 && q.right > cr.right + 2 && !e.closest("[role=tablist]"); }).slice(0, 2).map((e) => e.tagName + "." + String(e.className.baseVal ?? e.className).slice(0, 30));
      const t = [...document.querySelectorAll(".org-node")].map((n) => n.innerText).join(" | ");
      return { cut: cut.join(", "), jar: (t.match(new RegExp(src, "i")) || [""])[0], undo: document.body.innerText.includes("can undo") && !document.querySelector(".evo-revert, [data-undo]") };
    }, JARGON.source);
    check("1440 org after Dubai approval: nothing cut off", !r.cut, r.cut);
    check("1440 org after Dubai approval: helper names are plain", !r.jar, r.jar);
    await p.screenshot({ path: `${out}/1440-org-dubai-approved.png`, fullPage: true }); await ctx.close();
  }
}
await b.close(); srv.kill();
writeFileSync(`${out}/qa.txt`, report.join("\n") + `\n\n${fail} failed\n`);
console.log(report.filter((l) => l.startsWith("FAIL")).join("\n") + `\n${fail} failed`);
