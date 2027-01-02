// Serve the built public/ folder on 127.0.0.1 with the same rewrites as vercel.json (no /api: screens fall back to the saved run).
// Usage: node scripts/serve-public.mjs [port=5199]
import { createServer } from "node:http";
import { readFile, stat } from "node:fs/promises";
import { extname, join, normalize } from "node:path";

const root = new URL("../../public/", import.meta.url).pathname;
const port = Number(process.argv[2] ?? 5199);
const types = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".woff2": "font/woff2", ".json": "application/json", ".png": "image/png", ".mp4": "video/mp4", ".webp": "image/webp", ".jpg": "image/jpeg" };

function rewrite(p) {
  let m;
  if ((m = p.match(/^\/next\/(?:.*\/)?(assets|fonts)\/(.*)$/))) return `/${m[1]}/${m[2]}`;
  if (/^\/next\/(.*\/)?favicon\.svg$/.test(p)) return "/favicon.svg";
  if (p === "/next" || p.startsWith("/next/")) return "/index.html";
  return p === "/" ? "/index.html" : p;
}

createServer(async (req, res) => {
  const url = new URL(req.url, "http://x");
  if (url.pathname.startsWith("/api/")) { res.writeHead(404).end(); return; }
  const file = join(root, normalize(rewrite(url.pathname)));
  if (!file.startsWith(root)) { res.writeHead(403).end(); return; }
  try {
    if (!(await stat(file)).isFile()) throw new Error();
    res.writeHead(200, { "content-type": types[extname(file)] ?? "application/octet-stream" }).end(await readFile(file));
  } catch { res.writeHead(404).end(); }
}).listen(port, "127.0.0.1", () => console.log(`public/ on http://127.0.0.1:${port}`));
