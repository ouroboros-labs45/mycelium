// Renders animatic v2 (72.0 s @ 1280x720 15fps) by:
//   1. Rendering Shots 01 (0..3.5s) and Shots 03..16 (13.0..72.0s) from scene.html (with real story-mode screenshots)
//   2. Splicing the real hero.mp4 v3 (9.5s) cleanly into Shot 02 (3.5..13.0s) via ffmpeg concat
//   3. Muxing the licensed audio track (.animatic-mix.wav) -> brand/v2/film/animatic.mp4
//   4. Exporting 16 storyboard stills (frames/shot-01.png..shot-16.png) and every-2s review stills
//      in out/brand/film-review/animatic-v2/t000.png .. t072.png (including the final tail frame!).
import { createRequire } from "node:module";
import { spawn, execFileSync } from "node:child_process";
import http from "node:http";
import { readdirSync, existsSync, mkdirSync, readFileSync, writeFileSync, unlinkSync } from "node:fs";
import { homedir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const BRAND_V2 = path.resolve(HERE, "..");
const REPO = path.resolve(HERE, "../../..");
const STORY_DIR = path.join(REPO, "out/brand/story");
const REVIEW_ROOT = path.join(REPO, "out/brand/film-review");
const ANIM_REVIEW_DIR = path.join(REVIEW_ROOT, "animatic-v2");
const FRAMES_DIR = path.join(HERE, "frames");
const req = createRequire(import.meta.url);
const { chromium } = req(path.resolve(HERE, "../../node_modules/playwright-core"));

const FFMPEG = "/home/herd/work/projects/two-voices/film/remotion/node_modules/@remotion/compositor-linux-arm64-gnu/ffmpeg";
const HERO_MP4 = path.join(HERE, "hero.mp4");
const MIX_WAV = path.join(HERE, ".animatic-mix.wav");
const OUT_MP4 = path.join(HERE, "animatic.mp4");

const WIDTH = 1280;
const HEIGHT = 720;
const FPS = 15;
const DURATION = 72.0;

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".woff2": "font/woff2",
  ".svg": "image/svg+xml",
  ".png": "image/png",
};

