// After `vite build`: server-render the front page into dist/index.html, link its CSS in <head>,
// and preload only what the first screen needs (two small font subsets and the page's script).
import { build } from "vite";
import { readFileSync, writeFileSync, rmSync } from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

const ui = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const dist = path.join(ui, "dist"), tmp = path.join(ui, ".ssr");
await build({ root: ui, logLevel: "warn", build: { ssr: "src/front/ssr.tsx", outDir: tmp, emptyOutDir: true } });
const { render } = await import(pathToFileURL(path.join(tmp, "ssr.js")).href);
const html = render();
rmSync(tmp, { recursive: true, force: true });

const man = JSON.parse(readFileSync(path.join(dist, ".vite/manifest.json"), "utf8"));
const fp = man["src/front/FrontPage.tsx"];
if (!fp) throw new Error("FrontPage chunk missing from manifest");
const css = fp.css ?? [];
const fonts = Object.values(man).map((e) => e.file).filter((f) => /archivo-(latin-front|rupee)-.*\.woff2$/.test(f));
const head = [
  ...css.map((f) => `<link rel="stylesheet" href="./${f}" data-front>`),
  // the front page's CSS has global rules (.row, h1, .w...): drop it before first paint on the app views
  `<script>(function(){var q=new URLSearchParams(location.search);if(["details","hood","story"].indexOf(q.get("view")||"")>=0||q.has("tab")||q.has("mock")||q.has("replay"))document.querySelectorAll("link[data-front]").forEach(function(l){l.remove()})})()</script>`,
  ...fonts.map((f) => `<link rel="preload" as="font" type="font/woff2" href="./${f}" crossorigin>`),
  `<link rel="modulepreload" href="./${fp.file}">`,
].join("\n    ");
let page = readFileSync(path.join(dist, "index.html"), "utf8");
if (!page.includes('<div id="root"></div>')) throw new Error("index.html root not found");
page = page.replace("</head>", `    ${head}\n  </head>`).replace('<div id="root"></div>', `<div id="root">${html}</div>`);
writeFileSync(path.join(dist, "index.html"), page);
console.log(`prerendered front page: ${html.length} chars, ${css.length} css, ${fonts.length} fonts preloaded`);
