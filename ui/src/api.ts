import { decodeSpecHash, loadCustom, saveCustom, type CustomStats, type OnboardBlueprint, type RecordedAction } from "./customStore";
import type { BusEvent, ConveneBody, CouncilSession, CostSummary, DecisionDetail, DecisionRecord, EvolutionRecord, Forecast, MemoryCard, MemoryReads, OrgData, RouterSideBySide, Scoreboard, WhatIfBody, WhatIfResult } from "./types";

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

/** Which business the page talks to: "" = default, biz = api/b/<id>/..., customId = api/c/<id>/... */
let biz = "";
let customId = "";
export const setBusiness = (id: string) => { biz = id; customId = ""; };
export const setCustomCompany = (id: string) => { customId = id; biz = ""; };
export const getCustomCompany = () => customId;

export const scopedUrl = (p: string) => {
  const q = p.replace(/^\//, "");
  if (customId && q.startsWith("api/") && !q.startsWith("api/custom/")) {
    return q.replace(/^api\//, `api/c/${customId}/`);
  }
  if (biz && q.startsWith("api/") && !q.startsWith("api/businesses") && !q.startsWith("api/sandbox") && !q.startsWith("api/custom")) {
    return q.replace(/^api\//, `api/b/${biz}/`);
  }
  return q;
};

let restoring: Promise<boolean> | null = null;
async function tryRestoreCustom(cid: string): Promise<boolean> {
  if (restoring) return restoring;
  restoring = (async () => {
    let saved = loadCustom(cid);
    if (!saved) {
      const fromHash = decodeSpecHash(location.hash);
      if (fromHash) {
        saved = { id: cid, blueprint: fromHash, actions: [], savedAt: new Date().toISOString() };
        saveCustom(saved);
      }
    }
    if (!saved) return false;
    try {
      const res = await fetch(`api/custom/${encodeURIComponent(cid)}/restore`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ blueprint: saved.initialBlueprint ?? saved.blueprint, actions: saved.actions ?? [] }),
      });
      return res.ok;
    } catch {
      return false;
    } finally {
      restoring = null;
    }
  })();
  return restoring;
}

