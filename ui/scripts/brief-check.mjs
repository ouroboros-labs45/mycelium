// The owner's whole first visit, on a phone. Use a disposable local server: it creates test companies.
import { chromium } from "playwright-core";
import assert from "node:assert/strict";
const base = new URL(process.argv[2] ?? "http://127.0.0.1:8765/");
assert(["127.0.0.1", "localhost"].includes(base.hostname));
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH });
const shot = async (page, name) => { if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/${name}.png`, fullPage: true }); };
try {
  const page = await browser.newPage({ viewport:{width:390,height:844}, reducedMotion:"reduce" });
  page.setDefaultTimeout(15000);
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  page.on("response", r => { if (r.status() >= 400) errors.push(r.status()+" "+r.url()); });
  await page.context().grantPermissions(["clipboard-read","clipboard-write"], { origin:base.origin });
  const axe = async scope => {
    if (!process.env.AXE_PATH) return;
    if (!await page.evaluate(() => "axe" in window)) await page.addScriptTag({path: process.env.AXE_PATH});
    const issues = await page.evaluate(async s => (await axe.run(s)).violations.map(v => v.id + " " + v.nodes.map(n => n.html.slice(0,90)).join(" | ")), scope);
    assert.deepEqual(issues, []);
  };
  const fits = async () => assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "page is wider than the phone");
  const brief = page.locator(".ob-brief"), ask = page.locator("#ob-brief"), find = page.getByRole("button", {name:"Find my problems"});

  // 1. The start page asks one thing.
  await page.goto(base.href);
  await find.waitFor();
  const visible = await page.evaluate(() => [...document.querySelectorAll("input,textarea,select")].filter(e => e.checkVisibility()).length);
  assert.equal(visible, 1, "one question on the first screen");
  const height = await page.evaluate(() => document.documentElement.scrollHeight / innerHeight);
  assert(height < 1.4, `start page is ${height.toFixed(1)} screens`);
  await axe(".ob-page"); await fits(); await shot(page, "1-start");

  // 2. Plain words in, three problems and one chain out.
  await ask.fill("I run a bakery with 6 staff. My flour supplier is always late so we run out of bread flour, and cafes pay me late. The oven keeps tripping and it is a nightmare.");
  await find.click();
  await brief.getByRole("heading", {name:"Look at Suppliers first"}).waitFor();
  assert.deepEqual(await brief.locator(".ob-choice strong").allInnerTexts(), ["Suppliers","Stock","Getting paid"]);
  assert.deepEqual(await brief.locator("blockquote").allInnerTexts(), ["“My flour supplier is always late”","“we run out of bread flour”","“cafes pay me late”"]);
  await axe(".ob-page"); await fits(); await shot(page, "2-problems");

  // 3. What it did not understand is shown, and one tap keeps the owner's own words.
  await brief.getByText("We don’t know which team this needs.").waitFor();
  await brief.getByRole("button", {name:"Add it as I wrote it"}).click();
  assert.equal(await brief.locator(".ob-choice").count(), 4);
  await brief.getByRole("checkbox", {name:"Needs a look"}).uncheck();
  await brief.getByRole("checkbox", {name:"Getting paid"}).uncheck();

  // 4. Every suggestion can be reworded.
  await brief.getByText("Change this").first().click();
  await brief.getByLabel("Team name").first().fill("Flour run");
  await brief.getByLabel("First job").first().fill("Call the mill about Tuesday");
  await brief.getByPlaceholder("Optional note").first().fill("Order book by the till");
  await page.locator("#ob-name").fill("Morning Loaf");
  const creation = page.waitForResponse(r => r.url().endsWith("/api/custom/create"));
  await page.getByRole("button", {name:"Set up my 2 teams"}).click();
  const company = await (await creation).json();
  assert.equal(company.stats.pending, 2);
  assert.deepEqual(company.fitted.starter_examples, []);
  assert.deepEqual(company.blueprint.initial_requests.map(r => r.queue), ["Flour run","Stock"]);
  await page.getByRole("heading", {name:"Morning Loaf is ready"}).waitFor();
  await axe(".ob-page"); await fits(); await shot(page, "3-ready");

  // 5. The dashboard shows the same jobs, same order, no internal names.
  await page.getByRole("link", {name:/Decide now/}).click();
  await page.getByRole("heading", {name:"Needs you now (2)"}).waitFor();
  assert.deepEqual(await page.locator(".needs-cap").allInnerTexts(), ["Flour run","Stock"]);
  assert(!/owner_defined_work|work\.review|Review a request/.test(await page.locator("body").innerText()));
  await page.getByText("What you told us and how to tell it is getting better").click();
  await page.getByText("Your note: Order book by the till").waitFor();
  await fits(); await shot(page, "4-decide");
  await page.locator(".needs-row").first().getByRole("button", {name:"Approve"}).click();
  await page.getByRole("heading", {name:"Needs you now (1)"}).waitFor();
  // An approved job becomes something to do, with a place for what was found. It survives a reload.
  const todo = page.getByRole("region", {name:"Jobs you approved"});
  await todo.getByRole("heading", {name:"To do (1)"}).waitFor();
  await todo.getByRole("button", {name:"Mark done"}).click();
  await todo.getByLabel(/What did you find/).fill("Late 5 times out of 6");
  await todo.getByRole("button", {name:"Save"}).click();
  await page.reload();
  await todo.getByRole("heading", {name:"All done"}).waitFor();
  await todo.getByText("Late 5 times out of 6").waitFor();
  await fits(); await shot(page, "5-done");
  page.once("dialog", d => d.accept());
  await page.getByRole("button",{name:"Copy template",exact:true}).first().click();
  await page.getByText("Template copied without documents or history").waitFor();
  const link = new URL(await page.evaluate(() => navigator.clipboard.readText()));
  const template = JSON.parse(Buffer.from(link.hash.split("=")[1],"base64url").toString());
  assert.deepEqual([template.initial_requests, template.business_description, template.document_text], [[], "", ""]);

  // 6. Editing the text throws old suggestions away. Good news raises nothing. Examples run in one tap.
  await page.goto(base.href);
  await ask.fill("We run a gallery. We have unpaid invoices.");
  await find.click();
  await brief.getByRole("checkbox",{name:"Getting paid"}).waitFor();
  await ask.fill("We run a gallery. Our suppliers are never late.");
  assert.equal(await brief.locator(".ob-choice").count(), 0);
  await find.click();
  await brief.getByRole("heading", {name:"No problem found yet"}).waitFor();
  await brief.getByRole("button", {name:/Add it yourself/}).click();
  await brief.getByLabel("Team name").fill("Framing");
  await brief.getByLabel("First job").fill("Count frames");
  for (const [name, first] of [["Bakery","Suppliers"],["Salon","Bookings"],["Furniture maker","Suppliers"],["Repair shop","Stock"]]) {
    await page.goto(base.href);
    await page.getByRole("button", {name, exact:true}).click();
    await brief.locator(".ob-choice strong").first().waitFor();
    assert.equal(await brief.locator(".ob-choice strong").first().innerText(), first, name);
    assert((await brief.locator(".ob-choice").count()) >= 3, name);
  }
  assert.deepEqual(errors,[]);
  console.log("One-question start, plain words, unknown problem, rewording, setup, dashboard, template and examples passed.");
} finally { await browser.close(); }
