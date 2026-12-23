// Renders the 7.0 s 1080p (1920x1080, 2.39:1 aperture) final-look hero shot: brand/v2/film/hero.mp4
// Plus optional 3 verification stills (--check) and measures true wall-clock render time + 90 s estimate.
// Strictly uses real licensed foley (paper slide + soft typewriter ticks on each of the 14 hand-drawn circles).
import { createRequire } from "node:module";
import { spawn, execFileSync } from "node:child_process";
import http from "node:http";
import { readdirSync, existsSync, readFileSync, writeFileSync, unlinkSync } from "node:fs";
import { homedir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const BRAND_V2 = path.resolve(HERE, "..");
const req = createRequire(import.meta.url);
const { chromium } = req(path.resolve(HERE, "../../node_modules/playwright-core"));

const FFMPEG = "/home/herd/work/projects/two-voices/film/remotion/node_modules/@remotion/compositor-linux-arm64-gnu/ffmpeg";
const OUT_MP4 = path.join(HERE, "hero.mp4");
const HERO_WAV = path.join(HERE, ".hero-mix.wav");

const WIDTH = 1920;
const HEIGHT = 1080;
const FPS = 24;
const DURATION = 7.0;
const TOTAL_FRAMES = Math.round(DURATION * FPS); // 168 frames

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

const checkOnly = process.argv.includes("--check");

async function main() {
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
    await page.waitForTimeout(200);
    const cdp = await context.newCDPSession(page);

    if (checkOnly) {
      for (const [name, ts] of [[".hero-check-1.png", 0.5], [".hero-check-2.png", 3.6], [".hero-check-3.png", 6.4]]) {
        await page.evaluate((x) => window.renderAt(x), ts);
        const { data } = await cdp.send("Page.captureScreenshot", { format: "png" });
        writeFileSync(path.join(HERE, name), Buffer.from(data, "base64"));
        console.log(`Wrote ${name} (t=${ts}s)`);
      }
      return;
    }

    // Build licensed foley mix for hero.mp4
    execFileSync("python3", [path.join(HERE, "mix_hero_audio.py")], { stdio: "inherit" });

    console.log(`Rendering hero.mp4: ${TOTAL_FRAMES} frames (${DURATION}s @ ${FPS}fps, 1920x1080, 2.39:1 aperture, ffmpeg -threads 2)...`);
    const tStart = Date.now();
    const ff = spawn(FFMPEG, [
      "-y",
      "-f", "image2pipe",
      "-vcodec", "png",
      "-framerate", String(FPS),
      "-i", "-",
      "-i", HERO_WAV,
      "-map", "0:v:0",
      "-map", "1:a:0",
      "-c:v", "libx264",
      "-preset", "medium",
      "-crf", "16",
      "-pix_fmt", "yuv420p",
      "-c:a", "aac",
      "-b:a", "192k",
      "-shortest",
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
      if ((f + 1) % 42 === 0 || f === TOTAL_FRAMES - 1) {
        console.log(`  hero frame ${f + 1}/${TOTAL_FRAMES} (${((Date.now() - tStart) / 1000).toFixed(1)}s)`);
      }
    }
    ff.stdin.end();
    await ffDone;
    const elapsedSec = (Date.now() - tStart) / 1000;
    const est90sMin = ((elapsedSec / DURATION) * 90.0) / 60.0;
    console.log(`DONE hero.mp4: ${elapsedSec.toFixed(1)}s wall-clock for ${DURATION}s (${(elapsedSec / TOTAL_FRAMES).toFixed(3)}s/frame)`);
    console.log(`ESTIMATE for full 90s @ 1080p 24fps (2,160 frames): ~${est90sMin.toFixed(1)} minutes`);
    if (existsSync(HERO_WAV)) unlinkSync(HERO_WAV);
  } finally {
    await browser.close();
    server.close();
  }
}

main().catch((e) => { console.error(e); process.exit(1); });
