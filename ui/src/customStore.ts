/** Browser-local storage for temporary custom demo companies (CRUD list, refresh, Vercel cold-start recovery, and last-seen monitoring). */

export type BusinessKind = string;
export type RegionCode = "IN" | "UAE" | "SA";

export interface BusinessRequest {
  queue: string;
  action: string;
  evidence: string;
  metric: string;
  context: string;
  method: "phrase" | "similarity" | "owner";
}

export interface Understanding {
  observations: {category: string; evidence: string; count: number | null}[];
  suggestions: (BusinessRequest & {question: string})[];
  questions: string[];
  links: {source: string; target: string; basis: "stated" | "possible"; evidence: string; check: string}[];
  start_here: {queue: string; may_affect: string[]} | null;
  unplaced: string[];
  engine: string;
}

export interface CaseReport {
  errors: string[];
  cases: number;
  finished_late: number;
  days_late: number;
  open_rows: number;
  steps: {step: string; cases: number; late: number; days_added: number; started: number}[];
  handoffs: {source: string; target: string; cases: number; late_after_late: [number, number];
    late_after_on_time: [number, number]; low: number | null; high: number | null;
    verdict: "follows" | "no clear link" | "not enough records"}[];
  first_step: string | null;
  stability: number | null;
  most_often_late: string | null;
  message: string;
  ask_dates: boolean;
  columns: {case: string; step: string; due: string; done: string; who: string; amount: string; ignored: string[]} | null;
  who: Tally[];
  months: Tally[];
  overdue: Overdue[];
  overdue_count: number;
  overdue_amount: number | null;
  not_due_yet: number;
  undated: number;
  no_amount: number;
  currency: string;
  flow: Flow | null;
}

/** Where the days pass, from a list that only has the dates things happened. */
export interface Flow {stages: string[]; finished: number; average_total: number | null;
  gaps: {source: string; target: string; average: number; longest: number}[]; slowest: number | null;
  stuck: {case: string; who: string; since: string; waiting_for: string; days: number; limit: number}[];
  stuck_count: number; out_of_order: number}

/** Past its date and still open, for one customer or supplier. */
export interface Overdue {name: string; count: number; amount: number | null; days: number;
  items: {case: string; due: string; amount: number | null}[]}

/** On time, out of those finished, for one name or one month. */
export interface Tally {name: string; on_time: number; finished: number; typical_days: number | null}

export interface OnboardBlueprint {
  initial_requests?: BusinessRequest[];
  company_name: string;
  business_kind: BusinessKind;
  business_description?: string;
  cities: string[];
  regions: RegionCode[];
  helpers: string[];
  guardrails: {
    approval_threshold_inr: number;
    forbid_family_chase: boolean;
    human_only_filing: boolean;
  };
  document_text: string;
}

export interface CustomStats {
  helpers_active: number;
  helpers_paused: number;
  helper_names: string[];
  paused_names: string[];
  pending: number;
  approved: number;
  rejected: number;
  denied: number;
  decisions_total: number;
  money_at_stake_inr: number;
  last_event_seq: number;
  last_activity_at: string;
}

export interface SeenCheckpoint {
  seq: number;
  decisions: number;
  evos: number;
  at: string;
}

export interface RecordedAction {
  kind: "approve" | "reject" | "dial" | "pause" | "resume" | "revert" | "approve_evo" | "reject_evo" | "simulate_week" | "update";
  target_id?: string;
  cell_id?: string;
  decision_type?: string;
  capability?: string;
  level?: string;
  reason?: string;
  blueprint?: OnboardBlueprint;
  extra_document_text?: string;
}

export interface StoredCustom {
  id: string;
  /** The initial blueprint used at creation (for deterministic cold-start replay before any 'update' actions). */
  initialBlueprint?: OnboardBlueprint;
  /** Latest blueprint reflecting all edits. */
  blueprint: OnboardBlueprint;
  actions: RecordedAction[];
  stats?: CustomStats;
  lastSeen?: SeenCheckpoint;
  canSimulateSplit?: boolean;
  /** Approved jobs the owner ticked off, with what they found. Browser only. */
  done?: Record<string, {note: string; at: string}>;
  savedAt: string;
}

const PREFIX = "mycelium_custom_v1:";
const LAST_KEY = "mycelium_custom_last_v1";

export function saveCustom(entry: StoredCustom): void {
  try {
    const toSave: StoredCustom = {
      ...entry,
      initialBlueprint: entry.initialBlueprint ?? entry.blueprint,
    };
    localStorage.setItem(PREFIX + entry.id, JSON.stringify(toSave));
    localStorage.setItem(LAST_KEY, entry.id);
  } catch {
    throw new Error("This browser could not save the demo. Check available storage before continuing.");
  }
}

export function loadCustom(id: string): StoredCustom | null {
  try {
    const raw = localStorage.getItem(PREFIX + id);
    if (!raw) return null;
    return JSON.parse(raw) as StoredCustom;
  } catch {
    return null;
  }
}

