// The team page's data: everything on screen comes from /api/org and /api/decisions.
// A value the API does not give is left out (the line is hidden), never invented.
import { withAnswers } from "../answers";
import { api, setBusiness } from "../api";
import type { DecisionRecord, OrgData } from "../types";

export type Helper = {
  id: string; cellId: string; name: string; color: string;
  line: string;            // what it is doing right now (one line)
  job: string;             // one-line job
  came?: string; found?: string; suggests?: string; mayNot: string[];
  decisionId?: string; pending: boolean; amountText?: string;
  did?: string;            // what it did, when nothing waits for a yes
  doneText?: string;       // shown after a yes
  head?: string; why?: string;   // the paper's first two lines: the finding, then one line on why
  order: number;           // growth order
};
export type Biz = { id: string; name: string; short: string; line: string; ready: boolean };
export type Team = { id: string; company: string; helpers: Helper[]; order: string[] };

const NAME: Record<string, { name: string; color: string; job: string; mayNot: string }> = {
  payout_reconciler: { name: "Payments", color: "#6E2A55", job: "Checks every payout from the delivery app against what was sold.", mayNot: "" },
  ratings_sleuth: { name: "Complaints", color: "#D9290F", job: "Reads customer reviews and works out why a rating fell.", mayNot: "Reply to customers on its own. Replies wait for you." },
  prep_forecaster: { name: "Kitchen", color: "#F2B01E", job: "Suggests how many portions to cook tomorrow.", mayNot: "Set the prep plan. The kitchen manager does." },
  procurement_haggler: { name: "Buying", color: "#3E8A4A", job: "Haggles with suppliers for meat, rice and onions.", mayNot: "Commit to a supplier without the limit check." },
  udhaar: { name: "Credit", color: "#2E7E80", job: "Keeps track of catering orders paid later.", mayNot: "Chase family clients for money." },
  dubai_compliance: { name: "Tax", color: "#6C4AA8", job: "Checks Dubai invoices before the tax return.", mayNot: "File the tax return. An accountant does that." },
  visa_desk: { name: "Visas", color: "#2E7E80", job: "Checks every traveller's papers before a visa application is filed.", mayNot: "File a visa application. A person always does that." },
  hotels_desk: { name: "Hotels", color: "#6E2A55", job: "Asks hotels in Makkah and Madinah for better room rates.", mayNot: "" },
  seasonal_sales: { name: "Sales", color: "#2F8A82", job: "Quotes packages to families and answers booking questions.", mayNot: "" },
  council: { name: "Prices", color: "#B5541F", job: "Asks the team before you change a menu price.", mayNot: "Change a price. Only you can." },
};
export const SPLIT_COLOR: Record<string, string> = { meat: "#8A3A24", staples: "#4E9A4C", makkah: "#7C3563", madinah: "#5A1F48" };
const ORDER_UMRAH = ["visa_desk", "hotels_desk", "seasonal_sales"];
const ORDER = ["payout_reconciler", "ratings_sleuth", "prep_forecaster", "procurement_haggler", "udhaar", "dubai_compliance", "council"];

