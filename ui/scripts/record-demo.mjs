// Records the backup demo videos of the glass-box UI with headless Chromium.
//   node scripts/record-demo.mjs 3min|5min [--base http://127.0.0.1:8767] [--umrah http://127.0.0.1:8768]
// Output: ../out/demo-<cut>.mp4 (H.264 if an encoder exists, else .webm) + ../out/rec/<cut>-NN-<beat>.png
// Expects a FRESH backend already serving ui/dist (see docs/demo-script.md). Beat timings follow the script.
import { chromium } from "playwright-core";
import { mkdirSync, readdirSync, renameSync, rmSync, existsSync, statSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { homedir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const repo = path.resolve(here, "../..");
const out = path.join(repo, "out");
const shots = path.join(out, "rec");
mkdirSync(shots, { recursive: true });

const cut = process.argv.includes("5min") ? "5min" : "3min";
const NO_CAPTIONS = process.argv.includes("--no-captions"); // clean frames for re-edits: skip the burned-in caption
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const BASE = arg("--base", "http://127.0.0.1:8767");
const UMRAH = arg("--umrah", "http://127.0.0.1:8768");
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// [start second, id, caption]  (the last entry is the end marker)
const PLAN = cut === "3min" ? [
  [0, "intro", "Mycelium: one AI cell that grows into the team a small business needs"],
  [20, "ledger", "Day one: payout reconciliation. Every decision links to the exact rows behind it"],
  [50, "split", "It splits: rule split.v1 checked 8 of 8 conditions, then the reason is logged (revertable)"],
  [85, "forecast", "World Engine forecast + router: runs in shadow until it earns trust"],
  [115, "human", "Some lines stay human: udhaar family clients are never chased by the AI"],
  [145, "federate", "Dubai data stays in the UAE: the organism proposes a local cell, the owner approves"],
  [170, "cost", "Every call is metered. A company that grows its own team"],
  [180, "end", ""],
] : [
  [0, "intro", "Mycelium: one AI cell that grows into the team a small business needs"],
  [20, "ledger", "Day one: payout reconciliation. Every decision links to the exact rows behind it"],
  [50, "council", "Council: finance, kitchen and procurement argue a price change. Dissent is kept"],
  [95, "split", "It splits: rule split.v1 checked 8 of 8 conditions, then the reason is logged (revertable)"],
  [135, "forecast", "World Engine forecast + router: runs in shadow until it earns trust"],
  [155, "whatif", "What-if: simulate a change on the World Engine. Nothing is written"],
  [175, "referee", "Referee scoreboard: independent held-out outcomes, a tie with the naive baseline"],
  [205, "human", "Some lines stay human: udhaar family clients are never chased by the AI"],
  [230, "federate", "Dubai data stays in the UAE: the organism proposes a local cell, the owner approves"],
  [255, "umrah", "Second seed: Noor Umrah Tours. Same engine, new company.json: split, hibernate, wake"],
  [290, "cost", "Every call is metered. A company that grows its own team"],
  [300, "end", ""],
];

const browser = await chromium.launch({ headless: true });
const tmp = path.join(out, "rec", `_${cut}_video`);
rmSync(tmp, { recursive: true, force: true });
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, recordVideo: { dir: tmp, size: { width: 1440, height: 900 } } });
const page = await ctx.newPage();
const t0 = Date.now();
const el = () => (Date.now() - t0) / 1000;
const until = async (s) => { const d = s - el(); if (d > 0) await sleep(d * 1000); };
const log = (m) => console.log(`[${el().toFixed(1)}s] ${m}`);
const skipped = [];
const safe = async (name, fn) => { try { await fn(); } catch (e) { skipped.push(`${name}: ${String(e.message).split("\n")[0]}`); log(`SKIP ${name}: ${String(e.message).split("\n")[0]}`); } };

