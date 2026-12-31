// Use a disposable local server. Creates a test company with one pending request.
import { chromium } from "playwright-core";
import assert from "node:assert/strict";
const base = new URL(process.argv[2] ?? "http://127.0.0.1:8765/");
assert(["127.0.0.1", "localhost"].includes(base.hostname));
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH });
const shot = async (target, name) => { if (process.env.SHOTS) await target.screenshot({ path: `${process.env.SHOTS}/${name}.png` }); };
try {
  const page = await browser.newPage({ viewport: { width: 1200, height: 980 }, reducedMotion: "reduce" });
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  page.on("response", r => { if (r.status() >= 400) errors.push(r.status() + " " + r.url()); });
  await page.goto(new URL("?view=onboard", base).href);
  await page.getByPlaceholder("Your company name").fill("Grain & Form");
  await page.locator("#ob-brief").fill("We make furniture for schools. Suppliers deliver late, so we run out of parts. We have late deliveries and unpaid invoices.");
  await page.getByText("Suggest a team").click();
  const map = page.locator(".ob-links-map");
  await map.getByText("Look at Supplier coordination first.").waitFor();
  assert.equal(await map.getByText("You said this", { exact: true }).count(), 1);
  assert.equal(await map.getByText("Worth checking", { exact: true }).count(), 2);
  await shot(map, "map");
  await page.getByText("Find where delays start, using dated records").click();
  await page.locator("#ob-log").fill("case,step,due,done\n1,A,01/02/2026,");
  await page.getByRole("button", { name: "Find where delays start" }).click();
  await page.getByText(/Line 2: write dates/).waitFor();
  await page.getByRole("button", { name: "Use invented example" }).click();
  assert.equal(await page.getByText(/Line 2: write dates/).count(), 0);
  await page.getByRole("button", { name: "Find where delays start" }).click();
  const trace = page.locator(".ob-trace");
  await trace.getByRole("heading", { name: "Start with Supplier parts" }).waitFor();
  await trace.getByText(/is late most often, but more of the final delay enters earlier/).waitFor();
  await shot(trace, "trace");
  await page.setViewportSize({ width: 390, height: 844 });
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "page scrolls sideways on a phone");
  await shot(trace, "trace-phone");
  if (process.env.AXE_PATH) {
    await page.addScriptTag({ path: process.env.AXE_PATH });
    const issues = await page.evaluate(async () => (await axe.run(".ob-page")).violations.map(v => v.id));
    assert.deepEqual(issues, []);
  }
  await trace.getByRole("button", { name: "Add a Supplier parts review" }).click();
  assert.match(await page.locator("#ob-doc").inputValue(), /"work","Supplier parts","Review the \d+ late cases/);
  await page.getByRole("button", { name: "Review import" }).click();
  await page.locator(".ob-routing").getByText("Supplier parts").waitFor();
  const creation = page.waitForResponse(r => r.url().endsWith("/api/custom/create"));
  await page.getByRole("button", { name: "Create my team" }).click();
  assert.equal((await (await creation).json()).stats.pending, 1);
  // The whole week runs in one request.
  await page.setViewportSize({ width: 1200, height: 800 });
  const calls = [];
  page.on("request", r => { if (r.url().includes("/api/sandbox")) calls.push(new URL(r.url()).pathname); });
  await page.goto(new URL("?b=umrah", base).href);
  await page.getByText("Run a week in your own copy").click();
  await page.getByText(/7 Madinah offers were turned down in a week/).waitFor({ timeout: 30000 }).catch(async e => { console.log(await page.locator("body").innerText(), calls, errors); throw e; });
  assert.deepEqual(calls, ["/api/sandbox/umrah/run-week"]);
  assert.deepEqual(errors, []);
  console.log("Cause map, bad records, trace, phone layout, review creation and the one-request week passed.");
} finally { await browser.close(); }
