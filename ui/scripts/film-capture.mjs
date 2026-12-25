// Film capture: plays the real site on a private server and steps time frame by frame (60 fps), no sound.
//   node scripts/film-capture.mjs <phone_yes|desk_switch|desk_split> [baseUrl]
// Needs a private copy of the data (/tmp/film-server.sh) and ?film=1 (hides only the footnote and the pointer).
// Time is stepped by hand: the page clock (timers), the scene (__filmStep) and every CSS animation/transition.
import { chromium } from "playwright-core"; import fs from "node:fs"; import { spawnSync } from "node:child_process";
const clip = process.argv[2]; const BASE = process.argv[3] ?? "http://127.0.0.1:5197";
const FF = process.env.FFMPEG ?? "/tmp/ffv/lib/python3.12/site-packages/imageio_ffmpeg/binaries/ffmpeg-linux-aarch64-v9.0.2";
const OUT = "/home/herd/work/hackathons-hq/out/mycelium-site2/film"; fs.mkdirSync(OUT, { recursive: true });
const FPS = +(process.env.FPS ?? 60), DT = 1000 / FPS;
const CFG = {
  phone_yes: { vw: 360, vh: 780, dsf: 3, url: "?view=team&b=biryani&film=1", secs: 30 },
  desk_switch: { vw: 1280, vh: 720, dsf: 1.5, url: "?view=team&b=biryani&film=1", secs: 6.5 },
  desk_split: { vw: 1280, vh: 720, dsf: 1.5, url: "?view=team&b=umrah&film=1", secs: 6.5 },
}[clip];
if (!CFG) throw new Error("unknown clip");
const dir = `/tmp/film-frames/${clip}`; fs.rmSync(dir, { recursive: true, force: true }); fs.mkdirSync(dir, { recursive: true });
const b = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--force-color-profile=srgb"] });
const ctx = await b.newContext({ viewport: { width: CFG.vw, height: CFG.vh }, deviceScaleFactor: CFG.dsf, hasTouch: CFG.vw < 900 });
const p = await ctx.newPage(); const errs = [];
p.on("pageerror", (e) => errs.push(String(e))); p.on("console", (m) => m.type() === "error" && errs.push(m.text()));
await p.clock.install({ time: new Date("2026-12-25T10:00:00") });
await p.goto(`${BASE}/${CFG.url}`); await p.waitForSelector(".tm-lab", { timeout: 20000 }); await p.waitForTimeout(6500);   // let the team grow in real time
await p.clock.pauseAt(new Date((await p.evaluate(() => Date.now())) + 500));
if (process.env.PREROLL ?? clip === "desk_split") await p.evaluate(() => { for (let i = 0; i < 240; i++) window.__filmStep(1 / 60); });   // the team is already grown when the clip starts
let T = 0, n = 0;                                            // film time in ms, frames written
const settle = () => p.waitForTimeout(8);
async function step() {                                      // advance everything by exactly one frame
  T += DT;
  await p.clock.runFor(DT);
  await p.evaluate(([dt, t]) => {
    (window).__filmStep?.(dt / 1000);
    for (const a of document.getAnimations()) { if (a.__f === undefined) { a.__f = t - dt; a.pause(); } a.currentTime = t - a.__f; }
  }, [DT, T]);
  await settle();
}
async function frame() {
  await step();
  fs.writeFileSync(`${dir}/${String(n++).padStart(5, "0")}.jpg`, await p.screenshot({ type: "jpeg", quality: 93 }));
}
const upto = async (sec) => { while (T < sec * 1000 - 0.1) await frame(); };
const mark = (s) => console.log(`${(T / 1000).toFixed(2)}s ${s}`);

if (clip === "phone_yes") {
  await upto(0.5); await p.click(".tm-cta"); mark("open Payments");
  await p.waitForSelector(".tm-yes"); const opened = T / 1000;
  await upto(opened + 1.6 + 2.0); mark("paper held 2 s, pressing Yes");     // paper is fully unrolled about 1.6 s after the tap
  const rp = p.waitForResponse((r) => /decisions\/.*\/approve/.test(r.url()), { timeout: 20000 });
  await p.click(".tm-yes"); await rp; mark("approved");
  let rode = false, landed = -1;                                  // run until the slip lands in the cell, then 1.6 s more (swell + 1 s)
  while (T < 40000) { await frame(); const on = await p.evaluate(() => window.__team.scene.hasNote()); if (on) rode = true; if (rode && !on && landed < 0) { landed = T; mark("slip landed"); } if (landed >= 0 && T > landed + 1600) break; }
} else if (clip === "desk_switch") {
  await upto(1.0); await p.click(".tm-switch"); mark("switch");
  await upto(CFG.secs);
} else if (clip === "desk_split") {
  await upto(0.8); await p.click(".tm-grow"); mark("grow");
  let split = -1;                                                  // the real sandbox runs while frames step; stop 3 s after the two helpers have appeared
  while (T < 60000) { await frame(); const t = await p.evaluate(() => document.querySelector(".tm-grow")?.textContent ?? ""); if (/Undo/.test(t) && split < 0) { split = T; mark("divided"); } if (split >= 0 && T > split + 3000) break; }
}
console.log("frames", n, "errors", JSON.stringify(errs)); await b.close();
const mp4 = `${OUT}/${clip}.mp4`;
const LIMIT = 3.85e6;                                          // the reader stops at 4 MB: keep the base64 text under 3.9 MB
let crf = +(process.env.CRF ?? 17), size = 0;
for (;;) {
  const r = spawnSync(FF, ["-y", "-framerate", String(FPS), "-i", `${dir}/%05d.jpg`, "-c:v", "libx264", "-preset", "slow", "-crf", String(crf), "-pix_fmt", "yuv420p", "-profile:v", "high", "-an", "-movflags", "+faststart", mp4], { stdio: "ignore" });
  size = fs.statSync(mp4).size; console.log("crf", crf, "mp4", size, "ffmpeg", r.status);
  if (Math.ceil(size / 3) * 4 <= LIMIT || crf >= 40) break; crf += 2;
}
fs.writeFileSync(`${OUT}/${clip}.b64`, fs.readFileSync(mp4).toString("base64"));
console.log("b64 bytes", fs.statSync(`${OUT}/${clip}.b64`).size);
