// Renders hero.mp4 v2 (9.5 s @ 1080p 24fps, 2.39:1 inside 16:9, true optical DOF/bloom/halation/grain)
// and exports 4 1080p review stills to out/brand/film-review/hero-v2-*.png.
// Audio: pure real silence (PM Addendum 2: licensed pen/marker scratch or silence if none licensed;
// verified no pen/marker scratch exists in brand/audio/foley/).
// Usage:
//   nice -n 19 node brand/v2/film/render_hero.mjs --stills   # renders 4 stills in out/brand/film-review/
//   nice -n 19 node brand/v2/film/render_hero.mjs            # renders 4 stills + hero.mp4 v2 with timing
import { createRequire } from "node:module";
import { spawn } from "node:child_process";
import http from "node:http";
import { readdirSync, existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const BRAND_V2 = path.resolve(HERE, "..");
const REPO = path.resolve(HERE, "../../..");
const REVIEW_DIR = path.join(REPO, "out/brand/film-review");
const req = createRequire(import.meta.url);
const { chromium } = req(path.resolve(HERE, "../../node_modules/playwright-core"));

const FFMPEG = "/home/herd/work/projects/two-voices/film/remotion/node_modules/@remotion/compositor-linux-arm64-gnu/ffmpeg";
const OUT_MP4 = path.join(HERE, "hero.mp4");

const WIDTH = 1920;
const HEIGHT = 1080;
const FPS = 24;
const DURATION = 9.5;
const TOTAL_FRAMES = Math.round(DURATION * FPS); // 228 frames

// 4 key narrative stills for PM / lead visual review at 1080p (round 3)
const REVIEW_STILLS = [
  { name: "hero-v3-1-macro.png",      t: 0.75, note: "Macro order #0206 legible + 'It's always only.'" },
  { name: "hero-v3-2-wide-hold.png",  t: 5.50, note: "Wide hold: organic 4-district night city, seamless haze, all 5,528 identical" },
  { name: "hero-v3-3-first-mark.png", t: 6.75, note: "First hand-drawn circle landed + lit chanterelle beacon + beat of nothing" },
  { name: "hero-v3-4-reveal.png",     t: 9.10, note: "All 14 circled & lit chanterelle + '5,528 orders. 14 wrong.' + Kondapur dark-clean" },
];

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".woff2": "font/woff2",
  ".png": "image/png",
};

function startStaticServer(rootDir) {
  return new Promise((resolve) => {
    const server = http.createServer((r, res) => {
      const clean = (r.url || "/").split("?")[0];
      const rel = path.normalize(clean).replace(/^(\.\.[/\\])+/, "");
      const fp = path.join(rootDir, rel);
      if (!fp.startsWith(rootDir) || !existsSync(fp)) { res.writeHead(404); res.end(); return; }
      res.writeHead(200, { "Content-Type": MIME[path.extname(fp)] || "application/octet-stream" });
      res.end(readFileSync(fp));
    });
    server.listen(0, "127.0.0.1", () => resolve({ server, baseUrl: `http://127.0.0.1:${server.address().port}` }));
  });
}

function chromiumPath() {
  const root = path.join(homedir(), ".cache/ms-playwright");
  const dirs = readdirSync(root).filter((d) => d.startsWith("chromium-")).sort().reverse();
  for (const d of dirs) {
    for (const sub of ["chrome-linux/chrome", "chrome-linux-arm64/chrome", "chrome-linux/chromium"]) {
      const p = path.join(root, d, sub);
      if (existsSync(p)) return p;
    }
  }
}

const stillsOnly = process.argv.includes("--stills");

async function main() {
  mkdirSync(REVIEW_DIR, { recursive: true });
  const { server, baseUrl } = await startStaticServer(BRAND_V2);
  const browser = await chromium.launch({
    executablePath: chromiumPath(),
    args: [
      "--no-sandbox",
      "--disable-gpu-sandbox",
      "--use-gl=angle",
      "--use-angle=swiftshader",
      "--enable-webgl",
      "--ignore-gpu-blocklist",
      "--font-render-hinting=none",
    ],
  });

  try {
    const context = await browser.newContext({ viewport: { width: WIDTH, height: HEIGHT }, deviceScaleFactor: 1 });
    const page = await context.newPage();
    page.on("pageerror", (e) => console.error("PAGE ERROR:", e));
    await page.goto(`${baseUrl}/film/hero.html`, { waitUntil: "load" });
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(250);
    const cdp = await context.newCDPSession(page);

    for (const s of REVIEW_STILLS) {
      await page.evaluate((x) => window.renderAt(x), s.t);
      const { data } = await cdp.send("Page.captureScreenshot", { format: "png" });
      const dest = path.join(REVIEW_DIR, s.name);
      writeFileSync(dest, Buffer.from(data, "base64"));
      console.log(`Wrote out/brand/film-review/${s.name} (t=${s.t.toFixed(2)}s) — ${s.note}`);
    }

    if (stillsOnly) return;

    console.log(`Rendering hero.mp4 v2: ${TOTAL_FRAMES} frames (${DURATION}s @ ${FPS}fps, 1920x1080, 2.39:1 inside 16:9, silent, ffmpeg -threads 2)...`);
    const tStart = Date.now();
    const ff = spawn(FFMPEG, [
      "-y",
      "-f", "image2pipe",
      "-vcodec", "png",
      "-framerate", String(FPS),
      "-i", "-",
      "-an",
      "-c:v", "libx264",
      "-preset", "medium",
      "-crf", "16",
      "-pix_fmt", "yuv420p",
      "-threads", "2",
      "-movflags", "+faststart",
      OUT_MP4,
    ], { stdio: ["pipe", "inherit", "pipe"] });

    let ffErr = "";
    ff.stderr.on("data", (d) => { ffErr += d.toString(); });
    const ffDone = new Promise((resolve, reject) => {
      ff.on("close", (code) => (code === 0 ? resolve() : reject(new Error(`ffmpeg exited ${code}\n${ffErr}`))));
      ff.on("error", reject);
    });

    for (let f = 0; f < TOTAL_FRAMES; f++) {
      const ts = f / FPS;
      await page.evaluate((x) => window.renderAt(x), ts);
      const { data } = await cdp.send("Page.captureScreenshot", { format: "png" });
      const buf = Buffer.from(data, "base64");
      if (!ff.stdin.write(buf)) {
        await new Promise((r) => ff.stdin.once("drain", r));
      }
      if ((f + 1) % 57 === 0 || f === TOTAL_FRAMES - 1) {
        console.log(`  hero v2 frame ${f + 1}/${TOTAL_FRAMES} (${((Date.now() - tStart) / 1000).toFixed(1)}s)`);
      }
    }
    ff.stdin.end();
    await ffDone;
    const elapsedSec = (Date.now() - tStart) / 1000;
    const est75sMin = ((elapsedSec / DURATION) * 75.0) / 60.0;
    const est90sMin = ((elapsedSec / DURATION) * 90.0) / 60.0;
    console.log(`DONE hero.mp4 v2: ${elapsedSec.toFixed(1)}s wall-clock for ${DURATION}s (${(elapsedSec / TOTAL_FRAMES).toFixed(3)}s/frame)`);
    console.log(`ESTIMATE: 75s = ~${est75sMin.toFixed(1)} min | 90s = ~${est90sMin.toFixed(1)} min (at full hero multi-pass 1080p 24fps)`);
  } finally {
    await browser.close();
    server.close();
  }
}

main().catch((e) => { console.error(e); process.exit(1); });
