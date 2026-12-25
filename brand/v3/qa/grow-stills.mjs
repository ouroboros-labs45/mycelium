// Still moments of the grow screen at 1440 and 390 (served from ui/dist via vite preview).
import { createRequire } from "node:module"; import { readdirSync, existsSync, mkdirSync } from "node:fs";
import { homedir } from "node:os"; import path from "node:path"; import { spawn } from "node:child_process";
const require = createRequire(path.resolve("ui/node_modules/x.js"));
const { chromium } = require("playwright-core");
const root = path.join(homedir(), ".cache/ms-playwright"); let exe;
for (const d of readdirSync(root).filter((x) => x.startsWith("chromium-")).sort().reverse())
  for (const c of ["chrome-linux/chrome", "chrome-linux64/chrome"]) if (!exe && existsSync(path.join(root, d, c))) exe = path.join(root, d, c);
const out = process.argv[2] ?? "out/brand/grow-v1"; mkdirSync(out, { recursive: true });
const srv = spawn("npx", ["vite", "preview", "--port", "8799", "--host", "127.0.0.1", "--strictPort"], { cwd: "ui", stdio: "ignore" });
await new Promise((r) => setTimeout(r, 2500));
const b = await chromium.launch({ executablePath: exe, args: ["--no-sandbox"] });
let fail = 0;
for (const [w, h] of [[1440, 900], [390, 844]]) {
  const ctx = await b.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: w < 500 ? 2 : 1 });
  for (const s of ["offer", "split", "same"]) {
    const p = await ctx.newPage(); const errs = [];
    p.on("pageerror", (e) => errs.push(String(e))); p.on("console", (m) => m.type() === "error" && errs.push(m.text()));
    await p.goto(`http://127.0.0.1:8799/?view=grow&still=${s}`, { waitUntil: "networkidle" }); await p.waitForTimeout(800);
    const r = await p.evaluate(() => ({ sx: document.documentElement.scrollWidth - innerWidth, t: document.body.innerText }));
    const bad = /zomato|swiggy|cell|partition|token|fission|gain_per_cost/i.exec(r.t.split("See the records")[0]) ?? /SUGGEST/.exec(r.t.split("See the records")[0]);
    const ok = r.sx <= 1 && !bad && !errs.length; if (!ok) fail++;
    console.log(ok ? "PASS" : "FAIL", w, s, r.sx, bad?.[0] ?? "", errs.slice(0, 1).join(""));
    await p.screenshot({ path: `${out}/${w}-${s}.png`, fullPage: true }); await p.close();
  }
}
await b.close(); srv.kill(); console.log(fail, "failed");
