import { api } from "../api";
import { fmtInr, fmtMoney } from "../format";
import type {
  Cell,
  DecisionRecord,
  EvolutionRecord,
  Finding,
  HumanTouchLine,
  MemoryCard,
  MemoryReads,
  OrgData,
  RouterSideBySide,
  Scoreboard,
  SharedClaim,
} from "../types";

export type AvatarKind =
  | "manager"
  | "accountant"
  | "kitchen"
  | "bargainer"
  | "meat"
  | "staples"
  | "detective"
  | "credit"
  | "tax"
  | "pricing"
  | "helper";

export interface BranchInfo {
  id: string;
  slug: string;
  area: string;
  city: string;
}

export interface CityGroup {
  city: string;
  branches: BranchInfo[];
}

export interface ShopSummary {
  name: string;
  outletCount: number;
  cityCount: number;
  cities: CityGroup[];
  branches: BranchInfo[];
  firstHydSlug: string;
  clockDay: string;
}

export interface TeamMember {
  id: string;
  avatar: AvatarKind;
  title: string;
  job: string;
  isSpecialist: boolean;
  isPassiveHead: boolean;
  parentId: string | null;
}

export interface SplitGroup {
  head: TeamMember;
  specialists: TeamMember[];
  splitDate: string;
}

export interface TeamRoster {
  manager: TeamMember | null;
  standalone: TeamMember[];
  splitGroups: SplitGroup[];
  activeWorkerCount: number;
  totalRoleCount: number;
}

export interface OrderMismatch {
  decisionId: string;
  outlet: string;
  dateLabel: string;
  orderNumber: string;
  itemsSummary: string | null;
  /** Structured order lines (front page bill). */
  items: { name: string; qty: number }[];
  /** ISO date/time of the order, if known. */
  orderDateIso?: string;
  shouldPaid: number;
  actuallyPaid: number;
  gap: number;
  shouldLabel: string;
  actuallyLabel: string;
  whyText: string;
  hasFullPayoutLine: boolean;
}

export interface SharedNoteStory {
  authorTitle: string;
  authorAvatar: AvatarKind;
  readerTitle: string;
  readerAvatar: AvatarKind;
  outlet: string;
  dateLabel: string;
  orderNumber: string;
  claimInr: number;
  causePlain: string;
  pairReads: number | null;
}

export interface BossDecisionItem {
  id: string;
  decisionType: string;
  isPending: boolean;
  statusText: string;
  dateLabel: string;
  title: string;
  orderLine: string | null;
  outlet: string;
  actorTitle: string;
  amountText: string | null;
  amountInr: number | null;
  whyText: string;
  nextText: string;
  orderCount: number;
}

export interface BossQueueSummary {
  pending: BossDecisionItem[];
  lastDecided: BossDecisionItem | null;
  disputePendingCount: number;
  disputeTotalInr: number;
  totalPendingInr: number;
  pendingInrCount: number;
}

export interface GrowthCluster {
  key: string;
  title: string;
  avatar: AvatarKind;
  count: number;
  sharePct: number;
  afterTasks: number | null;
  afterFixesPct: number | null;
}

export interface TeamGrowthStory {
  parentId: string | null;
  parentTitle: string;
  appliedDate: string;
  tasksPerWeek: number | null;
  taskThreshold: number | null;
  worstClusterKey: string | null;
  worstClusterCount: number | null;
  worstFixBeforePct: number | null;
  overallFixBeforePct: number | null;
  totalAfterTasks: number | null;
  clusters: GrowthCluster[];
}

export interface BoundaryRule {
  id: string;
  title: string;
  detail: string;
  isLocked: boolean;
}

export interface TrainingStatus {
  winRatePct: number | null;
  targetPct: number | null;
  sampleCount: number | null;
  minSamples: number | null;
  stillTraining: boolean;
}

const CITY_MAP: Record<string, string> = {
  hyd: "Hyderabad",
  dubai: "Dubai",
  blr: "Bengaluru",
  bom: "Mumbai",
  del: "Delhi",
};

const AREA_MAP: Record<string, string> = {
  "hyd-banjara": "Banjara Hills",
  "hyd-gachibowli": "Gachibowli",
  "hyd-tolichowki": "Tolichowki",
  "hyd-kondapur": "Kondapur",
  "dubai-karama": "Karama",
};

function capWord(s: string): string {
  return s ? s[0].toUpperCase() + s.slice(1) : s;
}

