// Renders brand/v2/film/storyboard.png (4x4 contact sheet, 72.0 s animatic v2)
import { createRequire } from "node:module";
import http from "node:http";
import { readdirSync, existsSync, readFileSync } from "node:fs";
import { homedir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const BRAND_V2 = path.resolve(HERE, "..");
const req = createRequire(import.meta.url);
const { chromium } = req(path.resolve(HERE, "../../node_modules/playwright-core"));

const LOGO_B = "M3 21L6 21A3 3 0 0 0 9 18L9 18A3 3 0 0 0 6 15L6 15A3 3 0 0 1 3 12L3 6A3 3 0 0 1 6 3L6 3A3 3 0 0 1 9 6L9 6A3 3 0 0 0 12 9L12 9A3 3 0 0 0 15 6L15 6A3 3 0 0 1 18 3L18 3A3 3 0 0 1 21 6L21 12A3 3 0 0 1 18 15L18 15A3 3 0 0 0 15 18L15 18A3 3 0 0 0 18 21L21 21";

const CARDS = [
  { n: "01", tc: "0:00.0–0:03.5 (3.5s)", audio: "SILENCE",         title: "Black & silence · \"It was only ₹29.80.\" alone" },
  { n: "02", tc: "0:03.5–0:13.0 (9.5s)", audio: "SILENCE (HERO)",  title: "HERO v3: 5,528 app orders · 14 wrong (Kondapur 0)" },
  { n: "03", tc: "0:13.0–0:16.0 (3.0s)", audio: "SWITCH (LEFT)",   title: "Clock I: Owner's hand + shutter slit · \"Tonight.\"" },
  { n: "04", tc: "0:16.0–0:19.0 (3.0s)", audio: "PAPER (CENTER)",  title: "Clock II: Statement (27% vs 22%, 16 evidence) · \"This week.\"" },
  { n: "05", tc: "0:19.0–0:22.0 (3.0s)", audio: "TICK (RIGHT)",    title: "Clock III: Team changing shape (budding) · \"This season.\"" },
  { n: "06", tc: "0:22.0–0:27.0 (5.0s)", audio: "SHRINKING CUTS",  title: "Cross-cuts pt 1 (1.5 s → 1.0 s, no captions)" },
  { n: "07", tc: "0:27.0–0:31.5 (4.5s)", audio: "FAST CUTS",       title: "Cross-cuts pt 2 (0.9 s → 0.45 s, no captions)" },
  { n: "08", tc: "0:31.5–0:36.0 (4.5s)", audio: "UNISON LOCK",     title: "Horizontal line aligns → Approve button (16 pieces of evidence)" },
  { n: "09", tc: "0:36.0–0:40.5 (4.5s)", audio: "1.8s SIL → TAP",  title: "Silence → CC0 tap → shop shutter rolls down" },
  { n: "10", tc: "0:40.5–0:44.5 (4.0s)", audio: "SILENCE",         title: "Drafted claim leaves for delivery-app outbox" },
  { n: "11", tc: "0:44.5–0:48.5 (4.0s)", audio: "SILENCE",         title: "Logo-B threads on findings only · 14 of 5,528 (Kondapur quiet)" },
  { n: "12", tc: "0:48.5–0:53.5 (5.0s)", audio: "MUSIC ENTERS",    title: "The Bargainer splits · 29 meat jobs · 24 staples jobs" },
  { n: "13", tc: "0:53.5–0:58.5 (5.0s)", audio: "WOODBLOCK",       title: "Real story mode screen 1 (Order #0206 · ₹29.80 gap)" },
  { n: "14", tc: "0:58.5–1:03.5 (5.0s)", audio: "MAIN DROP",       title: "Real story mode screen 2 (One busy buyer → two specialists)" },
  { n: "15", tc: "1:03.5–1:07.0 (3.5s)", audio: "GROOVE → FADE",   title: "Tight hold · \"It starts small.\"" },
  { n: "16", tc: "1:07.0–1:12.0 (5.0s)", audio: "→ SILENCE",       title: "\"It grows specialists when the work demands it.\" + Logo B" },
];

const MIME = { ".css": "text/css", ".woff2": "font/woff2", ".png": "image/png" };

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

async function main() {
  const { server, baseUrl } = await startStaticServer(BRAND_V2);
  const browser = await chromium.launch({
    executablePath: chromiumPath(),
    args: ["--no-sandbox", "--disable-gpu-sandbox", "--font-render-hinting=none"],
  });
  try {
    const page = await browser.newPage({ viewport: { width: 2560, height: 1860 }, deviceScaleFactor: 1 });
    const html = `<!doctype html><html><head><meta charset="utf-8">
      <link rel="stylesheet" href="${baseUrl}/tokens.css">
      <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { width: 2560px; height: 1860px; background: #0d0c0a; color: #ece7dc; font-family: "Mona Sans", sans-serif; padding: 40px 48px; }
        header { display: flex; justify-content: space-between; align-items: flex-end; padding-bottom: 24px; border-bottom: 1px solid rgba(236,231,220,0.12); margin-bottom: 28px; }
        .h-left { display: flex; align-items: center; gap: 16px; }
        .h-title { font-size: 28px; font-weight: 600; font-stretch: 112%; letter-spacing: -0.02em; }
        .h-sub { font-size: 14px; color: #8a8478; margin-top: 4px; }
        .h-right { text-align: right; font-family: "Monaspace Neon", monospace; font-size: 13px; color: #8a8478; line-height: 1.5; }
        .grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 22px 24px; }
        .card { background: #141310; border: 1px solid rgba(236,231,220,0.10); border-radius: 8px; overflow: hidden; }
        .thumb { width: 100%; aspect-ratio: 16/9; display: block; background: #000; border-bottom: 1px solid rgba(236,231,220,0.08); }
        .meta { padding: 10px 14px 12px; }
        .row1 { display: flex; justify-content: space-between; align-items: center; font-family: "Monaspace Neon", monospace; font-size: 11px; color: #8a8478; letter-spacing: 0.04em; }
        .shot-id { color: #ece7dc; font-weight: 600; }
        .audio { color: #8ef0a7; }
        .audio.sil { color: #f2ae4b; }
        .title { margin-top: 5px; font-size: 13px; color: #bdb7aa; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
      </style></head><body>
      <header>
        <div class="h-left">
          <svg width="34" height="34" viewBox="-1 -1 26 26"><path d="${LOGO_B}" fill="none" stroke="#ece7dc" stroke-width="3.8" stroke-linecap="round" stroke-linejoin="round"/><circle cx="3" cy="21" r="3" fill="#8ef0a7"/></svg>
          <div>
            <div class="h-title">Mycelium — Promo Film Storyboard v2 (72.0 s · PM Addendum 2)</div>
            <div class="h-sub">72.0 s master (2.39:1 inside 16:9) · Hero v3 spliced · 5,528 app orders, 14 wrong · No ₹4,007.28 · 2 real story-mode screens · Example data</div>
          </div>
        </div>
        <div class="h-right">
          <div>16 SHOTS · MAX 5.0 s (EXCEPT 9.5 s HERO)</div>
          <div>FOLEY CLOCKS → 1.8 s SILENCE → TAP → DEEP URBAN UNDER SPLIT</div>
        </div>
      </header>
      <div class="grid">
        ${CARDS.map((c) => `
          <div class="card">
            <img class="thumb" src="${baseUrl}/film/frames/shot-${c.n}.png">
            <div class="meta">
              <div class="row1">
                <span><span class="shot-id">SHOT ${c.n}</span> · ${c.tc}</span>
                <span class="audio ${c.audio.includes("SIL") ? "sil" : ""}">${c.audio}</span>
              </div>
              <div class="title">${c.title}</div>
            </div>
          </div>
        `).join("")}
      </div>
    </body></html>`;
    await page.setContent(html, { waitUntil: "networkidle" });
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(150);
    await page.screenshot({ path: path.join(HERE, "storyboard.png"), fullPage: false });
    console.log("Wrote brand/v2/film/storyboard.png (2560x1860)");
  } finally {
    await browser.close();
    server.close();
  }
}

main().catch((e) => { console.error(e); process.exit(1); });
