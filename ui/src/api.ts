import { decodeSpecHash, encodeSpecHeader, loadCustom, saveCustom, type CaseReport, type Understanding, type CustomStats, type OnboardBlueprint, type RecordedAction, type StoredCustom } from "./customStore";
import { keepAnswer, withAnswers } from "./answers";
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

function customIdForUrl(url: string): string | null {
  const m1 = /^api\/c\/([A-Za-z0-9_-]+)/.exec(url);
  if (m1) return m1[1];
  const m2 = /^api\/custom\/([A-Za-z0-9_-]+)(?:\/(summary|simulate-week|update))?$/.exec(url);
  if (m2 && m2[1] !== "understand" && m2[1] !== "trace" && m2[1] !== "preview" && m2[1] !== "catalog" && m2[1] !== "create") return m2[1];
  return null;
}

function getOrSeedStored(cid: string): StoredCustom | null {
  let saved = loadCustom(cid);
  if (!saved && cid === customId) {
    const fromHash = decodeSpecHash(location.hash);
    if (fromHash) {
      saved = { id: cid, initialBlueprint: fromHash, blueprint: fromHash, actions: [], savedAt: new Date().toISOString() };
      saveCustom(saved);
    }
  }
  return saved;
}

async function specHeadersFor(url: string, method = "GET"): Promise<Record<string, string>> {
  if (method.toUpperCase() === "DELETE") return {};
  const cid = customIdForUrl(url);
  if (!cid) return {};
  const saved = getOrSeedStored(cid);
  if (!saved) return {};
  if (method.toUpperCase() !== "GET" && saved.actions.length >= 100) {
    throw new Error("This demo reached 100 actions. Start a new demo to continue. Your history has been preserved.");
  }
  return { "X-Mycelium-Spec": await encodeSpecHeader(saved) };
}

async function fetchScopedRaw(path: string, init?: RequestInit): Promise<Response> {
  const url = scopedUrl(path);
  const method = init?.method ?? "GET";
  const extra = await specHeadersFor(url, method);
  const headers: Record<string, string> = { ...extra };
  if (init?.body) headers["content-type"] = "application/json";
  return fetch(url, { ...init, headers: Object.keys(headers).length ? headers : undefined });
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetchScopedRaw(path, init);
  if (!res.ok) {
    let msg = res.statusText;
    try { const j = await res.json(); msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail ?? j); } catch { /* not json */ }
    throw new ApiError(res.status, msg || `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

const post = <T,>(path: string, body: unknown = {}) => req<T>(path, { method: "POST", body: JSON.stringify(body) });
type Answered = DecisionRecord | EvolutionRecord;
const listed = async <T extends Answered>(path: string) => { const all = await req<T[]>(path); return customId ? all : withAnswers(all); };
const answer = async <T extends Answered>(path: string, body?: unknown) => { const r = await post<T>(path, body); return customId ? r : keepAnswer(r); };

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

export interface DashboardBundle {
  org: OrgData;
  decisions: DecisionRecord[];
  costs: CostSummary;
  evolution: EvolutionRecord[];
  memory_reads: MemoryReads;
  events: BusEvent[];
}

export const api = {
  payoutCount: () => req<{ count: number | null }>("/api/payout/order-count"),
  fetchScoped: fetchScopedRaw,
  dashboard: (sinceSeq = 0) => req<DashboardBundle>(`/api/dashboard?since_seq=${sinceSeq}`),
  org: () => req<OrgData>("/api/org"),
  costs: () => req<CostSummary>("/api/costs"),
  costBackends: () => req<Record<string, { calls: number; tokens: number; cost_usd: number }>>("/api/costs/backends"),
  decisions: () => listed<DecisionRecord>("/api/decisions"),
  decisionsSlim: () => listed<DecisionRecord>("/api/decisions?slim=1"),
  decisionsAll: () => listed<DecisionRecord>("/api/decisions?limit=2000"),
  decision: async (id: string) => {
    const d = await req<DecisionDetail>(`/api/decisions/${id}`);
    return customId ? d : { ...d, decision: withAnswers([d.decision])[0] };
  },
  memory: (id: string, asPartition: string) => req<MemoryCard>(`/api/memory/${id}?as_partition=${encodeURIComponent(asPartition)}`),
  memoryReads: () => req<MemoryReads>("/api/memory-reads"),
  events: (since: number) => req<BusEvent[]>(`/api/events?since=${since}&limit=500`),
  approve: (id: string) => answer<DecisionRecord>(`/api/decisions/${id}/approve`),
  reject: (id: string, reason: string) => answer<DecisionRecord>(`/api/decisions/${id}/reject`, { reason }),
  dial: (cellId: string, capability: string, level: string, reason: string) =>
    post(`/api/cells/${cellId}/dial`, { capability, level, reason }),
  pauseCell: (cellId: string, reason: string) =>
    post<{ cell: unknown; evolution: EvolutionRecord }>(`/api/cells/${cellId}/pause`, { reason }),
  resumeCell: (cellId: string) =>
    post<{ cell: unknown; evolution: EvolutionRecord }>(`/api/cells/${cellId}/resume`, {}),
  seedWeek: () => post<{ ingested: number }>("/api/demo/seed-week", {}),
  reconcile: () => post<DecisionRecord[]>("/api/tasks", { kind: "payout.weekly_reconcile" }),
  evolution: () => listed<EvolutionRecord>("/api/evolution"),
  approveEvolution: (id: string) => answer<EvolutionRecord>(`/api/evolution/${id}/approve`),
  rejectEvolution: (id: string, reason: string) => answer<EvolutionRecord>(`/api/evolution/${id}/reject`, { reason: reason || "no reason given" }),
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
    understand: (description: string) => post<Understanding>("/api/custom/understand", {description}),
    trace: (csv: string, dates: string, today: string) => post<CaseReport>("/api/custom/trace", {csv, dates, today}),
    preview: (document_text: string) => post<{
      work: {queue: string; action: string; due: string}[];
      invoices: {client_name: string; amount: number; due: string}[];
      errors: string[]; regions: string[]; counts: Record<string, number>;
    }>("/api/custom/preview", { document_text }),
    catalog: () => req<{ helpers: CustomCatalogHelper[]; defaults: Record<string, string[]>; demo_notice: string }>("/api/custom/catalog"),
    create: (bp: OnboardBlueprint) => post<CustomCreateResponse>("/api/custom/create", bp),
    restore: (cid: string, blueprint: OnboardBlueprint, actions: RecordedAction[]) =>
      post<CustomCreateResponse>(`/api/custom/${encodeURIComponent(cid)}/restore`, { blueprint, actions }),
    summary: (cid: string) => req<CustomCreateResponse>(`/api/custom/${encodeURIComponent(cid)}/summary`),
    update: (cid: string, blueprint: OnboardBlueprint, extra_document_text = "") =>
      req<CustomCreateResponse>(`/api/custom/${encodeURIComponent(cid)}`, {
        method: "PATCH",
        body: JSON.stringify({ blueprint, extra_document_text }),
      }),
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
