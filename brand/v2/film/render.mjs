// Deterministic renderer for Mycelium Promo Film (Gate 2: 16-frame storyboard + contact sheet + 720p timed animatic).
// Uses headless Playwright Chromium with ANGLE/Vulkan SwiftShader WebGL2 + Three.js r170 + ARM64 ffmpeg (-threads 2).
// Usage:
//   nice -n 19 node brand/v2/film/render.mjs --stills       # renders 16 PNGs in frames/
//   nice -n 19 node brand/v2/film/render.mjs --animatic     # renders silent video + muxes licensed audio -> animatic.mp4
//   nice -n 19 node brand/v2/film/render.mjs                # renders both stills and animatic
import { createRequire } from "node:module";
import { spawn, execFileSync } from "node:child_process";
import http from "node:http";
import { readdirSync, existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const BRAND_V2 = path.resolve(HERE, "..");
const req = createRequire(import.meta.url);
const { chromium } = req(path.resolve(HERE, "../../node_modules/playwright-core"));

const FFMPEG = "/home/herd/work/projects/two-voices/film/remotion/node_modules/@remotion/compositor-linux-arm64-gnu/ffmpeg";
const FRAMES_DIR = path.join(HERE, "frames");
const MIX_WAV = path.join(HERE, ".animatic-mix.wav");
const OUT_MP4 = path.join(HERE, "animatic.mp4");

const WIDTH = 1280;
const HEIGHT = 720;
const FPS = 15; // smooth rough timed animatic at 720p, fast under <=2 cores
const DURATION = 84.0;
const TOTAL_FRAMES = Math.round(DURATION * FPS); // 1,260 frames

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".mjs": "application/javascript; charset=utf-8",
  ".woff2": "font/woff2",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".json": "application/json",
};

function startStaticServer(rootDir) {
  return new Promise((resolve) => {
    const server = http.createServer((reqObj, res) => {
      const cleanUrl = (reqObj.url || "/").split("?")[0];
      const rel = path.normalize(cleanUrl).replace(/^(\.\.[/\\])+/, "");
      const filePath = path.join(rootDir, rel);
      if (!filePath.startsWith(rootDir) || !existsSync(filePath)) {
        res.writeHead(404);
        res.end("Not found");
        return;
      }
      const ext = path.extname(filePath);
      res.writeHead(200, { "Content-Type": MIME[ext] || "application/octet-stream" });
      res.end(readFileSync(filePath));
    });
    server.listen(0, "127.0.0.1", () => {
      const { port } = server.address();
      resolve({ server, baseUrl: `http://127.0.0.1:${port}` });
    });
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
  return undefined;
}

const args = new Set(process.argv.slice(2));
const doStills = args.has("--stills") || (!args.has("--stills") && !args.has("--animatic"));
const doAnimatic = args.has("--animatic") || (!args.has("--stills") && !args.has("--animatic"));

async function main() {
  const t0 = Date.now();
  mkdirSync(FRAMES_DIR, { recursive: true });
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
    const context = await browser.newContext({
      viewport: { width: WIDTH, height: HEIGHT },
      deviceScaleFactor: 1,
    });
    const page = await context.newPage();
    page.on("pageerror", (e) => console.error("PAGE ERROR:", e));
    page.on("console", (msg) => {
      if (msg.type() === "error") console.error("CONSOLE ERROR:", msg.text());
    });

    await page.goto(`${baseUrl}/film/scene.html`, { waitUntil: "load" });
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(250);

    const fonts = await page.evaluate(() => [...new Set([...document.fonts].filter((f) => f.status === "loaded").map((f) => f.family))]);
    console.log("Loaded fonts:", fonts.join(", "));

    const shots = await page.evaluate(() => window.SHOTS);
    const cdp = await context.newCDPSession(page);

    if (doStills) {
      for (const s of shots) {
        await page.evaluate((ts) => window.renderAt(ts), s.mid);
        const { data } = await cdp.send("Page.captureScreenshot", { format: "png" });
        const out = path.join(FRAMES_DIR, `shot-${String(s.id).padStart(2, "0")}.png`);
        writeFileSync(out, Buffer.from(data, "base64"));
        console.log(`Wrote frames/shot-${String(s.id).padStart(2, "0")}.png (t=${s.mid.toFixed(1)}s)`);
      }
      console.log(`16 storyboard PNGs rendered in ${((Date.now() - t0) / 1000).toFixed(1)}s`);
    }

    if (doAnimatic) {
      if (!existsSync(MIX_WAV)) {
        throw new Error(`Missing audio mix WAV at ${MIX_WAV}. Run mix_audio.py first.`);
      }
      console.log(`Rendering ${TOTAL_FRAMES} frames (${DURATION}s @ ${FPS}fps, 1280x720, ffmpeg -threads 2)...`);
      const ff = spawn(FFMPEG, [
        "-y",
        "-f", "image2pipe",
        "-vcodec", "mjpeg",
        "-framerate", String(FPS),
        "-i", "-",
        "-i", MIX_WAV,
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "20",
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

      const a0 = Date.now();
      for (let f = 0; f < TOTAL_FRAMES; f++) {
        const ts = f / FPS;
        await page.evaluate((x) => window.renderAt(x), ts);
        const { data } = await cdp.send("Page.captureScreenshot", { format: "jpeg", quality: 92 });
        const buf = Buffer.from(data, "base64");
        if (!ff.stdin.write(buf)) {
          await new Promise((r) => ff.stdin.once("drain", r));
        }
        if ((f + 1) % 150 === 0 || f === TOTAL_FRAMES - 1) {
          console.log(`  frame ${f + 1}/${TOTAL_FRAMES} (${((Date.now() - a0) / 1000).toFixed(1)}s)`);
        }
      }
      ff.stdin.end();
      await ffDone;
      console.log(`Wrote ${OUT_MP4} in ${((Date.now() - a0) / 1000).toFixed(1)}s`);
    }
  } finally {
    await browser.close();
    server.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
