// Smoke-check a deployed glass box: every tab, console errors, fonts, horizontal overflow; desktop + phone screenshots.
// Usage: node scripts/live-check.mjs <url> <outdir>
import { chromium } from "playwright-core";
import { mkdirSync } from "node:fs";

const [url, out = "../out/live-check"] = process.argv.slice(2);
mkdirSync(out, { recursive: true });
const TABS = ["decisions", "org", "memory", "forecast", "council"];
const browser = await chromium.launch({ headless: true });
const report = {};
for (const [name, vp] of [["desktop", { width: 1440, height: 900 }], ["phone", { width: 390, height: 844 }]]) {
  const ctx = await browser.newContext({ viewport: vp, deviceScaleFactor: name === "phone" ? 2 : 1, isMobile: name === "phone", hasTouch: name === "phone" });
  const page = await ctx.newPage();
  const errors = [];
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  page.on("pageerror", (e) => errors.push(String(e)));
  // ERR_ABORTED = polling cancelled by our own tab navigation, not a site error
  page.on("requestfailed", (r) => r.failure()?.errorText !== "net::ERR_ABORTED" && errors.push(`failed ${new URL(r.url()).pathname} ${r.failure()?.errorText}`));
  page.on("response", (r) => r.status() >= 400 && errors.push(`${r.status()} ${new URL(r.url()).pathname}`));
  const r = {};
  for (const tab of TABS) {
    await page.goto(`${url}/?tab=${tab}`, { waitUntil: "networkidle", timeout: 60000 });
    await page.waitForTimeout(1500);
    const info = await page.evaluate(() => ({
      overflowX: document.documentElement.scrollWidth - window.innerWidth,
      fonts: [...document.fonts].filter((f) => f.status === "loaded").map((f) => f.family),
      bodyFont: getComputedStyle(document.body).fontFamily.split(",")[0],
      bg: getComputedStyle(document.body).backgroundColor,
      textLen: document.body.innerText.length,
      wide: [...document.querySelectorAll("body *")]
        .filter((el) => el.getBoundingClientRect().right > window.innerWidth + 2 && getComputedStyle(el).position !== "fixed")
        .slice(0, 4).map((el) => `${el.tagName.toLowerCase()}.${String(el.className).split(" ")[0]}`),
    }));
    r[tab] = info;
    await page.screenshot({ path: `${out}/${name}-${tab}.png`, fullPage: false });
  }
  r.errors = [...new Set(errors)];
  report[name] = r;
  await ctx.close();
}
await browser.close();
console.log(JSON.stringify(report, null, 1));