async function caption(text) {
  if (NO_CAPTIONS) return;
  await page.evaluate((t) => {
    let d = document.getElementById("rec-caption");
    if (!d) {
      d = document.createElement("div"); d.id = "rec-caption";
      d.style.cssText = "position:fixed;left:50%;bottom:18px;transform:translateX(-50%);z-index:99999;max-width:1100px;padding:10px 20px;border-radius:10px;background:rgba(10,14,20,.88);color:#fff;font:600 19px/1.3 system-ui,sans-serif;text-align:center;box-shadow:0 4px 18px rgba(0,0,0,.45);pointer-events:none";
      document.body.appendChild(d);
    }
    d.textContent = t;
  }, text);
}
let shotN = 0;
const shot = async (id) => { shotN++; await page.screenshot({ path: path.join(shots, `${cut}-${String(shotN).padStart(2, "0")}-${id}.png`) }); };
const card = (title) => page.locator("section.card", { has: page.locator("h2", { hasText: title }) }).first();
const reveal = async (title) => { const c = card(title); await c.scrollIntoViewIfNeeded(); await c.evaluate((n) => n.scrollIntoView({ block: "start", behavior: "smooth" })); };
const closePanels = async () => {
  for (let i = 0; i < 3; i++) { const x = page.locator('button[aria-label="Close"]').first(); if (await x.count()) await x.click().catch(() => {}); await sleep(250); }
};
const setSlider = (sel, val) => page.locator(sel).first().evaluate((n, v) => {
  const set = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set;
  set.call(n, String(v)); n.dispatchEvent(new Event("input", { bubbles: true })); n.dispatchEvent(new Event("change", { bubbles: true }));
}, val);
async function live() { const b = page.getByRole("button", { name: "Back to live" }); if (await b.count()) await b.click(); }
async function runStory() {
  await page.getByRole("button", { name: /Run the story/ }).click();
  await page.getByRole("button", { name: /Skip to replay/ }).waitFor({ timeout: 120000 }); // story finished
}

// ---- beats -------------------------------------------------------------
const beats = {
  async intro() {
    await page.goto(BASE, { waitUntil: "networkidle" });
    await page.evaluate(() => { document.body.style.zoom = "1.1"; });
    await caption(PLAN[0][2]); await sleep(4000); await shot("intro");
    await safe("run-story", async () => { await runStory(); await shot("story-done"); });
    await sleep(2500);
    await page.getByRole("button", { name: /Skip to replay/ }).click().catch(() => {});
    await sleep(1500); await live(); // jump out of the auto-replay; every panel is filled
  },
  async ledger() {
    await closePanels(); await reveal("Decision ledger");
    await safe("ledger-row", async () => {
      const row = page.locator("tr.row", { hasText: /payout|dispute|commission/i }).filter({ has: page.getByRole("button", { name: "Approve" }) }).first();
      await row.click({ timeout: 4000 });
      await page.locator(".panel, aside").first().waitFor({ timeout: 4000 }).catch(() => {});
      await sleep(3000); await shot("evidence-trace");
      await page.mouse.move(1100, 500); await page.mouse.wheel(0, 500); await sleep(4000); await shot("evidence-rows");
      await page.getByRole("button", { name: "Approve" }).last().click(); await sleep(2500); await shot("approved");
    });
    await closePanels();
  },
  async council() {
    await closePanels(); await reveal("Council");
    await safe("council", async () => {
      const sel = card("Council").locator("select").first();
      const opts = await sel.locator("option").allTextContents();
      const b = opts.find((o) => /banjara/i.test(o)); if (b) await sel.selectOption({ label: b });
      await sleep(2500);
      await card("Council").getByRole("button", { name: /Convene council/ }).click();
      await sleep(5000); await card("Council").evaluate((n) => n.scrollBy?.(0, 0));
      await page.mouse.wheel(0, 380); await sleep(3500); await shot("council");
    });
  },
  async split() {
    await closePanels(); await page.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" })); await sleep(800);
    await safe("replay-scrub", async () => {
      const evs = await (await fetch(`${BASE}/api/events?since=0&limit=5000`)).json();
      evs.sort((a, b) => a.seq - b.seq);
      const i = evs.findIndex((e) => e.type === "cell.split");
      if (i < 0) throw new Error("no cell.split event");
      await setSlider('input[aria-label="Scrub the event log"]', Math.max(0, i - 1)); await sleep(3500); await shot("before-split");
      await setSlider('input[aria-label="Scrub the event log"]', i); await sleep(3000); await shot("after-split");
    });
    await safe("evolution-panel", async () => {
      await page.locator("button.edge-badge", { hasText: /split/i }).first().click({ timeout: 4000 });
      await sleep(4000); await shot("split-reason");
      await page.mouse.move(1100, 500); await page.mouse.wheel(0, 450); await sleep(4000); await shot("split-checks");
    });
    await closePanels(); await live();
  },
  async forecast() {
    await closePanels(); await page.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" })); await sleep(1500); await shot("forecast-card");
    await safe("router", async () => { await reveal("Router: baseline vs World"); await sleep(4000); await shot("router"); });
  },
  async whatif() {
    await safe("whatif", async () => {
      await reveal("What-if"); await sleep(2000);
      await setSlider('.whatif input[type="range"]', 20).catch(() => {});
      await sleep(3500); await shot("whatif");
    });
  },
  async referee() {
    await safe("referee", async () => {
      await reveal("Referee scoreboard"); await sleep(2000);
      await card("Referee scoreboard").getByRole("button", { name: /backtest|run|replay/i }).first().click({ timeout: 3000 }).catch(() => {});
      await sleep(6000); await shot("referee");
    });
  },
  async human() {
    await closePanels(); await reveal("Decision ledger");
    await safe("denied-rows", async () => {
      const f = page.locator("section.ledger .pill", { hasText: /^rejected/ }); if (await f.count()) await f.first().click();
      await sleep(3500); await shot("denied-rows");
      await page.locator("section.ledger .pill", { hasText: /^all/ }).first().click().catch(() => {});
    });
    await safe("dials", async () => {
      await page.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" })); await sleep(1200);
      await card("Org graph").hover(); await page.locator(".dial-opt").first().hover(); await sleep(3500); await shot("autonomy-dial");
    });
  },
  async federate() {
    await closePanels(); await page.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" })); await sleep(800);
    await safe("federate", async () => {
      await page.locator("button.chip-btn", { hasText: /proposed/i }).first().click({ timeout: 4000 });
      await sleep(4000); await shot("federate-proposal");
      await page.getByRole("button", { name: "Approve" }).last().click(); await sleep(3500); await shot("federate-approved");
    });
    await closePanels(); await sleep(1500); await shot("org-with-dubai");
  },
  async umrah() {
    await safe("umrah", async () => {
      await page.goto(UMRAH, { waitUntil: "networkidle" });
      await page.evaluate(() => { document.body.style.zoom = "1.1"; });
      await caption(PLAN.find((p) => p[1] === "umrah")[2]); await sleep(2500);
      await runStory(); await shot("umrah-story-done");
      await page.getByRole("button", { name: /Skip to replay/ }).click().catch(() => {});
      await sleep(1500); await live(); await sleep(1500);
      await setSlider('input[aria-label="Scrub the event log"]', 0).catch(() => {}); await sleep(1500);
      await page.getByRole("button", { name: /Next key moment/ }).click().catch(() => {}); await sleep(3000); await shot("umrah-key-moment");
      await page.getByRole("button", { name: /Next key moment/ }).click().catch(() => {}); await sleep(3000); await shot("umrah-key-moment2");
      await live();
    });
    // back to the main seed for the closing cost beat
    await page.goto(BASE, { waitUntil: "networkidle" }); await page.evaluate(() => { document.body.style.zoom = "1.1"; });
  },
  async cost() {
    await closePanels(); await page.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" }));
    await page.locator(".meter").hover().catch(() => {}); await sleep(2500); await shot("cost-meter");
  },
};

