// Mycelium next: the stateless /api/next/* routes. Every call carries the files, the answers and the history.

export type Kind = "late_in" | "late_out" | "unpaid_in" | "unpaid_out" | "paid_late" | "fee";
export type Money = Record<string, number>;

export interface Source { file: string; line: number; cells: string[] }
export interface Catch {
  id: string; kind: Kind; helper: string; who: string; branch: string; item: string; ref: string;
  money: number | null; currency: string; days: number | null; promised: string | null; arrived: string | null;
  still_open: boolean; expected_fee: number | null; charged_fee: number | null; rate: number | null; line: string; source: Source;
}
export interface Column { index: number; heading: string; role: string | null; how: string }
export interface FileView {
  name: string; kind: string; direction: string; rows: number; currency: string; currency_how: string; date_style: string;
  agreed_rate: number | null; columns: Column[]; errors: string[]; skipped: string[]; skipped_count: number;
}
export interface Question { id: string; file: string; text: string; options: string[]; default: string; why: string }
export interface Meta { id?: string; name?: string; size?: string; blurb?: string; files?: string[]; as_of?: string; planted?: string[] }
export interface RewindOut {
  business: FileView[]; questions: Question[]; errors: string[]; meta: Meta; as_of: string | null;
  catches: Catch[]; totals: { kind: Kind; count: number; money: Money }[];
  checked: Record<string, number>; clean: Record<string, number>;
}
export interface Job {
  id: string; kind: Kind; helper: string; base_helper: string; work: string; who: string; branch: string; currency: string;
  money: number; count: number; refs: string[]; catch_ids: string[]; days: number; open_count: number;
}
export interface Lesson { rule: string; value: string; because: string; correction: number }
export interface Draft {
  job: Job; channel: string; to: string; text: string; action: string; changed_by: Lesson[]; level: number; level_name: string;
  would: string; writer: string; watch_only: boolean; ai_note?: string;
}
export interface Ladder { lane: string; helper: string; kind: string; level: number; name: string; streak: number; can_promote: boolean; ceiling: number }
export interface Correction {
  job_id: string; kind: string; helper: string; who: string; branch: string;
  verdict: "approve" | "edit" | "reject"; draft: string; final: string; reason: string; at?: number;
}
export interface WorkOut { jobs_total: number; judged: number; drafts: Draft[]; ladders: Ladder[]; lessons: Record<string, Lesson[]> }
export interface Score { helper: string; parent: string; judged: number; approved: number; edited: number; rejected: number; rate_ok: number; money: Money; kinds: Record<string, { judged: number; bad: number }> }
export interface Proposal {
  key: string; parent: string; dim: string; value: string; kind: string; name: string; why: string;
  group_bad: number; group_judged: number; rest_bad: number; rest_judged: number;
  evidence: { correction: number; verdict: string; who: string; note: string }[];
}
export interface Split { parent: string; dim: string; value: string; name: string; kind: string }
export interface GrowOut { scores: Score[]; proposals: Proposal[]; splits: Split[] }
export interface DreamOut {
  seed: number; runs: number; as_of: string; shock: string;
  fixes: { kind: string; file: string; line: number; note: string }[];
  links: { id: string; cause: string; effect: string; times: number; of: number; base_rate: number; lift: number; strength: string; sources: string[] }[];
  local: { helper: string; area: string; weekly: number[]; next4_p10: number; next4_median: number; next4_p90: number; money_at_risk: Money; early_sign: string; action: string; sources: string[] }[];
  tracks: { name: string; label: string; runs: number; what_causes_it: string; early_sign: string; action: string; numbers: Record<string, number>; sources: string[] }[];
  backtest: { series: string; hidden_weeks: number; actual: number[]; dream_median: number[]; simple_guess: number[]; dream_error: number; simple_error: number; winner: string; note: string }[];
  brief: { text: string; sources: string[]; action: string; waits_for: string }[];
  dropped?: { text: string; reason: string }[];
  not_known: string[];
}
export interface InboxOut {
  mode: string;
  messages: { id: string; channel: "whatsapp" | "instagram" | "email"; sender: string; text: string; at: string }[];
  readings: { message_id: string; about: string; matched_record: string; suspicious: string[]; reply: string; sends: string; actions_taken: string[] }[];
  permissions: Record<string, { channel: string; route: string; needs: string[]; limits: string[]; status: string }>;
}
export interface Status { ok: boolean; model: { status: string; note?: string; provider?: string; model?: string; data_use?: string; reason?: string;
  limits?: { per_visitor: string; daily: number; used_today: number; resets: string; scope: string } } }
