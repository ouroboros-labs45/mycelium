import type { BusEvent, ConveneBody, CouncilSession, CostSummary, DecisionDetail, DecisionRecord, EvolutionRecord, Forecast, MemoryCard, MemoryReads, OrgData, RouterSideBySide, Scoreboard, WhatIfBody, WhatIfResult } from "./types";

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

/** Which business the team page talks to: "" = the server's default, else api/b/<id>/… */
let biz = "";
export const setBusiness = (id: string) => { biz = id; };
const scoped = (p: string) => { const q = p.replace(/^\//, ""); return biz && /^api\/(org|decisions|events)/.test(q) ? q.replace(/^api\//, `api/b/${biz}/`) : q; };

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(scoped(path), {  // relative: works behind a /port/N/ prefix
    ...init,
    headers: init?.body ? { "content-type": "application/json" } : undefined,
  });
  if (!res.ok) {
    let msg = res.statusText;
    try { const j = await res.json(); msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail ?? j); } catch { /* not json */ }
    throw new ApiError(res.status, msg || `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

const post = <T,>(path: string, body: unknown = {}) => req<T>(path, { method: "POST", body: JSON.stringify(body) });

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
  seedWeek: () => post<{ ingested: number }>("/api/demo/seed-week", {}),
  reconcile: () => post<DecisionRecord[]>("/api/tasks", { kind: "payout.weekly_reconcile" }),
  evolution: () => req<EvolutionRecord[]>("/api/evolution"),
  approveEvolution: (id: string) => post<EvolutionRecord>(`/api/evolution/${id}/approve`),
  rejectEvolution: (id: string, reason: string) => post<EvolutionRecord>(`/api/evolution/${id}/reject`, { reason: reason || "no reason given" }),  // the API default says "owner reverted"
  revertEvolution: (id: string, reason: string) => post<EvolutionRecord>(`/api/evolution/${id}/revert`, { reason }),
  scoreboard: () => req<Scoreboard>("/api/referee/scoreboard"),
  backtest: (days: number) => post<Scoreboard>("/api/referee/backtest", { days }),
  council: () => req<CouncilSession[]>("/api/council"),
  convene: (body: ConveneBody) => post<{ session: CouncilSession | null }>("/api/council", body),
  whatif: (body: WhatIfBody) => post<WhatIfResult>("/api/whatif", body),
  /** 200 -> forecast, 404/anything else -> null (card hidden). */
  router: (outlet: string, day: string) => req<RouterSideBySide>(`/api/router/side-by-side?outlet_id=${encodeURIComponent(outlet)}&day=${encodeURIComponent(day)}`),
  story: () => post<{ steps: { id: string; title: string; ok: boolean; detail?: string; skipped?: boolean }[]; synthetic: boolean }>("/api/demo/story", {}),
  forecast: async (): Promise<Forecast | null> => {
    try { return await req<Forecast>("/api/forecast"); } catch { return null; }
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