export function listCustom(): StoredCustom[] {
  const out: StoredCustom[] = [];
  try {
    for (let i = 0; i < localStorage.length; i++) {
      const k = localStorage.key(i);
      if (!k || !k.startsWith(PREFIX)) continue;
      const raw = localStorage.getItem(k);
      if (!raw) continue;
      try {
        const parsed = JSON.parse(raw) as StoredCustom;
        if (parsed && parsed.id && parsed.blueprint?.company_name) out.push(parsed);
      } catch {
        /* skip corrupt item */
      }
    }
  } catch {
    /* ignore */
  }
  return out.sort((a, b) => (b.savedAt || "").localeCompare(a.savedAt || ""));
}

export function loadLastCustom(): StoredCustom | null {
  try {
    const id = localStorage.getItem(LAST_KEY);
    if (id) {
      const hit = loadCustom(id);
      if (hit) return hit;
    }
    return listCustom()[0] ?? null;
  } catch {
    return null;
  }
}

export function clearCustom(id: string): void {
  try {
    localStorage.removeItem(PREFIX + id);
    if (localStorage.getItem(LAST_KEY) === id) {
      const remaining = listCustom();
      if (remaining.length > 0) localStorage.setItem(LAST_KEY, remaining[0].id);
      else localStorage.removeItem(LAST_KEY);
    }
  } catch {
    /* ignore */
  }
}

export function appendCustomAction(id: string, action: RecordedAction): void {
  const cur = loadCustom(id);
  if (!cur) return;
  const actions = [...(cur.actions ?? []), action];
  saveCustom({ ...cur, actions, savedAt: new Date().toISOString() });
}

export function updateCustomMeta(id: string, patch: Partial<Pick<StoredCustom, "blueprint" | "stats" | "lastSeen" | "canSimulateSplit" | "done">>): void {
  const cur = loadCustom(id);
  if (!cur) return;
  saveCustom({ ...cur, ...patch, savedAt: new Date().toISOString() });
}

/** Share only template settings. A URL fragment is readable by anyone with the link. */
export function encodeSpecHash(bp: OnboardBlueprint): string {
  const compact: OnboardBlueprint = {
    ...bp,
    document_text: "",
    business_description: "",
    initial_requests: [],
  };
  const bytes = new TextEncoder().encode(JSON.stringify(compact));
  let bin = "";
  for (const b of bytes) bin += String.fromCharCode(b);
  return "#spec=" + btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

export function decodeSpecHash(hash: string): OnboardBlueprint | null {
  const m = /spec=([A-Za-z0-9_-]+)/.exec(hash || "");
  if (!m) return null;
  try {
    const pad = m[1].replace(/-/g, "+").replace(/_/g, "/") + "===".slice((m[1].length + 3) % 4);
    const bin = atob(pad);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    const parsed = JSON.parse(new TextDecoder().decode(bytes)) as OnboardBlueprint;
    return parsed && typeof parsed.company_name === "string" ? parsed : null;
  } catch {
    return null;
  }
}

function bytesToBase64Url(bytes: Uint8Array): string {
  let bin = "";
  for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

async function gzipBytes(bytes: Uint8Array): Promise<Uint8Array | null> {
  if (typeof CompressionStream === "undefined") return null;
  try {
    const cs = new CompressionStream("gzip");
    const writer = cs.writable.getWriter();
    void writer.write(bytes as unknown as BufferSource);
    void writer.close();
    const out = await new Response(cs.readable).arrayBuffer();
    return new Uint8Array(out);
  } catch {
    return null;
  }
}

const MAX_HEADER_LEN = 14_000;
let specCache: { key: string; val: string } | null = null;

/** Build a compact, validated X-Mycelium-Spec header value ("gz:<b64url>" or "raw:<b64url>") for stateless multi-instance sync. */
export async function encodeSpecHeader(entry: StoredCustom): Promise<string> {
  const key = JSON.stringify([entry.id, entry.initialBlueprint ?? entry.blueprint, entry.actions]);
  if (specCache && specCache.key === key) return specCache.val;

  const baseBp = entry.initialBlueprint ?? entry.blueprint;
  const actions = entry.actions ?? [];

  const pack = async (bp: OnboardBlueprint, acts: RecordedAction[]): Promise<string> => {
    const raw = new TextEncoder().encode(JSON.stringify({ blueprint: bp, actions: acts }));
    if (raw.length > 300) {
      const gz = await gzipBytes(raw);
      if (gz && gz.length < raw.length) return "gz:" + bytesToBase64Url(gz);
    }
    return "raw:" + bytesToBase64Url(raw);
  };

  const val = await pack(baseBp, actions);
  if (val.length > MAX_HEADER_LEN || actions.length > 100 ||
      new TextEncoder().encode(JSON.stringify({blueprint: baseBp, actions})).length > 65536) {
    throw new Error("This demo exceeds the restore limit. Your local data is intact. Export your records before starting a smaller demo.");
  }
  specCache = { key, val };
  return val;
}

