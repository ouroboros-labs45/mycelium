// Engine-contract types for Mycelium next (docs/ui-contract.md).
// Every number rendered on screen comes directly from these contract shapes — no invented figures.

export type SampleId = "vendor" | "repair" | "distributor";
export type Currency = "KES" | "AED" | "GBP" | "INR" | string;
export type MoneyMap = Record<string, number>; // ISO currency -> integer minor units

export type Kind = "late_in" | "late_out" | "unpaid_in" | "unpaid_out" | "paid_late" | "fee";

export type Provenance = "REAL" | "TEST MODE" | "CONCEPT" | "PREPARED EARLIER BY AI";

export interface SampleMeta {
  id: SampleId;
  name: string;
  blurb: string;
  size: string;
  currency: Currency;
  as_of: string;
  date_style: string;
  agreed_fees?: Record<string, number>;
  planted?: string[];
}

export interface FileView {
  name: string;
  kind: "deliveries" | "bills" | "fees" | "unknown";
  direction: string;
  rows: number;
  currency: Currency;
  date_style: string;
  agreed_rate: number | null;
  skipped_count: number;
}

export interface CatchRow {
  id: string; // e.g. "invoices.csv:263"
  uid: string; // e.g. "r-invoices-csv-263"
  path: string;
  finding_uid: string;
  kind: Kind;
  helper: string;
  who: string;
  branch: string;
  item: string;
  ref: string;
  money: number | null; // minor units
  currency: Currency;
  days: number | null;
  promised: string | null;
  arrived: string | null;
  still_open: boolean;
  expected_fee: number | null;
  charged_fee: number | null;
  rate: number | null;
  line: string;
  sum_text: string;
  file: string;
  line_no: number;
}

export interface ContractFinding {
  uid: string;
  path: string;
  kind: Kind;
  who: string;
  helper: string;
  helper_uid: string;
  claim: string;
  money: MoneyMap;
  money_text: string;
  count: number;
  open_count: number;
  days_max: number;
  sum_text: string;
  next_step: { decision_uid: string; path: string; job_id: string; what: string };
  weight: number;
  row_uids: string[];
}

export interface HeadlinePart {
  kind: "unpaid_in" | "fee";
  label: string;
  count: number;
  money: MoneyMap;
}

export interface RewindHeadline {
  money: MoneyMap;
  money_text: string;
  sum_text: string;
  currencies: string[];
  note: string;
  parts: HeadlinePart[];
}

export interface KindTotal {
  kind: Kind;
  count: number;
  money: MoneyMap;
}

export interface Change {
  op: "changed" | "removed" | "added";
  before: string[];
  after: string[];
}

export interface Lesson {
  rule: string;
  value: string;
  because: string;
  correction: number;
}

export interface ContractDecision {
  uid: string;
  path: string;
  finding_uid: string;
  helper_uid: string;
  job: {
    id: string;
    kind: Kind;
    helper: string;
    base_helper: string;
    work: string;
    who: string;
    branch: string;
    currency: Currency;
    money: number; // minor units
    count: number;
    refs: string[];
    catch_ids: string[];
    days: number;
    open_count: number;
  };
  channel: string;
  to: string;
  text: string;
  action: string;
  level: 0 | 1 | 2 | 3;
  level_name: string;
  would: string;
  watch_only: boolean;
  writer: "template";
  changed_by: Lesson[];
  changes: Change[];
  sum_text: string;
  source_uids: string[];
}

export interface LastCorrection {
  correction: number;
  job_id: string;
  verdict: string;
  reason: string;
  summary: string;
  drafts_changed: {
    decision_uid: string;
    path: string;
    who: string;
    level_before: string;
    level_after: string;
    changes: Change[];
    because: string[];
  }[];
}

export interface Ladder {
  lane: string;
  helper: string;
  kind: Kind;
  level: 0 | 1 | 2 | 3;
  name: string;
  streak: number;
  can_promote: boolean;
  ceiling: number;
  history: string[];
}

export interface WorkPayload {
  jobs_total: number;
  judged: number;
  done: boolean;
  as_of: string;
  drafts: ContractDecision[];
  first_helper: {
    helper_uid: string;
    path: string;
    name: string;
    why: string;
    target: { finding_uid: string; path: string; claim: string; decision_uid: string } | null;
    may: string[];
    never: string[];
    others: { helper_uid: string; name: string }[];
  } | null;
  last_correction: LastCorrection | null;
  ladders: Ladder[];
  lessons: Record<string, Lesson[]>;
}

export interface ContractHelper {
  uid: string;
  path: string;
  name: string;
  parent: string;
  jobs: number;
  open_jobs: number;
  rows: number;
  workload: number;
  money: MoneyMap;
  kinds: Kind[];
  scorecard: {
    judged: number;
    approved: number;
    edited: number;
    rejected: number;
    rate_ok: number | null;
  };
  trust: Ladder[];
  trust_steps: string[];
  limits: {
    may: string[];
    never: string[];
    act_alone: string;
  };
  payslip: {
    drafts_judged: number;
    sent_as_written: number;
    fixed_by_you: number;
    binned: number;
    money_in_its_drafts: MoneyMap;
    note: string;
  };
  asleep: boolean;
}

export interface ProposalEvidence {
  correction: number;
  verdict: string;
  who: string;
  note: string;
}

export interface ContractProposal {
  key: string;
  parent: string;
  dim: "kind" | "branch";
  value: string;
  kind: string;
  name: string;
  why: string;
  group_bad: number;
  group_judged: number;
  rest_bad: number;
  rest_judged: number;
  evidence: ProposalEvidence[];
}

export interface ContractSplit {
  key: string;
  parent: string;
  dim: "kind" | "branch";
  value: string;
  name: string;
}

export interface GrowPayload {
  helpers: ContractHelper[];
  scores: {
    helper: string;
    parent: string;
    judged: number;
    approved: number;
    edited: number;
    rejected: number;
    rate_ok: number;
    money: MoneyMap;
    kinds: Record<string, { judged: number; bad: number }>;
  }[];
  proposals: ContractProposal[];
  splits: ContractSplit[];
  ladders: Ladder[];
}

export interface BriefItem {
  text: string;
  sources: string[];
  action: string;
  waits_for: string;
}

export interface SessionCorrection {
  job_id: string;
  kind: Kind;
  helper: string;
  who: string;
  branch: string;
  verdict: "approve" | "edit" | "reject";
  draft: string;
  final: string;
  reason: string;
}

export interface SampleBundle {
  status: {
    ok: boolean;
    model: {
      status: "off" | "live";
      provider: string;
      model: string;
      note: string;
      data_use: string;
    };
  };
  meta: SampleMeta;
  rewind: {
    as_of: string;
    business: FileView[];
    checked: Record<string, number>;
    clean: Record<string, number>;
    totals: KindTotal[];
    headline: RewindHeadline;
    top: string[];
    findings: ContractFinding[];
    catches: CatchRow[];
  };
  brief: BriefItem[];
  dream_meta: { seed: number; runs: number };
  session_corrections: SessionCorrection[];
  work_before_split: WorkPayload;
  work_after_split: WorkPayload;
  grow_before_split: GrowPayload;
  grow_after_split: GrowPayload;
  inbox_mode: string;
}

export type DecisionState = "waiting" | "approved" | "rejected";