/** Scrub platform names and internal jargon from any dynamic backend text. */
export function sanitizeStoryText(raw: string): string {
  return raw
    .replace(/\b(swiggy|zomato|uber\s*eats|deliveroo|talabat)\b/gi, "the delivery app")
    .replace(/\b(SWI|ZOM|DIR)-[A-Z]+-\d{6}-(\d+)\b/g, "order #$2")
    .replace(/\bcell\b/gi, "helper")
    .replace(/\bcells\b/gi, "helpers")
    .replace(/\borganism\b/gi, "team")
    .replace(/\bpolicy\b/gi, "rule")
    .replace(/\bpartition\b/gi, "branch")
    .replace(/\bpayload\b/gi, "details")
    .replace(/\btoken(s)?\b/gi, "usage")
    .replace(/\bresidency\b/gi, "local")
    .replace(/\bshadow\b/gi, "practice")
    .replace(/\breferee\b/gi, "scorekeeper")
    .replace(/\bbacktest\b/gi, "past check")
    .replace(/\bp50\b/gi, "middle estimate")
    .replace(/\bledger\b/gi, "record")
    .replace(/\bsplit\.v1\b/gi, "growth rule")
    .replace(/\bdial\b/gi, "setting")
    .replace(/\bingest\b/gi, "import")
    .replace(/\bagent run\b/gi, "check")
    .replace(/\bsim\b/gi, "example")
    .replace(/\s+/g, " ")
    .trim();
}

export function cleanShopName(raw?: string): string {
  if (!raw) return "Example Biryani Shop";
  return raw.replace(/\s*\([^)]*synthetic[^)]*\)\s*/gi, "").trim() || raw;
}

export function formatAreaFromSlug(slug: string): string {
  const clean = slug.replace(/^branch:/, "").toLowerCase();
  if (AREA_MAP[clean]) return AREA_MAP[clean];
  const parts = clean.split("-");
  if (parts.length > 1) return parts.slice(1).map(capWord).join(" ");
  return capWord(clean);
}

export function formatShortDate(iso?: string | null): string {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  return d.toLocaleDateString("en-GB", { day: "numeric", month: "short" });
}

export function dateFromOrderCode(code?: string): string {
  if (!code) return "";
  const m = /-(\d{2})(\d{2})(\d{2})-/.exec(code);
  if (!m) return "";
  const iso = `20${m[1]}-${m[2]}-${m[3]}T12:00:00Z`;
  return formatShortDate(iso);
}

export function shortOrderNumber(code?: string): string {
  if (!code) return "Order";
  const m = /(\d+)$/.exec(code);
  return m ? `Order #${m[1]}` : "Order";
}

export function extractShop(org?: OrgData): ShopSummary {
  const name = cleanShopName(org?.company.name);
  const rawBranches = (org?.partitions ?? []).filter((p) => p.kind === "branch");
  const branches: BranchInfo[] = rawBranches.map((p) => {
    const slug = p.id.replace(/^branch:/, "");
    const prefix = slug.split("-")[0]?.toLowerCase() ?? slug;
    const city = CITY_MAP[prefix] ?? capWord(prefix);
    const area = formatAreaFromSlug(slug);
    return { id: p.id, slug, area, city };
  });

  const byCity = new Map<string, BranchInfo[]>();
  for (const b of branches) {
    const list = byCity.get(b.city) ?? [];
    list.push(b);
    byCity.set(b.city, list);
  }
  const cities: CityGroup[] = [...byCity.entries()].map(([city, list]) => ({
    city,
    branches: list,
  }));

  const firstHydSlug =
    branches.find((b) => b.slug.startsWith("hyd-"))?.slug ?? branches[0]?.slug ?? "";
  const clockDay = org?.sim_time ? org.sim_time.slice(0, 10) : new Date().toISOString().slice(0, 10);

  return {
    name,
    outletCount: branches.length,
    cityCount: cities.length,
    cities,
    branches,
    firstHydSlug,
    clockDay,
  };
}

