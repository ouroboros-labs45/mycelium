// Screenshots + quick checks for the redesign's first three screens, against a LOCAL dev server.
// Usage: node scripts/redesign-shots.mjs [base=http://127.0.0.1:5199] [outDir=../out/redesign/shots]
import { chromium } from "playwright-core";
import { mkdirSync } from "node:fs";
import { homedir } from "node:os";
import { existsSync, readdirSync } from "node:fs";

const base = process.argv[2] ?? "http://127.0.0.1:5199";
const out = process.argv[3] ?? new URL("../../out/redesign/shots/", import.meta.url).pathname;
mkdirSync(out, { recursive: true });

function chromePath() {
  if (process.env.CHROME_PATH) return process.env.CHROME_PATH;
  const root = `${homedir()}/.cache/ms-playwright`;
  const dir = readdirSync(root).filter((d) => d.startsWith("chromium-")).sort().pop();
  for (const p of [`${root}/${dir}/chrome-linux/chrome`, `${root}/${dir}/chrome-linux-arm64/chrome`]) if (existsSync(p)) return p;
  throw new Error("No chromium found; set CHROME_PATH");
}

const shots = [
  { name: "past", path: "/next/past", seen: true },
  { name: "past-rewind", path: "/next/past?replay&at=0.6", seen: false, wait: 900 },
  { name: "today", path: "/next/today/d-paid-late-marina-gate-estates", seen: true },
  { name: "team", path: "/next/team/h-money-reminders", seen: true },
];
const widths = [{ w: 1440, h: 900 }, { w: 390, h: 844 }];

const browser = await chromium.launch({ executablePath: chromePath() });
const report = [];
try {
  for (const s of shots) for (const v of widths) {
    const page = await browser.newPage({ viewport: { width: v.w, height: v.h } });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
    if (s.seen) await page.addInitScript(() => sessionStorage.setItem("mycelium.rewind.seen.v2", "1"));
    await page.goto(base + s.path, { waitUntil: "domcontentloaded", timeout: 90000 });
    await page.waitForSelector("#main > *", { timeout: 90000, state: "attached" });
    await page.waitForTimeout(s.wait ?? 700);
    const file = `${out}/${s.name}-${v.w}.png`;
    await page.screenshot({ path: file, fullPage: !s.wait && v.w > 800 });
    const facts = await page.evaluate(() => {
      const vis = (el) => { const r = el.getBoundingClientRect(); const cs = getComputedStyle(el); return r.width > 0 && r.height > 0 && cs.visibility !== "hidden" && cs.display !== "none"; };
      const pills = [...document.querySelectorAll("*")].filter((el) => {
        const r = el.getBoundingClientRect(); const br = parseFloat(getComputedStyle(el).borderTopLeftRadius);
        return vis(el) && r.height > 0 && br >= Math.min(r.height, r.width) / 2 - 0.5 && br > 4;
      }).length;
      return {
        overflowX: document.documentElement.scrollWidth > innerWidth,
        primaries: [...document.querySelectorAll(".btn-primary")].filter(vis).map((b) => b.textContent.trim()),
        headline: document.body.innerText.includes("Mycelium fits into a business and grows with it. Street vendor to big company."),
        badges: [...new Set([...document.querySelectorAll(".badge")].filter(vis).map((b) => b.textContent.trim()))],
        pills,
      };
    });
    report.push({ shot: `${s.name}-${v.w}`, ...facts, errors });
    await page.close();
  }
} finally {
  await browser.close();
}
console.log(JSON.stringify(report, null, 1));
