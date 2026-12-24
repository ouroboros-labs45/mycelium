// Deterministic 1080p render script for Mycelium Zyrelyx architecture motion test.
// Reuses brand/node_modules/playwright-core + system Chromium + ARM64 ffmpeg at low concurrency.
// Usage:
//   node brand/v2/arch-motion/render.mjs            # renders 4 stills + test.mp4 (18s @ 30fps)
//   node brand/v2/arch-motion/render.mjs --stills   # renders only still-1.png .. still-4.png
import { createRequire } from "node:module";
import { spawn } from "node:child_process";
import { readdirSync, existsSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const req = createRequire(import.meta.url);
const { chromium } = req(path.resolve(HERE, "../../node_modules/playwright-core"));

const FFMPEG = "/home/herd/work/projects/two-voices/film/remotion/node_modules/@remotion/compositor-linux-arm64-gnu/ffmpeg";
const HTML_FILE = path.join(HERE, "index.html");
const OUT_MP4 = path.join(HERE, "test.mp4");

const WIDTH = 1920;
const HEIGHT = 1080;
const FPS = 30;
const DURATION = 18.0; // <= 20s
const TOTAL_FRAMES = Math.round(DURATION * FPS); // 540 frames

// 4 milestone stills corresponding to key narrative beats
const STILLS = [
  { name: "still-1.png", t: 8.05, label: "Event -> Cell + Memory read (14/14 recall)" },
  { name: "still-2.png", t: 9.55, label: "PolicyGuard 5-step + Dial (APPROVE) -> Draft PENDING" },
  { name: "still-3.png", t: 12.30, label: "Owner Approval re-check -> EXECUTED -> Export why" },
  { name: "still-4.png", t: 17.40, label: "Procurement -> meat + staples split (SUGGEST)" },
];

function chromiumPath() {
  const root = path.join(homedir(), ".cache/ms-playwright");
  const dirs = readdirSync(root).filter((d) => d.startsWith("chromium-")).sort().reverse();
  for (const d of dirs) {
    for (const sub of ["chrome-linux/chrome", "chrome-linux-arm64/chrome", "chrome-linux/chromium"]) {
      const p = path.join(root, d, sub);
      if (existsSync(p)) return p;
    }
  }
  return undefined;
}

const stillsOnly = process.argv.includes("--stills");

async function main() {
  const t0 = Date.now();
  const browser = await chromium.launch({
    executablePath: chromiumPath(),
    args: ["--no-sandbox", "--disable-gpu-sandbox", "--font-render-hinting=none"],
  });

  try {
    const context = await browser.newContext({
      viewport: { width: WIDTH, height: HEIGHT },
      deviceScaleFactor: 1,
    });
    const page = await context.newPage();
    await page.goto(pathToFileURL(HTML_FILE).href + "?capture=1", { waitUntil: "load" });
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(200);

    // Verify Mona Sans and Monaspace Neon loaded cleanly
    const loadedFonts = await page.evaluate(() =>
      [...document.fonts].filter((f) => f.status === "loaded").map((f) => f.family)
    );
    console.log("Loaded fonts:", [...new Set(loadedFonts)].join(", "));

    // Capture 4 milestone stills first
    const cdp = await context.newCDPSession(page);
    async function snapPng() {
      const { data } = await cdp.send("Page.captureScreenshot", { format: "png" });
      return Buffer.from(data, "base64");
    }

    for (const s of STILLS) {
      await page.evaluate((t) => window.renderAt(t), s.t);
      const buf = await snapPng();
      const outPath = path.join(HERE, s.name);
      writeFileSync(outPath, buf);
      console.log(`Wrote ${s.name} (t=${s.t.toFixed(2)}s) — ${s.label}`);
    }

    if (stillsOnly) {
      console.log(`Done (stills only) in ${((Date.now() - t0) / 1000).toFixed(1)}s`);
      return;
    }

    // Stream 540 PNG frames to ffmpeg with low CPU concurrency (-threads 2)
    console.log(`Rendering ${TOTAL_FRAMES} frames (${DURATION}s @ ${FPS}fps, 1080p, silent)...`);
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
      const t = f / FPS;
      await page.evaluate((ts) => window.renderAt(ts), t);
      const buf = await snapPng();
      if (!ff.stdin.write(buf)) {
        await new Promise((r) => ff.stdin.once("drain", r));
      }
      if ((f + 1) % 90 === 0 || f === TOTAL_FRAMES - 1) {
        const elapsed = ((Date.now() - t0) / 1000).toFixed(1);
        console.log(`  frame ${f + 1}/${TOTAL_FRAMES} (${elapsed}s)`);
      }
    }

    ff.stdin.end();
    await ffDone;
    console.log(`Wrote ${OUT_MP4} in ${((Date.now() - t0) / 1000).toFixed(1)}s`);
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