export function mapWorkerRole(c: Pick<Cell, "id" | "name" | "role" | "kind" | "parent_id">): TeamMember {
  const id = c.id;
  const nameLower = c.name.toLowerCase();
  const kind = (c.kind ?? "").toLowerCase();
  const isPassiveHead = c.role === "dept_head" || kind === "dept_head";

  // Specialist child created by a split, e.g. "Procurement Haggler · meat"
  const dotIdx = c.name.indexOf("·");
  if (dotIdx !== -1) {
    const focus = c.name.slice(dotIdx + 1).trim().toLowerCase();
    if (focus === "meat") {
      return {
        id,
        avatar: "meat",
        title: "The Meat Buyer",
        job: "Handles mutton and chicken quotes",
        isSpecialist: true,
        isPassiveHead: false,
        parentId: c.parent_id,
      };
    }
    if (focus === "staples") {
      return {
        id,
        avatar: "staples",
        title: "The Staples Buyer",
        job: "Handles rice, oil, and spice quotes",
        isSpecialist: true,
        isPassiveHead: false,
        parentId: c.parent_id,
      };
    }
    return {
      id,
      avatar: "bargainer",
      title: `The ${capWord(focus)} Specialist`,
      job: `Focuses on ${focus} orders and rates`,
      isSpecialist: true,
      isPassiveHead: false,
      parentId: c.parent_id,
    };
  }

  if (kind === "payout_reconciler" || nameLower.includes("payout")) {
    return {
      id,
      avatar: "accountant",
      title: "The Payout Checker",
      job: "Checks every delivery app payout",
      isSpecialist: false,
      isPassiveHead,
      parentId: c.parent_id,
    };
  }
  if (kind === "prep_forecaster" || nameLower.includes("prep") || nameLower.includes("forecast")) {
    return {
      id,
      avatar: "kitchen",
      title: "The Kitchen Planner",
      job: "Estimates how much to cook each day",
      isSpecialist: false,
      isPassiveHead,
      parentId: c.parent_id,
    };
  }
  if (kind === "procurement_haggler" || nameLower.includes("procurement") || nameLower.includes("haggler")) {
    return {
      id,
      avatar: "bargainer",
      title: "The Bargainer",
      job: isPassiveHead
        ? "Now oversees its two specialist buyers"
        : "Negotiates fair rates with suppliers",
      isSpecialist: false,
      isPassiveHead,
      parentId: c.parent_id,
    };
  }
  if (kind === "ratings_sleuth" || nameLower.includes("rating") || nameLower.includes("sleuth")) {
    return {
      id,
      avatar: "detective",
      title: "The Complaint Detective",
      job: "Reads complaints to find the cause",
      isSpecialist: false,
      isPassiveHead,
      parentId: c.parent_id,
    };
  }
  if (kind === "udhaar" || nameLower.includes("udhaar")) {
    return {
      id,
      avatar: "credit",
      title: "The Credit Keeper",
      job: "Tracks catering tabs, leaves family to you",
      isSpecialist: false,
      isPassiveHead,
      parentId: c.parent_id,
    };
  }
  if (kind === "dubai_compliance" || nameLower.includes("dubai") || nameLower.includes("compliance")) {
    return {
      id,
      avatar: "tax",
      title: "The Dubai Tax Clerk",
      job: "Keeps the Dubai shop's tax books ready",
      isSpecialist: false,
      isPassiveHead,
      parentId: c.parent_id,
    };
  }
  if (kind === "council" || c.role === "council" || nameLower.includes("council")) {
    return {
      id,
      avatar: "pricing",
      title: "The Pricing Committee",
      job: "Talks big menu changes through before you decide",
      isSpecialist: false,
      isPassiveHead,
      parentId: c.parent_id,
    };
  }
  if (kind === "orchestrator" || c.role === "orchestrator" || nameLower.includes("orchestrator")) {
    return {
      id,
      avatar: "manager",
      title: "The Manager",
      job: "Hands each job to the right helper",
      isSpecialist: false,
      isPassiveHead: false,
      parentId: c.parent_id,
    };
  }

  return {
    id,
    avatar: "helper",
    title: sanitizeStoryText(c.name),
    job: "Helps keep the kitchens running smoothly",
    isSpecialist: false,
    isPassiveHead,
    parentId: c.parent_id,
  };
}

export function extractTeamRoster(
  org?: OrgData,
  evolution?: EvolutionRecord[],
): TeamRoster {
  const active = (org?.cells ?? []).filter((c) => c.status === "active");
  const mapped = active.map(mapWorkerRole);

  const priority: Record<AvatarKind, number> = {
    accountant: 1,
    kitchen: 2,
    detective: 3,
    credit: 4,
    tax: 5,
    pricing: 6,
    bargainer: 7,
    meat: 8,
    staples: 9,
    manager: 10,
    helper: 11,
  };

  const manager = mapped.find((m) => m.avatar === "manager") ?? null;

  // Find applied split dates by subject id
  const splitDateByHead = new Map<string, string>();
  for (const e of evolution ?? []) {
    if (e.kind === "cell.split" && e.status === "applied") {
      const dateStr = formatShortDate(e.applied_at ?? e.created_at);
      for (const sid of e.subject_cell_ids) {
        if (dateStr) splitDateByHead.set(sid, dateStr);
      }
    }
  }

  // Group specialist children under their parent head (excluding the top Manager)
  const childrenByParent = new Map<string, TeamMember[]>();
  for (const m of mapped) {
    if (m.parentId && (!manager || m.parentId !== manager.id)) {
      const list = childrenByParent.get(m.parentId) ?? [];
      list.push(m);
      childrenByParent.set(m.parentId, list);
    }
  }

  const groupedIds = new Set<string>();
  const splitGroups: SplitGroup[] = [];
  for (const [headId, kids] of childrenByParent.entries()) {
    const head = mapped.find((m) => m.id === headId);
    if (!head || kids.length === 0) continue;
    groupedIds.add(head.id);
    for (const k of kids) groupedIds.add(k.id);
    kids.sort((a, b) => (priority[a.avatar] ?? 99) - (priority[b.avatar] ?? 99));
    splitGroups.push({
      head,
      specialists: kids,
      splitDate: splitDateByHead.get(head.id) ?? "",
    });
  }

  const standalone = mapped
    .filter((m) => (!manager || m.id !== manager.id) && !groupedIds.has(m.id))
    .sort((a, b) => (priority[a.avatar] ?? 99) - (priority[b.avatar] ?? 99));

  const passiveHeadCount = splitGroups.filter((g) => g.head.isPassiveHead).length;
  const activeWorkerCount = mapped.length - passiveHeadCount;

  return {
    manager,
    standalone,
    splitGroups,
    activeWorkerCount,
    totalRoleCount: mapped.length,
  };
}

