// Render a local HTML file to PNG (or PDF) with headless Chromium.
//   node tools/shot.mjs <file.html> <out.png|out.pdf> [--w 1440] [--h 900] [--full] [--scale 1] [--wait 300]
// PDF mode prints with CSS page size (use @page { size: 1920px 1080px } in decks).
import { chromium } from "playwright-core";
import { homedir } from "node:os";
import { readdirSync, existsSync, mkdirSync } from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

export function chromiumPath() {
  const root = path.join(homedir(), ".cache/ms-playwright");
  const dirs = readdirSync(root).filter((d) => d.startsWith("chromium-")).sort().reverse();
  for (const d of dirs) {
    for (const sub of ["chrome-linux/chrome", "chrome-linux-arm64/chrome", "chrome-linux/chromium"]) {
      const p = path.join(root, d, sub);
      if (existsSync(p)) return p;
    }
  }
  return undefined; // let playwright find it
}

export async function render(input, out, { w = 1440, h = 900, full = false, scale = 1, wait = 300, query = "" } = {}) {
  const browser = await chromium.launch({ executablePath: chromiumPath() });
  try {
    const page = await browser.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: scale });
    await page.goto(pathToFileURL(path.resolve(input)).href + query, { waitUntil: "load" });
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(wait);
    mkdirSync(path.dirname(path.resolve(out)), { recursive: true });
    if (out.endsWith(".pdf")) {
      await page.emulateMedia({ media: "print" });
      await page.pdf({ path: out, preferCSSPageSize: true, printBackground: true });
    } else {
      await page.screenshot({ path: out, fullPage: full });
    }
  } finally {
    await browser.close();
  }
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [input, out] = process.argv.slice(2);
  const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
  if (!input || !out) { console.error("usage: shot.mjs in.html out.png|pdf [--w --h --full --scale --wait --query]"); process.exit(2); }
  await render(input, out, {
    w: +arg("--w", 1440), h: +arg("--h", 900), full: process.argv.includes("--full"),
    scale: +arg("--scale", 1), wait: +arg("--wait", 300), query: arg("--query", ""),
  });
  console.log(out);
}
