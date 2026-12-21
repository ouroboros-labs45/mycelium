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
  policy: PolicyVerdict | null;
  approval_status: ApprovalStatus;
  approved_by: string | null;
  token_cost: number;
  cost_usd: number;
  actual_outcome: Outcome | null;
  created_at: string;
  resolved_at: string | null;
}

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