export function workerById(org: OrgData | undefined, id: string | null | undefined): TeamMember {
  if (!id) {
    return {
      id: "",
      avatar: "helper",
      title: "A helper",
      job: "",
      isSpecialist: false,
      isPassiveHead: false,
      parentId: null,
    };
  }
  const found = org?.cells.find((c) => c.id === id);
  if (found) return mapWorkerRole(found);
  return {
    id,
    avatar: "helper",
    title: "A helper",
    job: "",
    isSpecialist: false,
    isPassiveHead: false,
    parentId: null,
  };
}

/** Pick a crisp live payout dispute for Tile 3 (prefers pending single-order commission mismatch, else any pending/drafted dispute). */
export function pickFeaturedDispute(decisions?: DecisionRecord[]): DecisionRecord | null {
  if (!decisions || decisions.length === 0) return null;
  const disputes = decisions.filter((d) => d.decision_type === "payout.dispute");
  if (disputes.length === 0) return null;

  const pending = disputes.filter((d) => d.approval_status === "pending");
  const pool = pending.length > 0 ? pending : disputes;

  const singleOrder = pool.find((d) => {
    const ids = d.proposed_action.params?.order_ids;
    return Array.isArray(ids) && ids.length === 1;
  });
  return singleOrder ?? pool[0] ?? null;
}

function describeFindingReason(f: Finding, commissionRate?: string): string {
  const note = f.note ?? "";
  if (f.kind === "wrong_commission_rate") {
    const pcts = note.match(/(\d+(?:\.\d+)?)%/g);
    if (pcts && pcts.length >= 2) {
      return `The delivery app took a ${pcts[0]} fee instead of the agreed ${pcts[1]}.`;
    }
    if (commissionRate) {
      const pct = Math.round(Number(commissionRate) * 100);
      return `The delivery app charged a ${pct}% fee instead of the lower agreed rate.`;
    }
    return "The delivery app took a higher fee than agreed.";
  }
  if (f.kind === "platform_fault_refund_charged") {
    if (note.includes("rider_issue")) {
      return "The delivery app charged us for a rider problem that was not our kitchen's fault.";
    }
    if (note.includes("late_delivery")) {
      return "The delivery app charged us for a late delivery that was not our kitchen's fault.";
    }
    return "The delivery app charged us for a refund that was not our kitchen's fault.";
  }
  if (f.kind === "duplicate_deduction") {
    return "The delivery app deducted its fee twice on the same order.";
  }
  if (f.kind === "missing_order") {
    return "This delivered order was missing from the weekly payout sheet.";
  }
  return sanitizeStoryText(note || "The weekly payout did not match our order sheet.");
}

async function ensureFullMemory(m: MemoryCard, asPartition: string): Promise<string | null> {
  if (m.content && !m.content_truncated) return m.content;
  try {
    const full = await api.memory(m.id, asPartition);
    return full.content ?? full.content_preview ?? null;
  } catch {
    return m.content ?? m.content_preview ?? null;
  }
}

interface RawFinding extends Finding {
  expected_inr?: string | number;
  actual_inr?: string | number;
}