export interface Reworded { ok: boolean; text: string; writer: string; model: string; reason: string; dropped: { text: string; reason: string }[] }
export interface Prepared { generated_at: string; model: string; tool?: string; items: { job_id: string; source_ids: string[]; template_text: string; ai_text: string; kept: boolean; dropped: unknown[] }[] }
export interface Unplaced { clause: string; sentence: string; reason: string }
export interface Understanding {
  observations: { category: string; evidence: string; count: number | null }[];
  suggestions: { queue: string; action: string; evidence: string; question: string }[];
  unplaced: string[]; unplaced_detail: Unplaced[]; engine: string;
}

export interface Session {
  files: { name: string; text: string }[];
  sample: string;
  answers: Record<string, string>;
  corrections: Correction[];
  splits: Split[];
  refused: { key: string; bad: number }[];
  promotions: { lane: string; level: number }[];
  owner: string;
  limit?: number | null;
}

const BASE = "/api/next";

async function call<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(BASE + path, body === undefined ? undefined : {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
  });
  if (!res.ok) {
    let msg = res.statusText;
    try { const j = await res.json(); msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail); } catch { /* not json */ }
    throw new Error(msg || `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  samples: () => call<Meta[]>("/samples"),
  sample: (id: string) => call<{ meta: Meta; files: { name: string; text: string }[] }>(`/samples/${id}`),
  rewind: (s: Session) => call<RewindOut>("/rewind", s),
  work: (s: Session) => call<WorkOut>("/work", s),
  grow: (s: Session) => call<GrowOut>("/grow", s),
  dream: (s: Session) => call<DreamOut>("/dream", s),
  inbox: (s: Session) => call<InboxOut>("/inbox", s),
  status: () => call<Status>("/status"),
  reword: (s: Session, job_id: string) => call<Reworded>("/reword", { ...s, job_id }),
  prepared: (id: string) => call<Prepared | null>(`/prepared/${id}`).catch(() => null),
  understand: async (description: string): Promise<Understanding> => {
    const res = await fetch("/api/custom/understand", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ description }) });
    if (!res.ok) throw new Error(`The finder said ${res.status}`);
    return res.json();
  },
};

export function money(minor: number | null | undefined, cur: string): string {
  if (minor == null) return "";
  const v = minor / 100;
  const sym: Record<string, string> = { GBP: "£", EUR: "€", USD: "$", INR: "₹" };
  const n = v.toLocaleString("en-GB", { minimumFractionDigits: Math.abs(v) >= 1000 ? 0 : 2, maximumFractionDigits: Math.abs(v) >= 1000 ? 0 : 2 });
  return sym[cur] ? `${sym[cur]}${n}` : `${cur} ${n}`;
}

export function moneys(m: Money): string {
  const parts = Object.entries(m).filter(([, v]) => v).map(([c, v]) => money(v, c));
  return parts.length ? parts.join(" + ") : "no money";
}

export const KIND_WORDS: Record<Kind, { title: string; short: string }> = {
  late_in: { title: "Suppliers who came late", short: "late in" },
  late_out: { title: "Orders you delivered late", short: "late out" },
  unpaid_in: { title: "Money still owed to you", short: "owed to you" },
  unpaid_out: { title: "Bills you haven't paid", short: "you owe" },
  paid_late: { title: "Paid, but late", short: "paid late" },
  fee: { title: "Fees above what was agreed", short: "overcharged" },
};