// ---- run ---------------------------------------------------------------
for (let i = 0; i < PLAN.length - 1; i++) {
  const [start, id, cap] = PLAN[i];
  await until(start);
  log(`beat ${id}`);
  if (id !== "intro") await caption(cap).catch(() => {});
  await beats[id]();
  await caption(cap).catch(() => {}); // re-assert after navigations
}
await until(PLAN.at(-1)[0]);
const total = el();
await page.close(); await ctx.close(); await browser.close();

// ---- encode ------------------------------------------------------------
const webm = readdirSync(tmp).filter((f) => f.endsWith(".webm")).map((f) => path.join(tmp, f))[0];
const pwff = path.join(homedir(), ".cache/ms-playwright/ffmpeg-1013/ffmpeg-linux");
const rem = "/home/herd/work/projects/two-voices/film/remotion/node_modules/@remotion/compositor-linux-arm64-gnu/ffmpeg";
const encoders = [existsSync("/usr/bin/ffmpeg") && "/usr/bin/ffmpeg", existsSync(rem) && rem, pwff].filter(Boolean);
let done = null;
for (const ff of encoders) {
  const probe = spawnSync(ff, ["-hide_banner", "-encoders"], { encoding: "utf8" });
  if (!/libx264/.test(probe.stdout + probe.stderr)) continue;
  const dest = path.join(out, `demo-${cut}.mp4`);
  const r = spawnSync(ff, ["-y", "-i", webm, "-c:v", "libx264", "-preset", "fast", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", dest], { encoding: "utf8" });
  if (r.status === 0) { done = dest; console.log(`encoded with ${ff}`); break; }
}
if (!done) { done = path.join(out, `demo-${cut}.webm`); renameSync(webm, done); console.log("NO H.264 encoder found: kept .webm"); }
rmSync(tmp, { recursive: true, force: true });
console.log(`DONE ${done} (${(statSync(done).size / 1e6).toFixed(1)} MB), wall ${total.toFixed(1)}s`);
if (skipped.length) console.log("SKIPPED BEATS:\n" + skipped.join("\n"));