function startStaticServer() {
  return new Promise((resolve) => {
    const server = http.createServer((reqObj, res) => {
      const cleanUrl = (reqObj.url || "/").split("?")[0];
      let filePath;
      if (cleanUrl.startsWith("/__story/")) {
        filePath = path.join(STORY_DIR, path.basename(cleanUrl));
      } else if (cleanUrl.startsWith("/__review/")) {
        filePath = path.join(REVIEW_ROOT, path.basename(cleanUrl));
      } else {
        const rel = path.normalize(cleanUrl).replace(/^(\.\.[/\\])+/, "");
        filePath = path.join(BRAND_V2, rel);
      }
      if (!existsSync(filePath)) { res.writeHead(404); res.end("Not found"); return; }
      res.writeHead(200, { "Content-Type": MIME[path.extname(filePath)] || "application/octet-stream" });
      res.end(readFileSync(filePath));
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

async function renderSegment(page, cdp, tStart, tEnd, outPath) {
  const nFrames = Math.round((tEnd - tStart) * FPS);
  const ff = spawn(FFMPEG, [
    "-y",
    "-f", "image2pipe",
    "-vcodec", "mjpeg",
    "-framerate", String(FPS),
    "-i", "-",
    "-an",
    "-c:v", "libx264",
    "-preset", "fast",
    "-crf", "19",
    "-pix_fmt", "yuv420p",
    "-r", String(FPS),
    "-threads", "2",
    outPath,
  ], { stdio: ["pipe", "inherit", "pipe"] });
  let err = "";
  ff.stderr.on("data", (d) => { err += d.toString(); });
  const done = new Promise((res, rej) => ff.on("close", (c) => (c === 0 ? res() : rej(new Error(err)))));

  for (let i = 0; i < nFrames; i++) {
    const ts = tStart + i / FPS;
    await page.evaluate(async (x) => {
      window.renderAt(x);
      await Promise.all([...document.images].map((img) => img.complete ? null : new Promise((r) => { img.onload = img.onerror = r; })));
    }, ts);
    const { data } = await cdp.send("Page.captureScreenshot", { format: "jpeg", quality: 92 });
    if (!ff.stdin.write(Buffer.from(data, "base64"))) {
      await new Promise((r) => ff.stdin.once("drain", r));
    }
    if ((i + 1) % 150 === 0 || i === nFrames - 1) {
      console.log(`  segment [${tStart.toFixed(1)}..${tEnd.toFixed(1)}s] frame ${i + 1}/${nFrames}`);
    }
  }
  ff.stdin.end();
  await done;
}

const stillsOnly = process.argv.includes("--stills");

async function main() {
  const t0 = Date.now();
  mkdirSync(FRAMES_DIR, { recursive: true });
  mkdirSync(ANIM_REVIEW_DIR, { recursive: true });
  const { server, baseUrl } = await startStaticServer();

  const browser = await chromium.launch({
    executablePath: chromiumPath(),
    args: ["--no-sandbox", "--disable-gpu-sandbox", "--font-render-hinting=none"],
  });

  try {
    const context = await browser.newContext({ viewport: { width: WIDTH, height: HEIGHT }, deviceScaleFactor: 1 });
    const page = await context.newPage();
    page.on("pageerror", (e) => console.error("PAGE ERROR:", e));
    await page.goto(`${baseUrl}/film/scene.html`, { waitUntil: "load" });
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(200);

    const shots = await page.evaluate(() => window.SHOTS);
    const cdp = await context.newCDPSession(page);

    // 1. Render 16 storyboard stills (awaiting any embedded images so Shot 02 & Shots 13–14 are 100% crisp)
    for (const s of shots) {
      await page.evaluate(async (ts) => {
        window.renderAt(ts);
        await Promise.all([...document.images].map((img) => img.complete ? null : new Promise((r) => { img.onload = img.onerror = r; })));
      }, s.mid);
      const { data } = await cdp.send("Page.captureScreenshot", { format: "png" });
      writeFileSync(path.join(FRAMES_DIR, `shot-${String(s.id).padStart(2, "0")}.png`), Buffer.from(data, "base64"));
      console.log(`Wrote frames/shot-${String(s.id).padStart(2, "0")}.png (t=${s.mid.toFixed(1)}s)`);
    }
    if (stillsOnly) return;

    // 2. Render part A (0..3.5 s), convert hero.mp4 v3 to matching 1280x720 15fps part B (3.5..13.0 s), render part C (13.0..72.0 s)
    const partA = path.join(HERE, ".part-a.mp4");
    const partB = path.join(HERE, ".part-b-hero.mp4");
    const partC = path.join(HERE, ".part-c.mp4");
    const concatTxt = path.join(HERE, ".concat.txt");

    console.log("Rendering Part A (0.0..3.5s)...");
    await renderSegment(page, cdp, 0.0, 3.5, partA);

    console.log("Transcoding hero.mp4 v3 -> 720p 15fps Part B (3.5..13.0s)...");
    execFileSync(FFMPEG, [
      "-y", "-i", HERO_MP4, "-an",
      "-vf", `scale=${WIDTH}:${HEIGHT}:flags=lanczos`,
      "-r", String(FPS),
      "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
      "-threads", "2", partB,
    ], { stdio: "inherit" });

    console.log("Rendering Part C (13.0..72.0s)...");
    await renderSegment(page, cdp, 13.0, DURATION, partC);

    // 3. Build licensed audio mix + concatenate parts + mux into final brand/v2/film/animatic.mp4
    execFileSync("python3", [path.join(HERE, "mix_audio.py")], { stdio: "inherit" });
    writeFileSync(concatTxt, `file '${partA}'\nfile '${partB}'\nfile '${partC}'\n`);

    console.log("Concatenating + muxing animatic.mp4 (72.0s, 1280x720, 15fps, AAC 192k)...");
    execFileSync(FFMPEG, [
      "-y",
      "-f", "concat", "-safe", "0", "-i", concatTxt,
      "-i", MIX_WAV,
      "-map", "0:v:0", "-map", "1:a:0",
      "-c:v", "copy",
      "-c:a", "aac", "-b:a", "192k",
      "-shortest", "-threads", "2", "-movflags", "+faststart",
      OUT_MP4,
    ], { stdio: "inherit" });

    // Clean temporary files
    for (const tmp of [partA, partB, partC, concatTxt, MIX_WAV]) {
      if (existsSync(tmp)) unlinkSync(tmp);
    }

    // 4. Extract EVERY-2s stills directly from the finished animatic.mp4 into out/brand/film-review/animatic-v2/
    //    Explicitly extract t=0, 2, 4, ..., 70 AND the tail frame t=71.90 (saved as t072.png) so the tail is verified!
    console.log("Extracting every-2s review stills into out/brand/film-review/animatic-v2/...");
    for (let s = 0; s <= 72; s += 2) {
      const seek = s === 72 ? 71.85 : s;
      const outPng = path.join(ANIM_REVIEW_DIR, `t${String(s).padStart(3, "0")}.png`);
      execFileSync(FFMPEG, [
        "-v", "error", "-y",
        "-ss", seek.toFixed(2),
        "-i", OUT_MP4,
        "-frames:v", "1",
        "-threads", "2",
        outPng,
      ]);
    }
    console.log(`DONE animatic v2 + 37 every-2s review stills (t000..t072) in ${((Date.now() - t0) / 1000).toFixed(1)}s`);
  } finally {
    await browser.close();
    server.close();
  }
}

main().catch((e) => { console.error(e); process.exit(1); });
