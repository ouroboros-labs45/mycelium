// Use a disposable local server. Creates a test company with one pending request.
import { chromium } from "playwright-core";
import assert from "node:assert/strict";
const base = new URL(process.argv[2] ?? "http://127.0.0.1:8765/");
assert(["127.0.0.1", "localhost"].includes(base.hostname));
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH });
try {
  const page = await browser.newPage({ viewport:{width:1200,height:980}, reducedMotion:"reduce" });
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  page.on("response", r => { if (r.status() >= 400) errors.push(r.status()+" "+r.url()); });
  await page.context().grantPermissions(["clipboard-read","clipboard-write"], { origin:base.origin });
  await page.goto(base.href);
  await page.getByText("Furniture maker",{exact:true}).click();
  await page.getByText("Suggest a team").click();
  const brief = page.locator(".ob-brief");
  await brief.getByText("3 suggestions · 0 selected").waitFor();
  assert.equal(await brief.locator(".ob-counts span").count(),3);
  if (process.env.SCREENSHOT) await brief.screenshot({path:process.env.SCREENSHOT});
  await page.setViewportSize({width:390,height:844});
  await brief.getByRole("checkbox",{name:/Delivery/}).check();
  await brief.getByLabel("Team name").fill("Dispatch");
  await brief.getByLabel("Review request").fill("Check the last three shipments");
  await brief.getByPlaceholder("Optional owner note").fill("Warehouse log");
  if (process.env.AXE_PATH) {
    await page.addScriptTag({path: process.env.AXE_PATH});
    const issues = await page.evaluate(async () => (await axe.run(".ob-brief")).violations.map(v => v.id));
    assert.deepEqual(issues,[]);
  }
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  const creation = page.waitForResponse(r => r.url().endsWith("/api/custom/create"));
  await page.getByText("Create my team",{exact:true}).click();
  const company = await (await creation).json();
  assert.equal(company.stats.pending,1);
  assert.deepEqual(company.fitted.starter_examples,[]);
  assert.equal(company.blueprint.initial_requests[0].queue,"Dispatch");
  await page.locator('a[href*="view=details&c="]').first().click();
  await page.getByText(/Business brief · 1 initial request/).click();
  await page.getByText(/Owner note · Warehouse log/).first().waitFor();
  await page.getByText(/Dispatch desk/).first().waitFor();
  page.once("dialog", d => d.accept());
  await page.getByRole("button",{name:"Copy template",exact:true}).first().click();
  await page.getByText("Template copied without documents or history").waitFor();
  const link = new URL(await page.evaluate(() => navigator.clipboard.readText()));
  const template = JSON.parse(Buffer.from(link.hash.split("=")[1],"base64url").toString());
  assert.deepEqual(template.initial_requests,[]);
  assert.equal(template.business_description,"");
  assert.equal(template.document_text,"");
  await page.goto(base.href);
  await page.locator("#ob-brief").fill("We run a gallery. We have unpaid invoices.");
  await page.getByText("Suggest a team").click();
  await brief.getByRole("checkbox",{name:/Receivables/}).check();
  await page.locator("#ob-brief").fill("We run a gallery.");
  assert.equal(await brief.locator(".ob-choice").count(),0);
  await page.getByText("Suggest a team").click();
  await brief.getByText(/0 suggestions/).waitFor();
  assert.deepEqual(errors,[]);
  console.log("Brief, selection, edited work, mobile layout, dashboard, invalidation and abstention passed.");
} finally { await browser.close(); }
