/** Browser-local storage for temporary custom demo companies (enables refresh & Vercel cold-start recovery). */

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

export interface RecordedAction {
  kind: "approve" | "reject" | "dial" | "revert" | "approve_evo" | "reject_evo" | "simulate_week";
  target_id?: string;
  cell_id?: string;
  decision_type?: string;
  capability?: string;
  level?: string;
  reason?: string;
}

export interface StoredCustom {
  id: string;
  blueprint: OnboardBlueprint;
  actions: RecordedAction[];
  canSimulateSplit?: boolean;
  savedAt: string;
}

const PREFIX = "mycelium_custom_v1:";
const LAST_KEY = "mycelium_custom_last_v1";

export function saveCustom(entry: StoredCustom): void {
  try {
    localStorage.setItem(PREFIX + entry.id, JSON.stringify(entry));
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

export function loadLastCustom(): StoredCustom | null {
  try {
    const id = localStorage.getItem(LAST_KEY);
    return id ? loadCustom(id) : null;
  } catch {
    return null;
  }
}

export function clearCustom(id: string): void {
  try {
    localStorage.removeItem(PREFIX + id);
    if (localStorage.getItem(LAST_KEY) === id) localStorage.removeItem(LAST_KEY);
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
