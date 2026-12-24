// Re-shoot a story-mode tile as a phone screenshot. Usage: node shoot_tile.mjs <url> <tileN> <out.png>
import { createRequire } from "node:module"; import { readdirSync, existsSync } from "node:fs"; import { homedir } from "node:os"; import path from "node:path";
const require = createRequire(path.resolve("ui/node_modules/x.js"));
const { chromium } = require("playwright-core");
const root = path.join(homedir(), ".cache/ms-playwright"); let exe;
for (const d of readdirSync(root).filter((x) => x.startsWith("chromium-")).sort().reverse())
  for (const s of ["chrome-linux/chrome", "chrome-linux-arm64/chrome"]) if (!exe && existsSync(path.join(root, d, s))) exe = path.join(root, d, s);
const [url, n, out] = process.argv.slice(2);
const b = await chromium.launch({ executablePath: exe, args: ["--no-sandbox"] });
const p = await (await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 })).newPage();
await p.goto(url, { waitUntil: "networkidle" }); await p.waitForTimeout(800);
const el = p.locator(`section[data-tile="${n}"]`); await el.scrollIntoViewIfNeeded(); await p.waitForTimeout(400);
await el.screenshot({ path: out }); console.log(out, await el.boundingBox()); await b.close();
