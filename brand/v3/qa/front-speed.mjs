// First-visit load timing of the front page on a throttled link (150 ms delay, 1.6 Mbps), 1440 and 390.
// usage: node brand/v3/qa/front-speed.mjs http://127.0.0.1:8793 [runs]
import { createRequire } from "node:module"; import { readdirSync, existsSync, copyFileSync, rmSync } from "node:fs";
import { homedir } from "node:os"; import path from "node:path"; import { spawn } from "node:child_process";
const require = createRequire(path.resolve("ui/node_modules/x.js"));
const { chromium } = require("playwright-core");
const root = path.join(homedir(), ".cache/ms-playwright"); let exe;
for (const d of readdirSync(root).filter((x) => x.startsWith("chromium-")).sort().reverse())
  for (const s of ["chrome-linux/chrome", "chrome-linux-arm64/chrome"]) if (!exe && existsSync(path.join(root, d, s))) exe = path.join(root, d, s);
const base = process.argv[2] ?? "http://127.0.0.1:8793", runs = +(process.argv[3] ?? 3), PORT = new URL(base).port;
const PY = "/home/herd/work/.wt/mycelium/mycelium-v0-interfaces-sign-off-8/.venv/bin/python";
for (const s of ["", "-wal", "-shm"]) rmSync(`.qa/speed.db${s}`, { force: true });
copyFileSync(".qa/seed.db", ".qa/speed.db");
const srv = spawn("nice", [PY, "-m", "mycelium.api.run"], { cwd: "backend", stdio: "ignore",
  env: { ...process.env, MYCELIUM_PORT: PORT, MYCELIUM_DB: path.resolve(".qa/speed.db"), MYCELIUM_UI_DIST: path.resolve("ui/dist") } });
for (let i = 0; i < 120; i++) { try { if ((await fetch(base + "/api/health")).ok) break; } catch {} await new Promise((r) => setTimeout(r, 250)); }
const b = await chromium.launch({ executablePath: exe, args: ["--no-sandbox"] });
const H = "A full back office";
for (const [w, h] of [[1440, 900], [390, 844]]) {
  const rows = [];
  for (let k = 0; k < runs; k++) {
    const ctx = await b.newContext({ viewport: { width: w, height: h } });
    const p = await ctx.newPage(); const cdp = await ctx.newCDPSession(p);
    await cdp.send("Network.enable"); await cdp.send("Network.setCacheDisabled", { cacheDisabled: true });
    await cdp.send("Network.emulateNetworkConditions", { offline: false, latency: 150, downloadThroughput: 1.6e6 / 8, uploadThroughput: 0.75e6 / 8 });
    let reqs = 0, api = 0, last = 0, bytes = 0; const t0 = Date.now(); const big = [];
    cdp.on("Network.loadingFinished", (e) => { bytes += e.encodedDataLength; });
    p.on("requestfinished", async (r) => { reqs++; if (r.url().includes("/api/")) api++; last = Date.now() - t0;
      if (k === 0 && w === 1440) { const z = (await r.sizes().catch(() => null))?.responseBodySize ?? 0; big.push([z, r.url().replace(base, "")]); } });
    await p.addInitScript((H) => {
      const m = (window.__m = { cls: 0 }); const t = () => Math.round(performance.now());
      new PerformanceObserver((l) => l.getEntries().forEach((e) => { if (!e.hadRecentInput) m.cls += e.value; })).observe({ type: "layout-shift", buffered: true });
      const tick = () => {
        const hh = document.getElementById("h"), bill = document.querySelector("#b .big"), y = document.getElementById("y");
        if (!m.head && hh && hh.textContent.includes(H) && hh.getBoundingClientRect().height > 0) m.head = t();
        if (!m.bill && bill && bill.textContent.trim() && bill.getBoundingClientRect().height > 0) m.bill = t();
        if (!m.btn && y && !y.hidden && document.documentElement.dataset.ready === "1") m.btn = t();
        if (!m.font && document.fonts.check("880 40px Arch") && document.fonts.status === "loaded") m.font = t();
        if (!(m.head && m.bill && m.btn)) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    }, H);
    await p.goto(base + (process.env.QA_PATH ?? "/?view=classic"), { waitUntil: "commit" });
    await p.waitForFunction(() => window.__m.head && window.__m.bill && window.__m.btn, null, { timeout: 60000 }).catch(() => {});
    await p.waitForLoadState("networkidle", { timeout: 60000 }).catch(() => {});
    const m = await p.evaluate(() => window.__m);
    const fcp = await p.evaluate(() => Math.round(performance.getEntriesByName("first-contentful-paint")[0]?.startTime ?? -1));
    rows.push({ fcp, head: m.head, bill: m.bill, btn: m.btn, reqs, api, idle: last, kb: Math.round(bytes / 1024), cls: +m.cls.toFixed(3) });
    if (big.length && process.env.SIZES) console.log(big.sort((a, b) => b[0] - a[0]).slice(0, 12).map(([z, u]) => `${Math.round(z / 1024)}KB ${u.slice(0, 90)}`).join("\n"));
    await ctx.close();
  }
  const med = (k) => rows.map((r) => r[k] ?? 99999).sort((a, b) => a - b)[rows.length >> 1];
  console.log(`${w}px median of ${runs}: first paint ${med("fcp")} ms · headline ${med("head")} ms · bill ${med("bill")} ms · buttons ${med("btn")} ms · all done ${med("idle")} ms · ${med("reqs")} requests (${med("api")} API), ${med("kb")} KB · layout shift ${med("cls")}`);
}
await b.close(); srv.kill();
