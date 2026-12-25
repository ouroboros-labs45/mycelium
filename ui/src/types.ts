export type Money = { amount: string; currency: string };
export type Residency = "IN" | "UAE" | "GLOBAL";
export type ApprovalStatus = "proposed" | "auto" | "pending" | "approved" | "rejected" | "denied" | "executed";
export type DialName = "SUGGEST" | "APPROVE" | "AUTO";

export interface Partition { id: string; kind: string; residency: Residency; parent_id: string | null }
export interface HumanTouchLine { id: string; description: string; rule: string; min_amount?: string | null }

export interface Cell {
  id: string;
  name: string;
  role: string;
  kind?: string;
  parent_id: string | null;
  partition_id: string;
  capabilities: string[];
  autonomy: Record<string, number>;
  status: string;
  model?: string | null;
  token_budget_daily?: number;
}

export interface OrgData {
  company: { id: string; name: string; synthetic: boolean };
  sim_time: string;
  cells: Cell[];
  partitions: Partition[];
  human_touch_lines: HumanTouchLine[];
}

export interface PolicyVerdict {
  verdict: "allow" | "require_approval" | "deny";
  executor: string;
  effective_autonomy: number;
  matched_line_ids: string[];
  reasons: string[];
}

export interface Outcome { source: string; values: Record<string, number>; observed_at?: string; note?: string; external_shocks?: unknown[] }

export interface DecisionRecord {
  id: string;
  cell_id: string;
  partition_id: string;
  decision_type: string;
  capability: string;
  proposed_action: {
    kind: string;
    params: Record<string, unknown>;
    amount: Money | null;
    draft: string | null;
    external_facing: boolean;
    reversible: boolean;
  };
  rationale: string;
  evidence_memory_ids: string[];
  routed_to: string;
  route_rationale?: string;
  policy: PolicyVerdict | null;
  approval_status: ApprovalStatus;
  approved_by: string | null;
  token_cost: number;
  cost_usd: number;
  actual_outcome: Outcome | null;
  created_at: string;
  resolved_at: string | null;
}

/** A dispute claim that exists only because another cell's memory said why the refund happened. */
export interface SharedClaim { order_id: string; claim_inr: string; reason: string; memory_id: string; author_cell_id: string }

export interface MemoryCard {
  id: string;
  kind: string;
  partition_id: string;
  residency: Residency;
  modality: string;
  synthetic: boolean;
  source_ref: string | null;
  content: string | null;
  content_preview?: string;
  content_truncated?: boolean;
}

export interface DecisionDetail { decision: DecisionRecord; evidence: MemoryCard[] }

export interface CostSummary { [cellId: string]: { tokens: number; cost_usd: number; decisions: number } }

export interface BusEvent {
  id: string;
  type: string;
  source_cell_id: string | null;
  partition_id: string | null;
  payload: Record<string, unknown>;
  sim_time: string;
  wall_time: string;
  seq: number;
}

export interface Driver {
  driver: string; kind: string; location: string; day: string;
  value: number; unit: string; real: boolean; source_ref: string; label: string; used: boolean;
}
/** proposed_action.params.route on a prep decision. */
export interface PrepRoute {
  acted_by: "world" | "baseline_stub";
  world_portions: number; baseline_portions: number | null;
  world_win_rate: number | null; samples: number; needed_win_rate: number; needed_samples: number;
}

export interface Forecast {
  decision: DecisionRecord;
  prediction: {
    source: string;
    outcomes: Record<string, number>;
    confidence: number;
    horizon_days?: number;
    drivers_used: string[];
    assumptions: string[];
    rationale?: string;
  };
  drivers: Driver[];
}

export interface Finding { order_id: string; kind: string; claim_inr: string | number; note?: string }

