// node deck/render.mjs  (run from brand/) → out/brand/deck/mycelium-<deck>.pdf + PNG per slide
import { chromium } from "playwright-core";
import path from "node:path"; import fs from "node:fs"; import { pathToFileURL } from "node:url";
const DECKS = { d: "dubai", b: "buildwithbold", c: "contextcon" };
const only = process.argv[2];
const outDir = path.resolve("../out/brand/deck"); fs.mkdirSync(outDir, { recursive: true });
const b = await chromium.launch();
for (const [k, name] of Object.entries(DECKS)) {
  if (only && only !== k) continue;
  const p = await b.newPage({ viewport: { width: 1920, height: 1080 } });
  await p.goto(pathToFileURL(path.resolve("deck/slides.html")).href + "?still&deck=" + k, { waitUntil: "load" });
  await p.evaluate(() => document.fonts.ready); await p.waitForSelector("html.ready"); await p.waitForTimeout(400);
  await p.pdf({ path: `${outDir}/mycelium-${name}.pdf`, width: "1920px", height: "1080px", printBackground: true, preferCSSPageSize: true });
  const slides = await p.$$(".slide:not([hidden])");
  fs.mkdirSync(`${outDir}/${name}`, { recursive: true });
  for (let i = 0; i < slides.length; i++) await slides[i].screenshot({ path: `${outDir}/${name}/${String(i + 1).padStart(2, "0")}.png` });
  console.log(name, slides.length, "slides");
  await p.close();
}
await b.close();
