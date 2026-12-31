// Use a disposable local server. Creates a test company with one pending request.
import { chromium } from "playwright-core";
import assert from "node:assert/strict";
const base = new URL(process.argv[2] ?? "http://127.0.0.1:8765/");
assert(["127.0.0.1", "localhost"].includes(base.hostname));
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH });
const shot = async (target, name) => { if (process.env.SHOTS) await target.screenshot({ path: `${process.env.SHOTS}/${name}.png` }); };
try {
  const page = await browser.newPage({ viewport: { width: 1200, height: 980 }, reducedMotion: "reduce" });
  page.setDefaultTimeout(15000);
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  page.on("response", r => { if (r.status() >= 400) errors.push(r.status() + " " + r.url()); });
  await page.goto(new URL("?view=onboard", base).href);
  await page.locator("#ob-brief").fill("We make furniture for schools. Suppliers deliver late, so we run out of parts. We have late deliveries and unpaid invoices.");
  await page.getByRole("button", { name: "Find my problems" }).click();
  await page.getByRole("heading", { name: "Look at Suppliers first" }).waitFor();
  const map = page.locator(".ob-links-map");
  assert.equal(await map.getByText("You said this", { exact: true }).count(), 1);
  assert.equal(await map.getByText("Worth checking", { exact: true }).count(), 2);
  await shot(page.locator(".ob-brief"), "map");

  // The job card leads to the check. An owner's own list works as it is, and unclear dates get a question.
  await page.getByRole("button", { name: "Have the list already? Check it now" }).first().click();
  const list = page.locator("#ob-log"), run = page.getByRole("button", { name: "Check my list" }), trace = page.locator(".ob-trace");
  await list.fill("Order no\tSupplier\tPromised\tArrived\n1\tSri Mills\t03/04/2026\t05/04/2026");
  await run.click();
  await page.getByRole("button", { name: /Day first/ }).click();
  await trace.getByRole("heading", { name: "0 of 1 on time" }).waitFor();
  await list.fill("Order no,Supplier\n1,Sri Mills");
  await run.click();
  await page.getByText(/Name one column for the promised or due date/).waitFor();
  // Unpaid bills: who owes what, who first, the words to send, and what changed since last time.
  await page.getByRole("button", { name: "Try unpaid bills" }).click();
  await trace.getByRole("heading", { name: "₹29,400 is overdue" }).waitFor();
  assert.match(await trace.locator("tbody tr").first().innerText(), /Cafe Rosa\s+₹24,000 \(2\)\s+41 days/);
  await trace.getByText("Write a reminder to Cafe Rosa").click();
  assert.match(await trace.getByLabel("Reminder to Cafe Rosa").inputValue(), /bill 201, due .+ ₹18,400\n- bill 208, due .+ ₹5,600\nTotal: ₹24,000/);
  await trace.getByText("Remember today’s total").click();
  await trace.getByText(/Remembered in this browser/).waitFor();
  const paid = (await list.inputValue()).split("\n").map(l => l.startsWith("201,") ? l + "yes" : l).join("\n");
  await list.fill(paid);
  await run.click();
  await trace.getByText(/Less is overdue.+₹29,400. Now: ₹11,000/).waitFor();
  await shot(trace, "bills");

  // A job tracker has no due dates. The order of the work, the slow stage and the stuck jobs come from the dates alone.
  await page.getByRole("button", { name: "Try a job tracker" }).click();
  await trace.getByRole("heading", { name: "Most time goes between Delivered and Paid" }).waitFor();
  await trace.getByText("3 waiting too long today").waitFor();
  assert.deepEqual(await trace.locator(".ob-flow tbody th").allInnerTexts(), ["Ordered → Parts in", "Parts in → Made", "Made → Delivered", "Delivered → Paid"]);
  await shot(trace, "tracker");

  await page.getByRole("button", { name: "Try supplier orders" }).click();
  await trace.getByRole("heading", { name: "4 of 9 on time" }).waitFor();
  assert.equal(await page.getByText(/Name one column/).count(), 0);
  assert.match(await trace.locator("tbody tr").first().innerText(), /Sri Mills\s+1 of 6\s+4 days/);
  await shot(trace, "orders");

  await page.getByRole("button", { name: "Try jobs with steps" }).click();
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
  await trace.getByRole("button", { name: "Add a Supplier parts job" }).click();
  await trace.getByRole("button", { name: "Added to your jobs" }).waitFor();
  assert.match(await page.locator("#ob-doc").inputValue(), /"work","Supplier parts","Review the \d+ late cases/);
  for (const box of await page.locator(".ob-choice input[type=checkbox]").all()) await box.uncheck();
  await page.locator("#ob-name").fill("Grain & Form");
  await page.getByRole("button", { name: "Check my records" }).click();
  await page.locator(".ob-routing").getByText("Supplier parts").waitFor();
  const creation = page.waitForResponse(r => r.url().endsWith("/api/custom/create"));
  await page.getByRole("button", { name: "Set up my team" }).click();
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
  console.log("Cause map, own spreadsheet, unpaid bills, job tracker, date question, who is late, trace, phone layout, job creation and the one-request week passed.");
} finally { await browser.close(); }
