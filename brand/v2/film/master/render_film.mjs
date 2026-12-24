// Segment renderer: scene.html -> 1920x1080 @ 24fps (viewport 1280x720, deviceScaleFactor 1.5).
// Usage: node master/render_film.mjs <t0> <t1> <out.mp4> [--endcard]
// Frames go to brand/v2/film/.tmp/<name>/ in batches (disk checked between batches), encoded, then deleted.
import { createRequire } from "node:module";
import { spawn, execFileSync } from "node:child_process";
import http from "node:http";
import { readdirSync, existsSync, mkdirSync, readFileSync, writeFileSync, rmSync } from "node:fs";
import { homedir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const FILM = path.resolve(HERE, "..");
const BRAND_V2 = path.resolve(FILM, "..");
const REPO = path.resolve(FILM, "../../..");
const req = createRequire(import.meta.url);
const { chromium } = req(path.resolve(BRAND_V2, "../node_modules/playwright-core"));
const FFMPEG = "/home/herd/work/projects/two-voices/film/remotion/node_modules/@remotion/compositor-linux-arm64-gnu/ffmpeg";
const FPS = 24, BATCH = 120, MIN_GB = 25;

const [t0s, t1s, outArg] = process.argv.slice(2);
const useEndcard = process.argv.includes("--endcard");
if (!outArg) { console.error("usage: render_film.mjs t0 t1 out.mp4 [--endcard]"); process.exit(2); }
const t0 = parseFloat(t0s), t1 = parseFloat(t1s), OUT = path.resolve(outArg);
const nFrames = Math.round((t1 - t0) * FPS);
const TMP = path.join(FILM, ".tmp", path.basename(OUT, ".mp4"));

const MIME = { ".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "application/javascript", ".woff2": "font/woff2", ".svg": "image/svg+xml", ".png": "image/png" };
function diskOk(tag) {
  const gb = parseInt(execFileSync("df", ["--output=avail", "-BG", "/"]).toString().split("\n")[1], 10);
  console.log(`[disk] ${tag}: ${gb}G avail`);
  if (gb < MIN_GB) { console.error(`ABORT: only ${gb}G free (<${MIN_GB}G) at ${tag}`); return false; }
  return true;
}
function startServer() {
  return new Promise((resolve) => {
    const server = http.createServer((r, res) => {
      const u = (r.url || "/").split("?")[0];
      let fp;
      if (u.startsWith("/__story/")) fp = path.join(REPO, "out/brand/story", path.basename(u));
      else if (u.startsWith("/__review/")) fp = path.join(REPO, "out/brand/film-review", path.basename(u));
      else fp = path.join(BRAND_V2, path.normalize(u).replace(/^(\.\.[/\\])+/, ""));
      if (!existsSync(fp)) { res.writeHead(404); res.end(); return; }
      res.writeHead(200, { "Content-Type": MIME[path.extname(fp)] || "application/octet-stream" });
      res.end(readFileSync(fp));
    });
    server.listen(0, "127.0.0.1", () => resolve({ server, baseUrl: `http://127.0.0.1:${server.address().port}` }));
  });
}
function chromiumPath() {
  const root = path.join(homedir(), ".cache/ms-playwright");
  for (const d of readdirSync(root).filter((x) => x.startsWith("chromium-")).sort().reverse())
    for (const sub of ["chrome-linux/chrome", "chrome-linux-arm64/chrome", "chrome-linux/chromium"]) {
      const p = path.join(root, d, sub); if (existsSync(p)) return p;
    }
}

if (!diskOk("start")) process.exit(3);
rmSync(TMP, { recursive: true, force: true }); mkdirSync(TMP, { recursive: true });
const { server, baseUrl } = await startServer();
const browser = await chromium.launch({ executablePath: chromiumPath(), args: ["--no-sandbox", "--disable-gpu-sandbox", "--font-render-hinting=none"] });
let code = 0;
try {
  const context = await browser.newContext({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1.5 });
  if (useEndcard) {
    const ec = JSON.parse(readFileSync(path.join(HERE, "endcard.json"), "utf8"));
    await context.addInitScript((e) => { window.ENDCARD = e; }, ec);
  }
  const page = await context.newPage();
  page.on("pageerror", (e) => console.error("PAGE ERROR:", e));
  await page.goto(`${baseUrl}/film/scene.html`, { waitUntil: "load" });
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(200);
  const cdp = await context.newCDPSession(page);
  for (let i = 0; i < nFrames; i++) {
    if (i % BATCH === 0 && !diskOk(`${path.basename(OUT)} frame ${i}`)) { code = 3; break; }
    await page.evaluate(async (x) => {
      window.renderAt(x);
      await Promise.all([...document.images].map((img) => img.complete ? null : new Promise((r) => { img.onload = img.onerror = r; })));
    }, t0 + i / FPS);
    const { data } = await cdp.send("Page.captureScreenshot", { format: "png", clip: { x: 0, y: 0, width: 1280, height: 720, scale: 1.5 } });
    writeFileSync(path.join(TMP, `f${String(i).padStart(5, "0")}.png`), Buffer.from(data, "base64"));
    if ((i + 1) % 120 === 0 || i === nFrames - 1) console.log(`  ${path.basename(OUT)} frame ${i + 1}/${nFrames}`);
  }
  if (code === 0) {
    await new Promise((res, rej) => {
      const ff = spawn(FFMPEG, ["-y", "-v", "error", "-framerate", String(FPS), "-i", path.join(TMP, "f%05d.png"), "-an",
        "-c:v", "libx264", "-profile:v", "high", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", "-r", String(FPS),
        "-threads", "2", "-movflags", "+faststart", OUT], { stdio: "inherit" });
      ff.on("close", (c) => (c === 0 ? res() : rej(new Error("ffmpeg " + c))));
    });
    console.log(`DONE ${OUT} (${nFrames} frames)`);
  }
} catch (e) { console.error(e); code = 1; }
finally {
  await browser.close(); server.close();
  rmSync(TMP, { recursive: true, force: true });
}
process.exit(code);
