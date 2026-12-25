// The team page's data: everything on screen comes from /api/org and /api/decisions.
// A value the API does not give is left out (the line is hidden), never invented.
import { api } from "../api";
import type { DecisionRecord, OrgData } from "../types";

export type Helper = {
  id: string; cellId: string; name: string; color: string;
  line: string;            // what it is doing right now (one line)
  job: string;             // one-line job
  came?: string; found?: string; suggests?: string; mayNot: string[];
  decisionId?: string; pending: boolean; amountText?: string;
  doneText?: string;       // shown after a yes
};
export type Team = { company: string; helpers: Helper[] };

const NAME: Record<string, { name: string; color: string; job: string; mayNot: string }> = {
  payout_reconciler: { name: "Payments", color: "#D9290F", job: "Checks every payout from the delivery app against what was sold.", mayNot: "" },
  ratings_sleuth: { name: "Reviews", color: "#E8701A", job: "Reads customer reviews and works out why a rating fell.", mayNot: "Reply to customers on its own. Replies wait for you." },
  prep_forecaster: { name: "Kitchen", color: "#F2B01E", job: "Suggests how many portions to cook tomorrow.", mayNot: "Set the prep plan. The kitchen manager does." },
  procurement_haggler: { name: "Buying", color: "#9C2A62", job: "Haggles with suppliers for meat, rice and onions.", mayNot: "Commit to a supplier without the limit check." },
  udhaar: { name: "Credit", color: "#2E6B6B", job: "Keeps track of catering orders paid later.", mayNot: "Chase family clients for money." },
  dubai_compliance: { name: "Tax", color: "#B5451B", job: "Checks Dubai invoices before the tax return.", mayNot: "File the tax return. An accountant does that." },
  council: { name: "Prices", color: "#7A1B3E", job: "Asks the team before you change a menu price.", mayNot: "Change a price. Only you can." },
};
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
const plain = (s: string) => s.replace(/\bINR\s?([\d,.]+)/g, (_m, n) => "₹" + n)
  .replace(/refund for ['"]?rider_issue['"]? \(platform fault\)/gi, "refund because the rider was late, which is the delivery app's fault").replace(/\brider_issue\b/g, "rider was late").replace(/\(platform fault\)/g, "(the delivery app's fault)");
const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

function build(kind: string, org: OrgData, all: DecisionRecord[], cellId: string): Helper | null {
  const meta = NAME[kind];
  const mine = all.filter((d) => d.cell_id === cellId);   // API order: newest first
  if (!meta || !mine.length) return null;
  const pend = (t: string) => mine.find((d) => d.decision_type === t && d.approval_status === "pending");
  const any = (t: string) => mine.find((d) => d.decision_type === t);
  const cells = org.cells.find((c) => c.id === cellId);
  const caps = (cells?.capabilities ?? []).map((c: any) => (typeof c === "string" ? c : c.name ?? ""));
  const lines = (org.human_touch_lines ?? []).filter((h: any) => (h.capabilities ?? []).some((p: string) => caps.some((c: string) => c.startsWith(p))));
  const floor = lines.find((h: any) => Number(h.min_amount) > 0);
  const own = kind === "payout_reconciler" ? (floor ? `Send a claim of ${rupees(floor.min_amount as string | number)} or more without your yes.` : "") : meta.mayNot;
  const mayNot = lines.filter((h: any) => !(kind === "payout_reconciler" && h === floor)).map((h: any) => plain(h.description)).concat(own ? [own] : []);
  const h: Helper = { id: kind, cellId, name: meta.name, color: meta.color, job: meta.job, line: "", mayNot: [...new Set(mayNot)].slice(0, 2), pending: false };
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
    h.suggests = amt ? `Send a claim to the delivery app for ${amt}, with the order line attached.` : undefined;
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
    if (p.item && p.counter_price) h.line = `Countered ${p.item} at ${rupees(p.counter_price)} a kg`;
    h.came = `${list.length} supplier prices.`;
    if (main) h.found = plain(main.rationale).split(";")[0].replace(/^counter /, "A counter at ").replace(/\.$/, "") + ".";
    if (p.supplier_name && p.counter_price) h.suggests = `Send the counter-offer to ${p.supplier_name}.`;
    h.doneText = "The counter-offer is sent.";
  } else if (kind === "udhaar") {
    main = pend("udhaar.hold") ?? pend("udhaar.reminder") ?? any("udhaar.hold");
    const sum = any("udhaar.summary"); const p = P(main);
    const amt = money(main?.proposed_action.amount);
    if (main?.decision_type === "udhaar.hold" && p.client_name && amt) h.line = `Holding credit for ${p.client_name}, ${amt} overdue`;
    else if (p.client_name && amt) h.line = `${p.client_name} is ${amt} overdue`;
    const s = sum?.rationale.match(/INR ([\d,]+) outstanding across (\d+) clients, INR ([\d,]+) overdue/);
    if (s) h.came = `${s[2]} catering clients: ₹${s[1]} owed, ₹${s[3]} of it overdue.`;
    if (main) h.found = plain(main.rationale);
    h.suggests = main?.decision_type === "udhaar.hold" ? "New orders need advance payment until it is cleared." : "Send a polite reminder.";
    h.doneText = "Done. It is noted.";
  } else if (kind === "dubai_compliance") {
    const fixes = mine.filter((d) => d.decision_type === "compliance.fix_issue");
    main = fixes.find((d) => d.approval_status === "pending") ?? fixes[0];
    const p = P(main);
    if (p.ref_id) h.line = `Invoice ${p.ref_id} has no tax number`;
    if (p.quarter) h.came = `Dubai invoices for ${p.quarter}.`;
    if (main) h.found = plain(main.rationale);
    h.suggests = "Hold it out of the return until it is fixed.";
    h.doneText = "Held out of the return.";
  } else if (kind === "council") {
    main = pend("price.change") ?? any("price.change");
    const p = P(main);
    if (p.item && p.price_delta_pct !== undefined) h.line = `Advises +${p.price_delta_pct}% on ${String(p.item).replace(/_/g, " ")}, not +${p.asked_delta_pct}%`;
    if (p.item && p.asked_delta_pct) h.came = `You asked about +${p.asked_delta_pct}% on ${String(p.item).replace(/_/g, " ")} at ${place(p.outlet_id)}.`;
    if (main) h.found = plain(main.rationale).replace(/\*\*/g, "").split(/\n/)[0].replace(/^No[ —-]+/, "").replace(/^./, (c) => c.toUpperCase());
    if (p.price_delta_pct !== undefined) h.suggests = `Raise it by ${p.price_delta_pct}% instead.`;
    h.doneText = "Noted. Only you change the price.";
  }
  if (!h.line) return null;   // nothing real to say: the helper is not shown
  if (h.found === undefined && main) h.found = plain(main.rationale);
  if (kind === "payout_reconciler") h.found = undefined;   // filled from the reconciliation report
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
  } catch { /* leave the line out */ }
}

export async function loadTeam(): Promise<Team> {
  const pre = (window as any).__pre as { org: Promise<OrgData>; dec: Promise<DecisionRecord[]> } | undefined;
  delete (window as any).__pre;
  const [org, decisions] = await Promise.all([
    (pre?.org ?? api.org()).catch(() => api.org()),
    (pre?.dec ?? api.decisions()).catch(() => api.decisions()),
  ]);
  const orch = org.cells.find((c) => c.role === "orchestrator")?.id ?? "cell_orchestrator";
  const kids = org.cells.filter((c) => c.parent_id === orch && c.status === "active");
  const helpers: Helper[] = [];
  for (const kind of ORDER) {
    const c = kids.find((k) => k.kind === kind || k.id === "cell_" + kind);
    if (!c) continue;
    const h = build(kind, org, decisions, c.id);
    if (h) helpers.push(h);
  }
  return { company: org.company.name.replace(/\s*\(.*\)\s*$/, "").replace(/\s+Biryani$/, ""), helpers };
}

export async function decide(h: Helper, yes: boolean, reason = "") {
  if (!h.decisionId) throw new Error("nothing to decide");
  return yes ? api.approve(h.decisionId) : api.reject(h.decisionId, reason || "Not now");
}