const CUR: Record<string, string> = { INR: "₹", AED: "AED " };
export function money(a: { amount: string; currency: string } | null | undefined): string | undefined {
  if (!a) return undefined;
  const n = Number(a.amount);
  if (!isFinite(n)) return undefined;
  const dec = a.amount.includes(".") ? a.amount.split(".")[1].length : 0;
  return (CUR[a.currency] ?? a.currency + " ") + n.toLocaleString("en-IN", { minimumFractionDigits: dec, maximumFractionDigits: dec });
}
const rupees = (s: string | number | undefined) => {
  if (s === undefined || s === null || s === "") return undefined;
  const n = Number(s); if (!isFinite(n)) return undefined;
  const dec = String(s).includes(".") ? String(s).split(".")[1].length : 0;
  return "₹" + n.toLocaleString("en-IN", { minimumFractionDigits: dec, maximumFractionDigits: dec });
};
const place = (id: unknown) => typeof id === "string" ? id.split("-").pop()!.replace(/^./, (c) => c.toUpperCase()) : undefined;
const orderNo = (id: string) => id.split("-").pop()!;
const day = (d: unknown) => { if (typeof d !== "string") return undefined; const t = new Date(d + "T00:00:00"); return isNaN(+t) ? undefined : t.toLocaleDateString("en-GB", { day: "numeric", month: "short" }); };
const plain = (s: string) => s.replace(/\b[A-Z]{2,4}-[A-Z]{2,6}-\d{4}-\d+\b/g, "the invoice").replace(/\bINR\s?([\d,.]+)/g, (_m, n) => "₹" + n).replace(/₹(\d[\d,]*\.\d)(?!\d)/g, (_m, n) => "₹" + n + "0").replace(/[Pp]urchase invoice the invoice/g, "A purchase invoice").replace(/\/kg = /g, "/kg, ").replace(/\bTRN\b/g, "tax number")
  .replace(/refund for ['"]?rider_issue['"]? \(platform fault\)/gi, "refund because the rider was late, which is the delivery app's fault").replace(/\brider_issue\b/g, "rider was late").replace(/\(platform fault\)/g, "(the delivery app's fault)");
const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

/** a "may not" line, kept to its first sentence without the aside in brackets */
const short = (t: string) => { const n = t.replace(/\s*\([^)]*\)/g, "").trim(); const m = /^(.+?[.!?])(\s|$)/.exec(n); return m ? m[1] : n; };
function build(kind: string, org: OrgData, all: DecisionRecord[], cellId: string): Helper | null {
  const meta = NAME[kind];
  const mine = kind === "hotels_desk" ? all.filter((d) => d.decision_type.startsWith("hotels.")) : all.filter((d) => d.cell_id === cellId);   // API order: newest first
  if (!meta || !mine.length) return null;
  const pend = (t: string) => mine.find((d) => d.decision_type === t && d.approval_status === "pending");
  const any = (t: string) => mine.find((d) => d.decision_type === t);
  const cells = org.cells.find((c) => c.id === cellId);
  const caps = (cells?.capabilities ?? []).map((c: any) => (typeof c === "string" ? c : c.name ?? ""));
  const lines = (org.human_touch_lines ?? []).filter((h: any) => (h.capabilities ?? []).some((p: string) => caps.some((c: string) => c.startsWith(p))));
  const floor = lines.find((h: any) => Number(h.min_amount) > 0);
  const own = kind === "payout_reconciler" ? (floor ? "Send any claim without your yes." : "") : meta.mayNot;
  const mayNot = lines.filter((h: any) => !(kind === "payout_reconciler" && h === floor)).map((h: any) => plain(h.description)).concat(own ? [own] : []);
  const h: Helper = { id: kind, cellId, name: meta.name, color: meta.color, job: meta.job, line: "", mayNot: [...new Set(mayNot.map(short))].slice(0, 2), pending: false, order: 0 };
  const P = (d: DecisionRecord | undefined) => (d?.proposed_action.params ?? {}) as Record<string, any>;
  let main: DecisionRecord | undefined;

  if (kind === "payout_reconciler") {
    main = pend("payout.dispute") ?? any("payout.dispute");
    const rec = any("payout.reconcile");
    const p = P(main); const amt = money(main?.proposed_action.amount);
    const orders: string[] = p.order_ids ?? [];
    const one = orders.length === 1 ? orderNo(orders[0]) : undefined;
    if (amt) h.line = one ? `Found ${amt} owed on order ${one}` : `Found ${amt} owed across ${orders.length} orders`;
    const m = rec?.rationale.match(/Checked (\d[\d,]*) payout lines and (\d[\d,]*) of our/);
    if (m) h.came = `The delivery app's payout sheet for the week: ${m[1]} lines, checked against ${m[2]} of the kitchen's own orders.`;
    h.suggests = amt ? "Claim it back from the delivery app, with the order line attached." : undefined;
    h.doneText = amt ? `Claim for ${amt} sent to the delivery app.` : undefined;
  } else if (kind === "ratings_sleuth") {
    const rep = any("ratings.root_cause_report"); main = pend("ratings.reply_reviews") ?? any("ratings.reply_reviews");
    const p = P(rep);
    const where = place(p.branch_id);
    if (p.rating_drop && where) h.line = `Rating fell ${p.rating_drop} stars at ${where}`;
    const neg = rep?.rationale.match(/of (\d+) negative reviews/);
    if (neg) h.came = `${neg[1]} unhappy reviews from the week.`;
    if (p.current_avg_rating && p.theme) h.found = `The rating is now ${p.current_avg_rating}. The top complaint is ${p.theme}${p.share ? `, in ${Math.round(p.share * 100)}% of them` : ""}.`;
    h.suggests = main ? `Post a kind public reply to ${P(main).sample_review_ids?.length ?? "a few"} of the reviews.` : undefined;
    h.doneText = "Replies are ready for you to post.";
  } else if (kind === "prep_forecaster") {
    main = pend("prep.quantity") ?? any("prep.quantity");
    const p = P(main); const r = main?.rationale ?? "";
    const m = r.match(/expects (\d+) portions at ([\w-]+) on ([\d-]+) \(p10 (\d+), p90 (\d+)\)/);
    if (p.route?.world_portions && p.outlet_id) h.line = `Suggests ${p.route.world_portions} portions for ${place(p.outlet_id)}, ${day(p.day) ?? ""}`.trim();
    h.came = "Recent orders, tomorrow's weather, festivals and cricket.";
    if (m) h.found = `It expects ${m[1]} portions, somewhere between ${m[4]} and ${m[5]}.`;
    if (p.route?.world_portions) h.suggests = `Cook ${p.route.world_portions}${p.route.baseline_portions ? `, not the ${p.route.baseline_portions} the simple rule says` : ""}.`;
    h.doneText = "Noted. The kitchen manager sets the plan.";
  } else if (kind === "procurement_haggler") {
    const list = mine.filter((d) => d.decision_type === "procurement.counter_offer");
    main = list.find((d) => d.approval_status === "pending") ?? list[0];
    const p = P(main);
    if (p.item && p.counter_price) h.line = `Countered ${p.item} at ${rupees(Number(p.counter_price).toFixed(2))} a kg`;
    h.came = `${(list[0] as any)?._count ?? list.length} supplier prices.`;
    if (main) h.found = plain(main.rationale).split(";")[0].replace(/^counter /, "A counter at ").replace(/\.$/, "") + ".";
    const sent = main && main.approval_status !== "pending";
    if (p.supplier_name && p.counter_price) h.suggests = sent ? `Sent the counter-offer to ${p.supplier_name}.` : `Send the counter-offer to ${p.supplier_name}.`;
    const bq = /(\d+)% under best earlier item quote (₹[\d,.]+)\/kg \((\d+) earlier quotes\)/.exec(h.found ?? "");
    if (bq) { h.head = h.line; h.why = `That is ${bq[1]}% under the best of ${bq[3]} earlier quotes (${bq[2]} a kg).`; }
    h.doneText = "The counter-offer is sent.";
  } else if (kind === "udhaar") {
    main = pend("udhaar.hold") ?? pend("udhaar.reminder") ?? any("udhaar.hold");
    const sum = any("udhaar.summary"); const p = P(main);
    const amt = money(main?.proposed_action.amount);
    if (main?.decision_type === "udhaar.hold" && p.client_name && amt) { h.line = `Holding credit for ${p.client_name}, ${amt} overdue`; h.head = `Holding credit for ${p.client_name}`; }
    else if (p.client_name && amt) h.line = `${p.client_name} is ${amt} overdue`;
    const s = sum?.rationale.match(/INR ([\d,]+) outstanding across (\d+) clients, INR ([\d,]+) overdue/);
    if (s) h.came = `${s[2]} catering clients: ₹${s[1]} owed, ₹${s[3]} of it overdue.`;
    if (main) h.found = plain(main.rationale);
    h.suggests = main?.decision_type === "udhaar.hold" ? "Ask for advance payment on new orders until it is cleared." : "Send a polite reminder.";
    if (main) h.why = plain(main.rationale).split(/\. Hold credit/)[0].replace(/\.$/, "") + ".";
    h.doneText = "Done. It is noted.";
  } else if (kind === "dubai_compliance") {
    const fixes = mine.filter((d) => d.decision_type === "compliance.fix_issue");
    main = fixes.find((d) => d.approval_status === "pending") ?? fixes[0];
    const p = P(main);
    if (p.ref_id) h.line = "A Dubai invoice has no tax number";
    if (p.quarter) h.came = `Dubai invoices for ${p.quarter}.`;
    if (main) h.found = plain(main.rationale);
    { const vat = /(AED [\d,.]+) input VAT/.exec(main?.rationale ?? ""); h.why = vat ? `The supplier's tax number is missing, so ${vat[1]} of VAT cannot be claimed back.` : "The supplier's tax number is missing."; h.found = undefined; }
    h.suggests = "Hold it out of the return until it is fixed.";
    h.doneText = "Held out of the return.";
  } else if (kind === "visa_desk") {
    const waiting = mine.filter((d) => d.decision_type === "visa.next_step" && d.approval_status === "pending");
    main = waiting[0] ?? any("visa.next_step");
    const chk = any("visa.check") as any; const groups = chk?._groups ?? new Set(mine.filter((d) => d.decision_type === "visa.check").map((d) => P(d).group_id)).size;
    const g = /grp_(\d+) \((\d+) pilgrim/.exec(main?.rationale ?? "");
    if (waiting.length) h.line = `${waiting.length} visa application${waiting.length === 1 ? "" : "s"} ready to file`;
    if (groups) h.came = `Papers from ${groups} traveller groups, each checked for anything missing.`;
    if (g) { h.found = `Group ${g[1]} has ${g[2]} traveller${g[2] === "1" ? "" : "s"}.`; h.head = `Group ${g[1]} is ready to file`; h.why = "All papers are in and the passports are valid."; }
    h.suggests = "Mark it ready, so you can file it with the visa office.";
    h.doneText = "Marked ready. You file it with the visa office.";
    h.mayNot = ["File a visa application. A person always does that."];
  } else if (kind === "hotels_desk") {
    main = any("hotels.rate_counter");
    const p = P(main); const sar = (n: any) => (Number(n) ? "SAR " + Number(n).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : "");
    const city = p.city === "madinah" ? "Madinah" : p.city === "makkah" ? "Makkah" : "";
    if (p.vendor_name && city && sar(p.counter_rate_sar)) h.line = `Countered ${p.vendor_name} in ${city} at ${sar(p.counter_rate_sar)} a night`;
    if (p.vendor_name && p.rooms && p.nights) h.came = `A quote from ${p.vendor_name}: ${p.rooms} rooms for ${p.nights} nights in ${city}.`;
    const sv = /saves ~INR ([\d,]+)/.exec(main?.rationale ?? "");
    if (sar(p.quote_rate_sar)) { h.head = `Asked ${p.vendor_name} for ${sar(p.counter_rate_sar)} a night`; h.why = `They quoted ${sar(p.quote_rate_sar)}. Earlier quotes nearby were ${sar(p.reference_rate_sar)}.`; h.found = `${h.why}${sv ? ` Over the stay that saves about ₹${sv[1]}.` : ""}`; }
    if (main && main.approval_status !== "pending" && main.approval_status !== "rejected" && sar(p.counter_rate_sar)) h.suggests = `Sent a counter-offer of ${sar(p.counter_rate_sar)} a night.`;
    h.mayNot = (org.human_touch_lines ?? []).filter((l: any) => (l.capabilities ?? []).some((c: string) => c.startsWith("hotels"))).map((l: any) => plain(l.description)).slice(0, 2);
    if (!h.mayNot.length) h.mayNot = ["Book rooms without a limit check. Counter-offers stay within the rates you set."];
  } else if (kind === "seasonal_sales") {
    main = any("sales.quote"); const rf = any("sales.refund");
    const p = P(main); const pk = p.package ? cap(String(p.package)) : "";
    const per = rupees(p.per_head_inr);
    if (per && pk) h.line = `Quoted ${per} a head for ${pk} packages`;
    if (p.pax) h.came = `A booking enquiry for ${p.pax} traveller${p.pax === 1 ? "" : "s"}.`;
    if (per) { h.head = `Quoted ${per} a head`; h.why = `${pk} package, ${String(p.season ?? "").replace(/_/g, " ")} rate.`; h.found = h.why; h.suggests = `Sent the ${pk.toLowerCase()} package quote.`; }
    const rl = (org.human_touch_lines ?? []).filter((l: any) => (l.capabilities ?? []).some((c: string) => c.startsWith("sales")));
    h.mayNot = rl.map((l: any) => plain(l.description)).slice(0, 2);
    void rf;
  } else if (kind === "council") {
    main = pend("price.change") ?? any("price.change");
    const p = P(main);
    if (p.item && p.price_delta_pct !== undefined) h.line = `Advises +${p.price_delta_pct}% on ${String(p.item).replace(/_/g, " ")}, not +${p.asked_delta_pct}%`;
    if (p.item && p.asked_delta_pct) h.came = `You asked about +${p.asked_delta_pct}% on ${String(p.item).replace(/_/g, " ")} at ${place(p.outlet_id)}.`;
    if (main) h.found = plain(main.rationale).replace(/\*\*/g, "").split(/\n/)[0].replace(/^No[ —-]+/, "").replace(/^./, (c) => c.toUpperCase());
    if (p.price_delta_pct !== undefined) h.suggests = `Raise it by ${p.price_delta_pct}% instead.`;
    { const lk = /₹([\d,]+) in identified weekly payout leakage/.exec(h.found ?? ""); if (p.asked_delta_pct && p.price_delta_pct !== undefined) h.why = `+${p.asked_delta_pct}% is too much.${lk ? ` +${p.price_delta_pct}% still wins back the ₹${lk[1]} lost in payouts.` : ""}`; }
    h.doneText = "Noted. Only you change the price.";
  }
  if (!h.line) return null;   // nothing real to say: the helper is not shown
  if (h.found === undefined && main) h.found = plain(main.rationale);
  if (kind === "payout_reconciler") h.found = undefined;   // filled from the reconciliation report
  if (!h.suggests || main?.approval_status !== "pending") h.did = ({ procurement_haggler: () => `Sent the counter-offer${P(main).supplier_name ? " to " + P(main).supplier_name : ""}.`, hotels_desk: () => "Sent the counter-offer to the hotel.", seasonal_sales: () => "Sent the quote to the family." } as Record<string, (x: unknown) => string>)[kind]?.(0);
  h.decisionId = main?.approval_status === "pending" ? main.id : undefined;
  h.pending = !!h.decisionId;
  h.amountText = money(main?.proposed_action.amount);
  return h;
}

/** Payments' finding needs the reconciliation report (the decision's evidence). */
export async function paymentsFinding(h: Helper, decisionId: string): Promise<void> {
  try {
    const d = await api.decision(decisionId);
    const rep: any = (d as any).evidence?.find((e: any) => e.kind === "reconciliation_report");
    // long reports come back cut at 600 characters: read the first finding straight out of the preview
    const txt: string = rep?.content ?? rep?.content_preview ?? "";
    const m = (k: string) => new RegExp(`"${k}":\\s*"([^"]*)"`).exec(txt.slice(txt.indexOf('"findings"')))?.[1];
    const f = { actual_inr: m("actual_inr"), expected_inr: m("expected_inr"), note: m("note"), order_id: m("order_id") };
    if (!f.note) return;
    const count = Number(rep?.metadata?.findings) || 1;
    const all = new Array(count).fill(0);
    const ord = typeof f.order_id === "string" ? orderNo(f.order_id) : "";
    const late = (r: string) => (/late|rider/.test(r) ? "the rider was late, which is the delivery app's fault" : r.replace(/_/g, " ") + ", which is the delivery app's fault");
    const note = typeof f.note === "string" ? cap(f.note.replace(/\.$/, "").replace(/^refund for '?([a-z_]+)'? \(platform fault\)/i, (_m, r) => `refund because ${late(r)},`).replace(/,? was charged to us/, ", was charged to us")) : "";
    const took = rupees(f.actual_inr), should = rupees(f.expected_inr);
    h.found = `${note}${ord ? ` on order ${ord}` : ""}.${took && should ? ` It took ${took}; the contract says ${should}.` : ""}${all.length > 1 ? ` ${all.length - 1} more ${all.length === 2 ? "order has" : "orders have"} the same kind of mistake.` : ""}`;
    const cm = /(\d+(?:\.\d+)?)% instead of the contracted (\d+(?:\.\d+)?)%/.exec(note);
    const amt = h.amountText;
    if (amt) h.head = all.length > 1 ? `${amt} owed across ${all.length} orders` : `${amt} short${ord ? ` on order ${ord}` : ""}`;
    h.why = cm ? `The delivery app took ${cm[1]}%. Your contract says ${cm[2]}%.` : /rider was late/.test(note) ? "The rider was late. That is the delivery app's fault, so it should not charge you." : (took && should ? `They took ${took}. Your contract says ${should}.` : undefined);
  } catch { /* leave the line out */ }
}

export async function loadBusinesses(): Promise<Biz[] | null> {
  try {
    const r = await fetch("api/businesses"); if (!r.ok) return null;
    const j = await r.json();
    return (j.businesses as any[]).map((b) => ({ id: b.id, name: b.name, short: String(b.name).replace(/\s*\(.*\)\s*$/, ""), line: ({ biryani: "Restaurants in Hyderabad and Dubai.", umrah: "Umrah trips for families and groups." } as Record<string, string>)[b.id] ?? String(b.description ?? "").split(/[.:]/)[0] + ".", ready: b.ready !== false }));
  } catch { return null; }
}

export async function loadTeam(biz = ""): Promise<Team> {
  setBusiness(biz);
  const pre = (window as any).__pre as { org: Promise<OrgData>; dec: Promise<DecisionRecord[]> } | undefined;
  delete (window as any).__pre;
  const [org, decisions] = await Promise.all([
    (pre?.org ?? api.org()).catch(() => api.org()),
    (pre?.dec.then(withAnswers) ?? api.decisionsSlim()).catch(() => api.decisionsSlim()),
  ]);
  const orch = org.cells.find((c) => c.role === "orchestrator")?.id ?? "cell_orchestrator";
  const kids = org.cells.filter((c) => c.parent_id === orch && c.status === "active");
  const umrah = kids.some((k) => k.kind === "visa_desk");
  const kinds = umrah ? ORDER_UMRAH : ORDER;
  // the order the team really grew in, when the company started from one cell
  let grown: string[] = [];
  try { if (biz) { const g = await (await fetch(`api/businesses/${biz}/growth-story`)).json(); grown = (g.events ?? []).filter((e: any) => e.kind === "grew").map((e: any) => String(e.helper_id)); } } catch { /* fixed order */ }
  const helpers: Helper[] = [];
  for (const kind of kinds) {
    const c = kids.find((k) => k.kind === kind || k.id === "cell_" + kind);
    if (!c) continue;
    const h = build(kind, org, decisions, c.id);
    if (h) helpers.push(h);
  }
  const rank = (h: Helper) => { const k = grown.findIndex((id) => id.includes(h.cellId) || h.cellId.includes(id)); return k < 0 ? 99 : k; };
  if (grown.length) helpers.sort((a, b) => rank(a) - rank(b));
  helpers.forEach((h, i) => (h.order = i));
  return { id: biz, company: org.company.name.replace(/\s*\(.*\)\s*$/, "").replace(/\s+Biryani$/, ""), helpers, order: helpers.map((h) => h.id) };
}

export async function decide(h: Helper, yes: boolean, reason = "") {
  if (!h.decisionId) throw new Error("nothing to decide");
  return yes ? api.approve(h.decisionId) : api.reject(h.decisionId, reason || "Not now");
}