/** Load single-order numbers from a live payout dispute and its attached evidence. */
export async function loadOrderMismatch(decision: DecisionRecord): Promise<OrderMismatch | null> {
  try {
    const detail = await api.decision(decision.id);
    const asPart = decision.partition_id;
    const outlet = formatAreaFromSlug(decision.partition_id);

    // 1. Parse reconciliation report
    const reportCard = detail.evidence.find((e) => e.kind === "reconciliation_report");
    let finding: RawFinding | null = null;
    if (reportCard) {
      const txt = await ensureFullMemory(reportCard, asPart);
      if (txt) {
        try {
          const parsed = JSON.parse(txt) as { findings?: RawFinding[] };
          if (Array.isArray(parsed.findings) && parsed.findings.length > 0) {
            finding = parsed.findings[0];
          }
        } catch {
          // ignore parse error
        }
      }
    }

    const orderIds = Array.isArray(decision.proposed_action.params?.order_ids)
      ? (decision.proposed_action.params.order_ids as string[])
      : [];
    const targetOrderId = finding?.order_id ?? orderIds[0] ?? "";

    // 2. Find matching payout statement line for paid / should-have-paid figures
    let payoutLine: { net?: string; gross?: string; commission_rate?: string; order_date?: string } | null = null;
    const stmtCard = detail.evidence.find((e) => e.kind === "payout_statement");
    if (stmtCard && targetOrderId) {
      const txt = await ensureFullMemory(stmtCard, asPart);
      if (txt) {
        try {
          const parsed = JSON.parse(txt) as { lines?: Array<{ order_id?: string; net?: string; gross?: string; commission_rate?: string; order_date?: string }> };
          payoutLine = parsed.lines?.find((l) => l.order_id === targetOrderId) ?? null;
        } catch {
          // ignore
        }
      }
    }

    // 3. Find matching order items from order_batch for human warmth
    let itemsSummary: string | null = null;
    let items: { name: string; qty: number }[] = [];
    let orderDateIso: string | undefined = payoutLine?.order_date;
    if (targetOrderId) {
      const batches = detail.evidence.filter((e) => e.kind === "order_batch");
      for (const batch of batches) {
        const preview = batch.content ?? batch.content_preview ?? "";
        if (preview && !batch.content_truncated && !preview.includes(targetOrderId)) continue;
        const mDate = /-(\d{2})(\d{2})(\d{2})-/.exec(targetOrderId);
        const expectedDate = mDate ? `20${mDate[1]}-${mDate[2]}-${mDate[3]}` : null;
        if (expectedDate && preview && !preview.includes(expectedDate)) continue;

        const txt = await ensureFullMemory(batch, asPart);
        if (!txt || !txt.includes(targetOrderId)) continue;
        try {
          const parsed = JSON.parse(txt) as {
            orders?: Array<{
              order_id?: string;
              ts?: string;
              items?: Array<{ name?: string; qty?: number }>;
            }>;
          };
          const ord = parsed.orders?.find((o) => o.order_id === targetOrderId);
          if (ord) {
            if (ord.ts && !orderDateIso) orderDateIso = ord.ts;
            if (Array.isArray(ord.items) && ord.items.length > 0) {
              items = ord.items.map((it) => ({ name: it.name ?? "Dish", qty: it.qty ?? 1 }));
              itemsSummary = ord.items
                .map((it) => `${it.qty && it.qty > 1 ? `${it.qty}× ` : ""}${it.name ?? "Dish"}`)
                .join(", ");
            }
            break;
          }
        } catch {
          // ignore
        }
      }
    }

    const gap = Number(finding?.claim_inr ?? decision.proposed_action.amount?.amount ?? 0);
    if (!Number.isFinite(gap) || gap <= 0) return null;

    let shouldPaid: number;
    let actuallyPaid: number;
    let shouldLabel = "Should have been paid";
    let actuallyLabel = "Paid by the delivery app";
    let hasFullPayoutLine = false;

    if (finding?.kind === "missing_order") {
      shouldPaid = Number(finding.expected_inr ?? gap);
      actuallyPaid = Number(finding.actual_inr ?? 0);
      hasFullPayoutLine = true;
    } else if (payoutLine && payoutLine.net != null && !Number.isNaN(Number(payoutLine.net))) {
      actuallyPaid = Number(payoutLine.net);
      shouldPaid = Number((actuallyPaid + gap).toFixed(2));
      hasFullPayoutLine = true;
    } else if (finding?.expected_inr != null && finding?.actual_inr != null) {
      shouldPaid = Number(finding.expected_inr);
      actuallyPaid = Number(finding.actual_inr);
      if (finding.kind === "wrong_commission_rate") {
        shouldLabel = "Agreed fee";
        actuallyLabel = "Fee charged";
      }
    } else {
      return null;
    }

    const dateLabel =
      (orderDateIso ? formatShortDate(orderDateIso) : "") ||
      dateFromOrderCode(targetOrderId) ||
      formatShortDate(decision.created_at);

    return {
      decisionId: decision.id,
      outlet,
      dateLabel,
      orderNumber: shortOrderNumber(targetOrderId),
      itemsSummary,
      items,
      orderDateIso,
      shouldPaid,
      actuallyPaid,
      gap,
      shouldLabel,
      actuallyLabel,
      whyText: finding ? describeFindingReason(finding, payoutLine?.commission_rate) : "The weekly payout was short on this order.",
      hasFullPayoutLine,
    };
  } catch {
    return null;
  }
}

function describeRefundCause(reason: string): string {
  const r = reason.toLowerCase();
  if (r === "rider_issue") return "Customer refund was caused by a delivery rider problem — not our kitchen.";
  if (r === "late_delivery") return "Customer refund was caused by a late delivery — not our kitchen.";
  if (r === "missing_item") return "Customer reported a missing item in the bag.";
  if (r === "food_quality") return "Customer reported a food quality issue.";
  return `Customer refund reason: ${sanitizeStoryText(reason.replace(/_/g, " "))}.`;
}

