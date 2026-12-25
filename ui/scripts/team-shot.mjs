// node scripts/team-shot.mjs <name> <w> <h> [steps...]  — screenshots of ?view=team (local dev server)
import { chromium } from "playwright-core";
import fs from "node:fs";
const [name, w, h, ...steps] = process.argv.slice(2);
const OUT = "/home/herd/work/hackathons-hq/out/mycelium-site2";
const b = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
const ctx = await b.newContext({ viewport: { width: +w, height: +h }, deviceScaleFactor: 1, hasTouch: +w < 900 });
const p = await ctx.newPage();
const errs = []; p.on("console", (m) => m.type() === "error" && errs.push(m.text())); p.on("pageerror", (e) => errs.push(String(e)));
await p.goto("http://127.0.0.1:5199/?view=team" + (process.env.B ? "&b=" + process.env.B : "") + (process.env.STILL ? "&still" : ""));
await p.waitForSelector(process.env.B === undefined && process.env.CHOOSE ? ".tm-pick" : ".tm-lab", { timeout: 15000 }); await p.waitForTimeout(4500);
async function shot(tag) {
  const f = `${OUT}/${name}-${tag}.jpg`;
  await p.screenshot({ path: f, type: "jpeg", quality: 72 });
  fs.writeFileSync(`${OUT}/b64/${name}-${tag}.b64`, fs.readFileSync(f).toString("base64"));
  console.log(f, fs.statSync(f).size);
}
await shot("1-arrival");
for (const s of steps) {
  if (s.startsWith("scroll:")) { await p.evaluate((y) => window.scrollTo(0, y), +s.slice(7)); await p.waitForTimeout(1500); await shot("scroll" + s.slice(7)); }
  if (s === "open") { await p.click(".tm-cta"); await p.waitForTimeout(4500); await shot("2-open"); }
  if (s === "yes") { await p.click(".tm-yes"); await p.waitForTimeout(480); await shot("3-stamp"); await p.waitForTimeout(3200); await shot("4-after"); }
}
console.log("errors:", JSON.stringify(errs));
await b.close();
