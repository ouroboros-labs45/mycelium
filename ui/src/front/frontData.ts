// Live numbers for the front page, all read from the existing API (no backend changes).
import { api, ApiError } from "../api";
import type { DecisionRecord, OrgData } from "../types";
import { SEED } from "./seed";
import { cleanShopName, formatAreaFromSlug, loadOrderMismatch } from "../story/storyData";

export interface FrontData {
  shop: string;
  area: string;
  dateLong: string;
  items: { name: string; qty: number }[];
  should: number;
  got: number;
  gap: number;
  disputeId: string;
  disputeStatus: string;
  appOrders: number | null;
  wrongOrders: number;
  reminders: number;
  meatDrafts: number;
  staplesDrafts: number;
}

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

function longDate(iso?: string, orderId?: string): string {
  let y: number, m: number, d: number;
  const a = iso && /^(\d{4})-(\d{2})-(\d{2})/.exec(iso);
  const b = !a && orderId ? /-(\d{2})(\d{2})(\d{2})-/.exec(orderId) : null;
  if (a) { y = +a[1]; m = +a[2]; d = +a[3]; } else if (b) { y = 2000 + +b[1]; m = +b[2]; d = +b[3]; } else return "";
  void y;
  return `${d} ${MONTHS[m - 1]}`;
}

/** "Mirchi Ka Salan" -> "Mirchi ka salan" (the approved page uses sentence case). */
export function sentenceCase(s: string): string {
  const t = s.trim().toLowerCase();
  return t.charAt(0).toUpperCase() + t.slice(1);
}

export const isDispute = (d: DecisionRecord) => d.decision_type === "payout.dispute";
const orderIds = (d: DecisionRecord): string[] => {
  const ids = d.proposed_action.params?.order_ids;
  return Array.isArray(ids) ? (ids as string[]) : [];
};

/** The featured claim: a single-order claim, pending first. Stays the same claim after it is decided. */
export function pickClaim(decisions: DecisionRecord[]): DecisionRecord | null {
  const ds = decisions.filter(isDispute);
  const single = ds.filter((d) => orderIds(d).length === 1);
  const byAge = (a: DecisionRecord, b: DecisionRecord) => a.created_at.localeCompare(b.created_at);
  return [...single].sort(byAge).find((d) => d.approval_status === "pending")
    ?? [...single].sort(byAge)[0] ?? ds.find((d) => d.approval_status === "pending") ?? ds[0] ?? null;
}

/** Claims still waiting for the owner, not counting `exceptId`. */
export function openClaimsLeft(decisions: DecisionRecord[], exceptId: string): number {
  return decisions.filter((d) => isDispute(d) && d.approval_status === "pending" && d.id !== exceptId).length;
}

/** Run `f` over `xs`, at most `n` at once. */
async function pool<T>(xs: T[], f: (x: T) => Promise<void>, n = 6): Promise<void> {
  let i = 0;
  await Promise.all(Array.from({ length: Math.min(n, xs.length) }, async () => { while (i < xs.length) await f(xs[i++]); }));
}

async function retry<T>(f: () => Promise<T>): Promise<T> {
  try { return await f(); } catch { await new Promise((r) => setTimeout(r, 300)); return f(); }
}

/** Delivery-app orders in the checked week = non-direct orders across the order batches the payout checks read. */
async function countAppOrders(decisions: DecisionRecord[]): Promise<number | null> {
  try {
    const recs = decisions.filter((d) => d.decision_type === "payout.reconcile");
    if (recs.length === 0) return null;
    // A few requests at a time (the concurrent-read 500s were fixed in 97590dd; retry covers the rest).
    const batches = new Map<string, string>();
    await pool(recs, async (d) => {
      const det = await retry(() => api.decision(d.id));
      det.evidence.forEach((e) => { if (e.kind === "order_batch" && !batches.has(e.id)) batches.set(e.id, d.partition_id); });
    });
    let total = 0;
    await pool([...batches], async ([id, part]) => {
      const card = await retry(() => api.memory(id, part));
      const j = JSON.parse(card.content ?? "{}") as { orders?: { order_id?: string }[] };
      total += (j.orders ?? []).filter((o) => o.order_id && !o.order_id.startsWith("DIR")).length;
    });
    return total;
  } catch {
    return null;
  }
}

export async function loadFront(onOrders?: (count: () => Promise<number | null>) => void): Promise<FrontData> {
  const [org, decisions] = await Promise.all([api.org(), api.decisions()]) as [OrgData, DecisionRecord[]];
  const claim = pickClaim(decisions);
  if (!claim) throw new ApiError(404, "no claim to show");
  const mm = await loadOrderMismatch(claim);
  if (!mm) throw new ApiError(404, "claim details missing");
  // The order count reads every order batch (~3.5 MB uncompressed). It sits below the first screen,
  // so the page keeps the seeded count and only re-counts when the reader scrolls towards it.
  const appOrders = SEED.appOrders;
  onOrders?.(() => countAppOrders(decisions));

  const cells = org.cells ?? [];
  const child = (re: RegExp) => cells.find((c) => re.test(c.name) && c.kind !== "dept_head" && /procurement/i.test(c.name));
  const meat = child(/meat/i), staples = child(/staples/i);
  const countBy = (cellId: string | undefined, type: string) =>
    cellId ? decisions.filter((d) => d.cell_id === cellId && d.decision_type === type).length : 0;

  const oid = orderIds(claim)[0];
  return {
    shop: cleanShopName(org.company?.name),
    area: mm.outlet || formatAreaFromSlug(claim.partition_id),
    dateLong: longDate(mm.orderDateIso, oid) || mm.dateLabel,
    items: mm.items.map((i) => ({ name: sentenceCase(i.name), qty: i.qty })),
    should: mm.shouldPaid,
    got: mm.actuallyPaid,
    gap: mm.gap,
    disputeId: claim.id,
    disputeStatus: claim.approval_status,
    appOrders,
    wrongOrders: decisions.filter(isDispute).reduce((n, d) => n + orderIds(d).length, 0),
    reminders: decisions.filter((d) => d.decision_type === "udhaar.reminder" && d.approval_status !== "denied").length,
    meatDrafts: countBy(meat?.id, "procurement.counter_offer"),
    staplesDrafts: countBy(staples?.id, "procurement.counter_offer"),
  };
}

export const inr = (n: number) => "₹" + n.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
export const num = (n: number) => n.toLocaleString("en-IN");