export function extractSharedNote(
  decisions?: DecisionRecord[],
  memoryReads?: MemoryReads,
  org?: OrgData,
): SharedNoteStory | null {
  if (!decisions) return null;

  for (const d of decisions) {
    const shared = d.proposed_action.params?.from_shared_memory as SharedClaim[] | undefined;
    if (Array.isArray(shared) && shared.length > 0) {
      const claim = shared[0];
      const author = workerById(org, claim.author_cell_id);
      const reader = workerById(org, d.cell_id);
      const edge = memoryReads?.edges.find(
        (e) => e.cross_cell && e.author_cell_id === claim.author_cell_id && e.reader_cell_id === d.cell_id,
      );
      const outlet = formatAreaFromSlug(d.partition_id);
      const dateLabel = dateFromOrderCode(claim.order_id) || formatShortDate(d.created_at);
      return {
        authorTitle: author.title,
        authorAvatar: author.avatar,
        readerTitle: reader.title,
        readerAvatar: reader.avatar,
        outlet,
        dateLabel,
        orderNumber: shortOrderNumber(claim.order_id),
        claimInr: Number(claim.claim_inr),
        causePlain: describeRefundCause(claim.reason),
        pairReads: edge?.reads ?? null,
      };
    }
  }

  // Fallback to any live cross-team read edge if no dispute carries shared claims
  const edge = memoryReads?.edges.find((e) => e.cross_cell);
  if (!edge) return null;
  const author = workerById(org, edge.author_cell_id);
  const reader = workerById(org, edge.reader_cell_id);
  const recent = memoryReads?.recent_cross_cell[0];
  return {
    authorTitle: author.title,
    authorAvatar: author.avatar,
    readerTitle: reader.title,
    readerAvatar: reader.avatar,
    outlet: "Shop team",
    dateLabel: formatShortDate(recent?.sim_time),
    orderNumber: "Recent note",
    claimInr: 0,
    causePlain: `${author.title} saved a note that ${reader.title} used before making a call.`,
    pairReads: edge.reads,
  };
}

function buildBossItem(
  d: DecisionRecord,
  org: OrgData | undefined,
  mismatch: OrderMismatch | null,
): BossDecisionItem {
  const actor = workerById(org, d.cell_id);
  const outlet = formatAreaFromSlug(d.partition_id);
  const rawAmt = d.proposed_action.amount;
  const amountText = rawAmt ? fmtMoney(rawAmt) : null;
  const amountInr =
    rawAmt && rawAmt.currency === "INR" && !Number.isNaN(Number(rawAmt.amount))
      ? Number(rawAmt.amount)
      : null;
  const isPending = d.approval_status === "pending";
  const orderIds = Array.isArray(d.proposed_action.params?.order_ids)
    ? (d.proposed_action.params.order_ids as string[])
    : [];

  let title = "Pending request";
  let orderLine: string | null = null;
  let whyText = sanitizeStoryText(d.rationale || "Prepared by your team for review.");
  let nextText = "If you approve, the team carries this out. If you tap Not now, nothing changes.";

  if (d.decision_type === "payout.dispute") {
    title = amountText
      ? `Ask the delivery app for the missing ${amountText}`
      : "Ask the delivery app for the missing payout";
    if (mismatch && mismatch.decisionId === d.id) {
      if (mismatch.itemsSummary) {
        orderLine = `${mismatch.orderNumber} · ${mismatch.itemsSummary}`;
      } else {
        orderLine = mismatch.orderNumber;
      }
      whyText = `${mismatch.whyText} On ${mismatch.dateLabel}, ${outlet} was paid ${fmtInr(mismatch.actuallyPaid)} instead of ${fmtInr(mismatch.shouldPaid)}.`;
    } else {
      const countText = orderIds.length === 1 ? "1 order" : `${orderIds.length || "several"} orders`;
      whyText = `${actor.title} checked ${outlet}'s weekly sheet and found ${amountText ?? "a shortfall"} missing across ${countText} from the delivery app.`;
    }
    nextText = `If you approve, ${actor.title} sends this written claim asking the delivery app to credit ${amountText ?? "the gap"} in next week's payout. If you tap Not now, nothing is sent.`;
  } else if (d.decision_type === "price.change") {
    title = "Menu price update";
    nextText = "If you approve, you can apply the new menu price. If you tap Not now, prices stay as they are.";
  } else if (d.decision_type.startsWith("udhaar.")) {
    title = "Catering credit follow-up";
    nextText = "If you approve, a polite payment note goes out. If you tap Not now, nobody is contacted.";
  } else if (d.decision_type.startsWith("compliance.")) {
    title = "Dubai tax paperwork check";
    nextText = "If you approve, the clerk marks the paperwork ready for your accountant. If you tap Not now, it stays on hold.";
  } else if (d.decision_type.startsWith("ratings.")) {
    title = "Reply to a customer review";
    nextText = "If you approve, the drafted reply is posted. If you tap Not now, no reply is sent.";
  } else if (d.decision_type === "prep.quantity") {
    title = "Daily kitchen cooking suggestion";
    nextText = "If you approve, the kitchen uses this suggested cooking quantity. If you tap Not now, your usual plan stays.";
  }

  const resolvedDate = formatShortDate(d.resolved_at ?? d.created_at);
  let statusText = "Waiting for your yes";
  if (!isPending) {
    if (d.approval_status === "approved" || d.approval_status === "executed") {
      statusText = resolvedDate ? `Already approved on ${resolvedDate}` : "Already approved";
    } else if (d.approval_status === "rejected") {
      statusText = resolvedDate ? `Held off on ${resolvedDate}` : "Held off";
    } else {
      statusText = resolvedDate ? `Handled on ${resolvedDate}` : "Already handled";
    }
  }

  return {
    id: d.id,
    decisionType: d.decision_type,
    isPending,
    statusText,
    dateLabel: formatShortDate(d.created_at),
    title,
    orderLine,
    outlet,
    actorTitle: actor.title,
    amountText,
    amountInr,
    whyText,
    nextText,
    orderCount: orderIds.length,
  };
}

