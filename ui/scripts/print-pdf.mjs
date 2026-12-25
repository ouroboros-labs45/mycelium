import { chromium } from "playwright-core";
import path from "node:path";
const [src, dst] = process.argv.slice(2);
const b = await chromium.launch({ headless: true });
const p = await b.newPage();
await p.goto("file://" + path.resolve(src));
await p.pdf({ path: dst, format: "A4", margin: { top: "16mm", bottom: "16mm", left: "14mm", right: "14mm" }, printBackground: true,
  displayHeaderFooter: true, headerTemplate: "<span></span>",
  footerTemplate: `<div style="font-size:8px;width:100%;text-align:center;color:#888">${process.argv[4] || "Mycelium"} · page <span class="pageNumber"></span>/<span class="totalPages"></span></div>` });
await b.close();