async function req<T>(path: string, init?: RequestInit, allowRestore = true): Promise<T> {
  const res = await fetch(scopedUrl(path), {  // relative: works behind a /port/N/ prefix
    ...init,
    headers: init?.body ? { "content-type": "application/json" } : undefined,
  });
  if (res.status === 410 && customId && allowRestore && !path.includes("/api/custom/")) {
    const ok = await tryRestoreCustom(customId);
    if (ok) return req<T>(path, init, false);
  }
  if (!res.ok) {
    let msg = res.statusText;
    try { const j = await res.json(); msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail ?? j); } catch { /* not json */ }
    throw new ApiError(res.status, msg || `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

const post = <T,>(path: string, body: unknown = {}) => req<T>(path, { method: "POST", body: JSON.stringify(body) });

export interface CustomCatalogHelper {
  key: string;
  label: string;
  description: string;
  tracks: string[];
  requires_region: string | null;
  splittable: boolean;
  seasonal: boolean;
}

export interface CustomGrowthEvent {
  id: string;
  kind: "grew" | "no_growth";
  when: string;
  when_label: string;
  day: number;
  helper: string;
  helper_id: string;
  trigger: { what_arrived: string; task_kind: string; task_id: string };
  team_size_before: number;
  team_size: number;
  explanation: string;
}

export interface CustomRefitDiff {
  grown: string[];
  paused: string[];
  woken: string[];
  config_changed: boolean;
  paperwork_added: Record<string, number>;
}

export interface CustomCreateResponse {
  id: string;
  started_in_ms?: number;
  company: { id: string; name: string; business_kind: string; cities: string[]; synthetic: boolean; temporary: boolean };
  session: { id: string; expires_in_s: number; note: string };
  stats?: CustomStats;
  refit?: CustomRefitDiff;
  fitted: {
    fitted_from_user: string[];
    starter_examples: string[];
    dormant_not_needed: string[];
    can_simulate_split: boolean;
    parsed_counts: Record<string, number>;
    growth: {
      mode: string;
      team_at_start: { id: string; name: string; status: string }[];
      team_now: { id: string; name: string; status: string }[];
      events: CustomGrowthEvent[];
      not_started: string[];
      note: string;
    };
  };
  blueprint: OnboardBlueprint;
}

export const api = {
  org: () => req<OrgData>("/api/org"),
  costs: () => req<CostSummary>("/api/costs"),
  costBackends: () => req<Record<string, { calls: number; tokens: number; cost_usd: number }>>("/api/costs/backends"),
  decisions: () => req<DecisionRecord[]>("/api/decisions"),
  decisionsSlim: () => req<DecisionRecord[]>("/api/decisions?slim=1"),
  decisionsAll: () => req<DecisionRecord[]>("/api/decisions?limit=2000"),
  decision: (id: string) => req<DecisionDetail>(`/api/decisions/${id}`),
  memory: (id: string, asPartition: string) => req<MemoryCard>(`/api/memory/${id}?as_partition=${encodeURIComponent(asPartition)}`),
  memoryReads: () => req<MemoryReads>("/api/memory-reads"),
  events: (since: number) => req<BusEvent[]>(`/api/events?since=${since}&limit=500`),
  approve: (id: string) => post<DecisionRecord>(`/api/decisions/${id}/approve`),
  reject: (id: string, reason: string) => post<DecisionRecord>(`/api/decisions/${id}/reject`, { reason }),
  dial: (cellId: string, capability: string, level: string, reason: string) =>
    post(`/api/cells/${cellId}/dial`, { capability, level, reason }),
  pauseCell: (cellId: string, reason: string) =>
    post<{ cell: unknown; evolution: EvolutionRecord }>(`/api/cells/${cellId}/pause`, { reason }),
  resumeCell: (cellId: string) =>
    post<{ cell: unknown; evolution: EvolutionRecord }>(`/api/cells/${cellId}/resume`, {}),
  seedWeek: () => post<{ ingested: number }>("/api/demo/seed-week", {}),
  reconcile: () => post<DecisionRecord[]>("/api/tasks", { kind: "payout.weekly_reconcile" }),
  evolution: () => req<EvolutionRecord[]>("/api/evolution"),
  approveEvolution: (id: string) => post<EvolutionRecord>(`/api/evolution/${id}/approve`),
  rejectEvolution: (id: string, reason: string) => post<EvolutionRecord>(`/api/evolution/${id}/reject`, { reason: reason || "no reason given" }),
  revertEvolution: (id: string, reason: string) => post<EvolutionRecord>(`/api/evolution/${id}/revert`, { reason }),
  scoreboard: () => req<Scoreboard>("/api/referee/scoreboard"),
  backtest: (days: number) => post<Scoreboard>("/api/referee/backtest", { days }),
  council: () => req<CouncilSession[]>("/api/council"),
  convene: (body: ConveneBody) => post<{ session: CouncilSession | null }>("/api/council", body),
  whatif: (body: WhatIfBody) => post<WhatIfResult>("/api/whatif", body),
  router: (outlet: string, day: string) => req<RouterSideBySide>(`/api/router/side-by-side?outlet_id=${encodeURIComponent(outlet)}&day=${encodeURIComponent(day)}`),
  story: () => post<{ steps: { id: string; title: string; ok: boolean; detail?: string; skipped?: boolean }[]; synthetic: boolean }>("/api/demo/story", {}),
  forecast: async (): Promise<Forecast | null> => {
    try { return await req<Forecast>("/api/forecast"); } catch { return null; }
  },
  custom: {
    catalog: () => req<{ helpers: CustomCatalogHelper[]; defaults: Record<string, string[]>; demo_notice: string }>("/api/custom/catalog"),
    create: (bp: OnboardBlueprint) => post<CustomCreateResponse>("/api/custom/create", bp),
    restore: (cid: string, blueprint: OnboardBlueprint, actions: RecordedAction[]) =>
      post<CustomCreateResponse>(`/api/custom/${encodeURIComponent(cid)}/restore`, { blueprint, actions }),
    summary: (cid: string) => req<CustomCreateResponse>(`/api/custom/${encodeURIComponent(cid)}/summary`),
    update: async (cid: string, blueprint: OnboardBlueprint, extra_document_text = ""): Promise<CustomCreateResponse> => {
      const run = () => fetch(`api/custom/${encodeURIComponent(cid)}`, {
        method: "PATCH",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ blueprint, extra_document_text }),
      });
      let res = await run();
      if (res.status === 410) {
        const ok = await tryRestoreCustom(cid);
        if (ok) res = await run();
      }
      if (!res.ok) {
        let msg = res.statusText;
        try { const j = await res.json(); msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail ?? j); } catch { /* ignore */ }
        throw new ApiError(res.status, msg || `HTTP ${res.status}`);
      }
      return res.json() as Promise<CustomCreateResponse>;
    },
    simulateWeek: (cid: string) => post<{ changed: boolean; record_id?: string; headline: string; detail?: string }>(`/api/custom/${encodeURIComponent(cid)}/simulate-week`, {}),
    remove: (cid: string) => req<{ closed: boolean }>(`/api/custom/${encodeURIComponent(cid)}`, { method: "DELETE" }),
  },
};

/** `?mock=1` renders the Prediction card from this when no real forecast exists yet. */
export const MOCK_FORECAST: Forecast = {
  decision: {
    id: "dec_mock", cell_id: "cell_prep_forecaster", partition_id: "branch:hyd-banjara", decision_type: "prep.quantity",
    capability: "prep.set_quantities", rationale: "", evidence_memory_ids: [], routed_to: "world", policy: null,
    approval_status: "pending", approved_by: null, token_cost: 0, cost_usd: 0, actual_outcome: null,
    created_at: new Date().toISOString(), resolved_at: null,
    proposed_action: { kind: "prep.set_quantities", amount: null, draft: null, external_facing: false, reversible: true,
      params: { outlet_id: "hyd-banjara", day: "2026-12-22", biryani_portions: 596 } },
  },
  prediction: {
    source: "world", confidence: 0.6, horizon_days: 1, drivers_used: ["cricket.ind_match"],
    outcomes: { portions_p10: 485, portions_p50: 560, portions_p90: 639, prep_portions: 596, capacity_portions: 702, stockout_prob: 0.27, waste_kg_if_prep_p50: 16.4, waste_cost_inr_if_prep_p50: 2912.6 },
    assumptions: ["Base volume is an assumed figure for a SYNTHETIC company"],
  },
  drivers: [
    { driver: "cricket.ind_match", kind: "cricket", location: "hyderabad", day: "2026-12-22", value: 1, unit: "flag", real: true, source_ref: "mock", label: "India match tonight", used: true },
    { driver: "agmarknet.onion", kind: "mandi_price", location: "hyderabad", day: "2026-12-22", value: 25, unit: "INR/kg", real: false, source_ref: "ASSUMED placeholder", label: "agmarknet.onion", used: true },
    { driver: "calendar.feast", kind: "festival", location: "hyderabad", day: "2026-12-22", value: 0, unit: "flag", real: true, source_ref: "none", label: "calendar.feast", used: false },
  ],
};