export function extractBossQueue(
  decisions?: DecisionRecord[],
  org?: OrgData,
  featuredDispute?: DecisionRecord | null,
  mismatch?: OrderMismatch | null,
): BossQueueSummary {
  if (!decisions || decisions.length === 0) {
    return {
      pending: [],
      lastDecided: null,
      disputePendingCount: 0,
      disputeTotalInr: 0,
      totalPendingInr: 0,
      pendingInrCount: 0,
    };
  }

  const rawPending = decisions.filter((d) => d.approval_status === "pending");
  const ordered = [...rawPending].sort((a, b) => {
    if (featuredDispute && a.id === featuredDispute.id) return -1;
    if (featuredDispute && b.id === featuredDispute.id) return 1;
    const aDisp = a.decision_type === "payout.dispute" ? 0 : 1;
    const bDisp = b.decision_type === "payout.dispute" ? 0 : 1;
    return aDisp - bDisp;
  });

  const pending = ordered.map((d) => buildBossItem(d, org, mismatch ?? null));

  let disputePendingCount = 0;
  let disputeTotalInr = 0;
  let totalPendingInr = 0;
  let pendingInrCount = 0;
  for (const item of pending) {
    if (item.amountInr != null && item.amountInr > 0) {
      totalPendingInr += item.amountInr;
      pendingInrCount += 1;
    }
    if (item.decisionType === "payout.dispute") {
      disputePendingCount += 1;
      if (item.amountInr != null && item.amountInr > 0) {
        disputeTotalInr += item.amountInr;
      }
    }
  }

  const decided = decisions
    .filter((d) => d.approval_status === "approved" || d.approval_status === "rejected" || d.approval_status === "executed")
    .sort((a, b) => (b.resolved_at ?? b.created_at).localeCompare(a.resolved_at ?? a.created_at));

  const lastDecided = decided[0] ? buildBossItem(decided[0], org, mismatch ?? null) : null;
  return {
    pending,
    lastDecided,
    disputePendingCount,
    disputeTotalInr: Number(disputeTotalInr.toFixed(2)),
    totalPendingInr: Number(totalPendingInr.toFixed(2)),
    pendingInrCount,
  };
}