/* ---- org evolution (GET /api/evolution) ---- */
export interface EvolutionCheck { name: string; value: number; threshold: number; passed: boolean }
export interface CellMetrics {
  cell_id: string; tasks: number; task_clusters: Record<string, number>;
  approval_rate: number | null; override_rate: number | null; incidents: number;
  referee_rel_error: number | null; tokens: number; cost_usd: number; reward: number;
}
export interface EvolutionMetrics {
  window_start: string; window_end: string; cells: Record<string, CellMetrics>;
  org_tokens_per_day?: number; active_cells?: number;
}
export interface EvolutionRecord {
  id: string;
  kind: "cell.split" | "cell.merged" | string;
  axis?: string;
  rule_id: string;
  status: "applied" | "proposed" | "reverted" | string;
  subject_cell_ids: string[];
  result_cell_ids: string[];
  reason: string;
  checks: EvolutionCheck[];
  evidence_decision_ids: string[];
  evidence_memory_ids: string[];
  metrics_before?: EvolutionMetrics | null;
  metrics_after?: EvolutionMetrics | null;
  est_reward_gain?: number | null;
  est_added_cost_usd_per_day?: number | null;
  requires_owner?: boolean;
  approved_by?: string | null;
  reverts_id?: string | null;
  created_at?: string;
  applied_at?: string | null;
}

/* ---- referee scoreboard (GET /api/referee/scoreboard) ---- */
export interface ScoreRow {
  decision_type: string; sample_count: number; shocked_count: number;
  llm_mae: number | null; world_mae: number | null; world_win_rate: number | null;
  window_start?: string; window_end?: string;
}
export interface Scoreboard {
  scoreboard: { rows: Record<string, ScoreRow> };
  include_shocked: boolean;
  limits: string[];
  run?: Record<string, unknown>;
  calibration?: Calibration;
}
export interface Calibration {
  decision_type: string; n: number; source: string;
  points: { stated: number; key: string; observed: number | null }[];
  band: { stated: number; observed: number | null };
}

/* ---- what-if (POST /api/whatif) ---- */
export interface WhatIfBody {
  decision_type: "price.change" | "prep.quantity";
  outlet_id: string; day: string; horizon_days: number;
  knobs: Record<string, number | boolean | string>;
}
export interface WhatIfResult {
  prediction: Forecast["prediction"];
  drivers: Driver[];
  simulation?: { n_samples?: number; narrative?: string };
}

/* ---- council (GET/POST /api/council) ---- */
export interface CouncilPosition {
  cell_id: string; stance: string; argument: string;
  evidence_memory_ids: string[]; world_sim_id: string | null; round: number;
}
export interface CouncilSession {
  id: string; question: string; chair_cell_id: string; member_cell_ids: string[];
  positions: CouncilPosition[]; recommendation: string; dissent: string[];
  decision_id: string | null; status: "resolved" | "decided" | string;
  decision_status: string | null; max_rounds?: number; created_at?: string;
}
export interface ConveneBody { outlet_id: string; item: string; price_delta_pct: number; question?: string }

/* ---- router side-by-side (GET /api/router/side-by-side) ---- */
export interface RouterPrediction { source: string; outcomes: Record<string, number>; confidence: number; drivers_used: string[]; assumptions: string[]; rationale?: string }
export interface RouterSideBySide {
  decision_type: string; outlet_id: string; day: string;
  llm: RouterPrediction; world: RouterPrediction;
  route: { selected: string; mode: "llm_only" | "shadow" | "world_primary" | string; explored: boolean; rationale: string };
  scoreboard_row: { sample_count: number; world_win_rate: number | null; llm_mae: number | null; world_mae: number | null } | null;
  params: { promote_min_samples: number; promote_min_win_rate: number; demote_win_rate: number };
  note?: string;
}

/* ---- memory reads (GET /api/memory-reads) ---- */
export interface MemoryReadEdge {
  reader_cell_id: string;
  reader: string;
  author_cell_id: string | null;
  author: string;
  reads: number;
  distinct_items: number;
  kinds: string[];
  cross_cell: boolean;
}
export interface MemoryReadRecent {
  reader_cell_id: string;
  author_cell_id: string;
  memory_id: string;
  kind: string;
  op: string;
  sim_time: string;
}
export interface MemoryReads {
  edges: MemoryReadEdge[];
  recent_cross_cell: MemoryReadRecent[];
  totals: {
    reads: number;
    cross_cell_reads: number;
    ingest_reads: number;
    cross_cell_share: number;
  };
}
