/** Browser-local storage for temporary custom demo companies (CRUD list, refresh, Vercel cold-start recovery, and last-seen monitoring). */

export type BusinessKind = "restaurant" | "travel" | "shop";
export type RegionCode = "IN" | "UAE" | "SA";

export interface OnboardBlueprint {
  company_name: string;
  business_kind: BusinessKind;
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
    /* ignore storage quota / private mode failures */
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
  const actions = [...(cur.actions ?? []), action].slice(-100);
  saveCustom({ ...cur, actions, savedAt: new Date().toISOString() });
}

export function updateCustomMeta(id: string, patch: Partial<Pick<StoredCustom, "blueprint" | "stats" | "lastSeen" | "canSimulateSplit">>): void {
  const cur = loadCustom(id);
  if (!cur) return;
  saveCustom({ ...cur, ...patch, savedAt: new Date().toISOString() });
}

/** Compact portable URL hash (#spec=...) so a private link can rebuild a company on another browser without a server DB. */
export function encodeSpecHash(bp: OnboardBlueprint): string {
  const compact: OnboardBlueprint = {
    ...bp,
    document_text: bp.document_text.length <= 1500 ? bp.document_text : "",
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