export function extractTeamGrowth(
  evolution?: EvolutionRecord[],
  org?: OrgData,
): TeamGrowthStory | null {
  if (!evolution || evolution.length === 0) return null;
  const splits = evolution.filter((e) => e.kind === "cell.split");
  const rec = splits.find((e) => e.status === "applied") ?? splits[0];
  if (!rec) return null;

  const subjectId = rec.subject_cell_ids[0] ?? null;
  const parent = workerById(org, subjectId);
  const beforeCell = subjectId ? rec.metrics_before?.cells?.[subjectId] : undefined;
  const tasksCheck = rec.checks.find((c) => c.name === "tasks_in_window");
  const qualityCheck = rec.checks.find((c) => c.name === "quality_drop_worst_cluster");

  const tasksPerWeek = beforeCell?.tasks ?? (tasksCheck ? Math.round(tasksCheck.value) : null);
  const taskThreshold = tasksCheck ? Math.round(tasksCheck.threshold) : null;
  const worstFixBeforePct = qualityCheck ? Math.round(qualityCheck.value * 100) : null;
  const overallFixBeforePct =
    beforeCell?.override_rate != null ? Math.round(beforeCell.override_rate * 100) : null;

  const beforeClusters = beforeCell?.task_clusters ?? {};
  const totalClusterTasks = Object.values(beforeClusters).reduce((a, b) => a + b, 0);

  let totalAfterTasks = 0;
  let hasAfterTasks = false;

  const clusters: GrowthCluster[] = rec.result_cell_ids.map((cid) => {
    const member = workerById(org, cid);
    const rawName = org?.cells.find((c) => c.id === cid)?.name ?? "";
    const focusKey = rawName.includes("·") ? rawName.split("·").pop()!.trim().toLowerCase() : member.avatar;
    const afterMetrics = rec.metrics_after?.cells?.[cid];
    const count = beforeClusters[focusKey] ?? afterMetrics?.tasks ?? 0;
    const sharePct = totalClusterTasks > 0 ? Math.round((count / totalClusterTasks) * 100) : 50;
    const afterTasks = afterMetrics?.tasks != null ? afterMetrics.tasks : null;
    if (afterTasks != null) {
      totalAfterTasks += afterTasks;
      hasAfterTasks = true;
    }
    const afterFixesPct =
      afterMetrics?.override_rate != null ? Math.round(afterMetrics.override_rate * 100) : null;

    return {
      key: focusKey,
      title: member.title,
      avatar: member.avatar,
      count,
      sharePct,
      afterTasks,
      afterFixesPct,
    };
  });

  const worstCluster = clusters[0] ?? null;

  return {
    parentId: subjectId,
    parentTitle: parent.title,
    appliedDate: formatShortDate(rec.applied_at ?? rec.created_at),
    tasksPerWeek,
    taskThreshold,
    worstClusterKey: worstCluster?.key ?? null,
    worstClusterCount: worstCluster?.count ?? null,
    worstFixBeforePct,
    overallFixBeforePct,
    totalAfterTasks: hasAfterTasks ? totalAfterTasks : null,
    clusters,
  };
}

function mapBoundaryLine(line: HumanTouchLine): BoundaryRule {
  const locked = line.rule === "human_only" || line.rule === "forbid";
  const minAmt = line.min_amount ? fmtInr(line.min_amount).replace(/\.00$/, "") : null;

  if (line.id === "price_change") {
    return {
      id: line.id,
      title: "Menu prices",
      detail: "Helpers can draft a price change, but only you can update the menu.",
      isLocked: true,
    };
  }
  if (line.id === "udhaar_regular_clients") {
    return {
      id: line.id,
      title: "Credit reminders to family",
      detail: "Never sends payment reminders to catering regulars on family trust — you call them personally.",
      isLocked: true,
    };
  }
  if (line.id === "uae_tax_filing") {
    return {
      id: line.id,
      title: "Dubai tax filings",
      detail: "Prepares the tax books, while your human accountant reviews and files them.",
      isLocked: true,
    };
  }
  if (line.id === "refund_over_2k") {
    return {
      id: line.id,
      title: minAmt ? `Refunds of ${minAmt} or more` : "Large refunds",
      detail: minAmt
        ? `Even if small claims are set to run automatically later, any refund or write-off of ${minAmt} or more still needs your yes.`
        : "Large refunds always need your yes, even if small claims are automated later.",
      isLocked: false,
    };
  }
  if (line.id === "supplier_commit_50k") {
    return {
      id: line.id,
      title: minAmt ? `Supplier orders of ${minAmt}+` : "Large supplier orders",
      detail: minAmt
        ? `Even if routine orders are automated later, any supplier order of ${minAmt} or more still needs your yes.`
        : "Large supplier orders always need your yes, even if smaller orders are automated later.",
      isLocked: false,
    };
  }

  return {
    id: line.id,
    title: sanitizeStoryText(line.id.replace(/_/g, " ")).replace(/^./, (c) => c.toUpperCase()),
    detail: sanitizeStoryText(line.description),
    isLocked: locked,
  };
}

export function extractBoundaries(
  org?: OrgData,
  scoreboard?: Scoreboard,
  router?: RouterSideBySide | null,
): { rules: BoundaryRule[]; training: TrainingStatus } {
  const rules = (org?.human_touch_lines ?? []).map(mapBoundaryLine);
  rules.sort((a, b) => Number(b.isLocked) - Number(a.isLocked));

  const scoreRow = router?.scoreboard_row ?? scoreboard?.scoreboard.rows["prep.quantity"] ?? null;
  const winRatePct = scoreRow?.world_win_rate != null ? Math.round(scoreRow.world_win_rate * 100) : null;
  const targetPct =
    router?.params.promote_min_win_rate != null
      ? Math.round(router.params.promote_min_win_rate * 100)
      : null;
  const sampleCount = scoreRow?.sample_count ?? null;
  const minSamples = router?.params.promote_min_samples ?? null;

  const stillTraining = router
    ? router.route.mode !== "world_primary"
    : winRatePct != null && targetPct != null
      ? winRatePct < targetPct
      : true;

  return {
    rules,
    training: {
      winRatePct,
      targetPct,
      sampleCount,
      minSamples,
      stillTraining,
    },
  };
}
