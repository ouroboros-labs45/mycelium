// node scripts/team-walk.mjs <prefix> <w> <h> <business>   — scripted walk-through: arrive, open each helper, No flow, yes, switch
import { chromium } from "playwright-core"; import fs from "node:fs";
const [name, w, h, biz] = process.argv.slice(2);
const OUT = "/home/herd/work/hackathons-hq/out/mycelium-site2";
const b = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
const ctx = await b.newContext({ viewport: { width: +w, height: +h }, deviceScaleFactor: 1, hasTouch: +w < 900 });
const p = await ctx.newPage(); const errs = [];
p.on("console", (m) => m.type() === "error" && errs.push(m.text())); p.on("pageerror", (e) => errs.push(String(e)));
const shot = async (tag) => { const f = `${OUT}/${name}-${tag}.jpg`; await p.screenshot({ path: f, type: "jpeg", quality: 60 }); fs.writeFileSync(`${OUT}/b64/${name}-${tag}.b64`, fs.readFileSync(f).toString("base64")); console.log(tag); };
await p.goto("http://127.0.0.1:5199/?view=team"); await p.waitForSelector(".tm-pick"); await p.waitForTimeout(3500); await shot("1-choose");
await p.click(`.tm-pick >> nth=${biz === "umrah" ? 1 : 0}`); await p.waitForSelector(".tm-lab"); await p.waitForTimeout(5000); await shot("2-team");
const labels = await p.$$(".tm-hit"); console.log("helpers", labels.length);
await p.click(".tm-cta"); await p.waitForTimeout(3500); await shot("3-open");
const no = await p.$(".tm-no");
if (no) { await no.click(); await p.waitForTimeout(1800); await shot("4-why"); const chip = await p.$(".tm-chip"); if (chip) { await chip.click(); await p.waitForTimeout(3000); await shot("5-after-no"); } }
else { console.log("no No button on first helper"); }
const sw = await p.$(".tm-switch"); if (sw) { await sw.click(); await p.waitForTimeout(900); await shot("6-leaving"); await p.waitForTimeout(5500); await shot("7-switched"); }
await p.goBack().catch(() => {}); await p.waitForTimeout(1500); await shot("8-back");
console.log("errors:", JSON.stringify(errs)); await b.close();
