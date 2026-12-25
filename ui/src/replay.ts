import type { BusEvent, Cell } from "./types";
import { fmtInr, humanize, short } from "./format";

const LEVEL: Record<string, number> = { SUGGEST: 0, APPROVE: 1, AUTO: 2 };

export const KEY_TYPES = new Set(["cell.split", "cell.merged", "cell.retired", "cell.hibernated", "cell.woken", "council.opened", "council.resolved", "control.changed", "evolution.proposed"]);
export const isKey = (e: BusEvent) => KEY_TYPES.has(e.type);

type P = Record<string, unknown>;
const strs = (v: unknown): string[] => (Array.isArray(v) ? v.filter((x): x is string => typeof x === "string") : []);

/** The EvolutionRecord an event carries. FEDERATE and WAKE nest it under `evolution`; the others are the record. */
export const evoRecord = (e: BusEvent): P => ((e.payload as P).evolution ?? e.payload) as P;
const isFederate = (e: BusEvent) => e.type === "control.changed" && (e.payload as P).kind === "federate";
/** An applied restructure (a plain dial change is control.changed too, but is not one). */
export const isEvoEvent = (e: BusEvent) =>
  ["cell.split", "cell.merged", "cell.retired", "cell.hibernated", "cell.woken"].includes(e.type) || isFederate(e);
/** Cells that did not exist before this event. */
const born = (e: BusEvent) => (e.type === "cell.split" || isFederate(e) ? strs(evoRecord(e).result_cell_ids) : []);

/** Org graph as it stood after event `seq` (events ascending by seq). Cells that a later split creates are hidden; dials are rewound. */
export function cellsAt(current: Cell[], events: BusEvent[], seq: number): Cell[] {
  const created = new Set<string>();
  for (const e of events) born(e).forEach((id) => created.add(id));
  const alive = new Set(current.filter((c) => !created.has(c.id)).map((c) => c.id));
  const autonomy = new Map(current.map((c) => [c.id, { ...c.autonomy }]));
  // walk forward to compute which cells exist at seq
  for (const e of events) {
    if (e.seq > seq) break;
    const p = e.payload as P;
    born(e).forEach((id) => alive.add(id));
    if (e.type === "cell.merged") {
      const keep = new Set(strs(p.result_cell_ids));
      strs(p.subject_cell_ids).forEach((id) => { if (!keep.has(id) && created.has(id)) alive.delete(id); });
    } else if (e.type === "cell.retired" && typeof e.source_cell_id === "string") alive.delete(e.source_cell_id);
  }
  // walk backward to rewind dials changed after seq
  for (let i = events.length - 1; i >= 0 && events[i].seq > seq; i--) {
    const e = events[i];
    if (e.type !== "control.changed" || !e.source_cell_id) continue;
    const p = e.payload as P;
    const from = LEVEL[String(p.from)];
    const a = autonomy.get(e.source_cell_id);
    if (a && typeof p.capability === "string" && from !== undefined) a[p.capability] = from;
  }
  return current.filter((c) => alive.has(c.id)).map((c) => ({ ...c, autonomy: autonomy.get(c.id) ?? c.autonomy }));
}

/** decision id -> seq of its first decision.* event (proposal). */
export function proposedSeq(events: BusEvent[]): Map<string, number> {
  const m = new Map<string, number>();
  for (const e of events) {
    const id = (e.payload as P).decision_id;
    if (typeof id === "string" && e.type.startsWith("decision.") && !m.has(id)) m.set(id, e.seq);
  }
  return m;
}

const article = (w: string) => (/^[aeiou]/i.test(w) ? "an" : "a");

/** One short human sentence per event. */
export function sentence(e: BusEvent, name: (id: string | null) => string): string {
  const p = e.payload as P;
  const who = name(e.source_cell_id);
  const amt = (p.amount as { amount?: string } | null | undefined)?.amount;
  const dtype = typeof p.decision_type === "string" ? p.decision_type : "decision";
  const noun = humanize(dtype.split(".").pop() ?? dtype);
  switch (e.type) {
    case "decision.proposed": return `${who} proposed ${article(noun)} ${noun}${amt ? ` of ${fmtInr(amt)}` : ""}`;
    case "decision.approved": return `Approved: ${humanize(dtype)}${amt ? ` of ${fmtInr(amt)}` : ""} (${who})`;
    case "decision.rejected": return `Owner rejected ${article(noun)} ${noun}${amt ? ` of ${fmtInr(amt)}` : ""} from ${who}`;
    case "decision.executed": return `${who} executed ${article(noun)} ${noun}${amt ? ` of ${fmtInr(amt)}` : ""}`;
    case "task.received": return `${who} received a ${(p.task as { kind?: string } | undefined)?.kind ?? "task"}`;
    case "outcome.observed": return `Real outcome observed for ${humanize(dtype)}`;
    case "memory.written": return `Memory written: ${p.kind ?? "item"} → ${p.partition_id ?? "?"}`;
    case "cost.recorded": return `${who} spent ${Number(p.tokens_in ?? 0) + Number(p.tokens_out ?? 0)} tokens (${p.purpose ?? "LLM call"})`;
    case "cell.split": {
      const subj = strs(p.subject_cell_ids).map(name).join(", ");
      const kids = strs(p.result_cell_ids).map((id) => name(id).replace(/^.*·\s*/, "")).join(" + ");
      const m = /owner overr\w+.*?up (\d+) pts/i.exec(String(p.reason ?? ""));
      return `SPLIT: ${subj} → ${kids}${m ? ` (owner overrides up ${m[1]} pts)` : p.rule_id ? ` (${p.rule_id})` : ""}`;
    }
    case "cell.merged": return `MERGE: ${strs(p.subject_cell_ids).map(name).join(" + ")} → ${strs(p.result_cell_ids).map(name).join(", ") || "parent"}`;
    case "cell.retired": return `RETIRED: ${who}`;
    case "cell.hibernated": return `HIBERNATE: ${who} went to sleep for the off season`;
    case "cell.woken": return `WAKE: ${who} woke up to take a new task`;
    case "control.changed": if (isFederate(e)) {
      const r = evoRecord(e);
      return `FEDERATE: ${strs(r.subject_cell_ids).map(name).join(", ")} → local ${strs(r.result_cell_ids).map(name).join(", ")}`;
    }
    return `Dial: ${who} · ${p.capability} ${String(p.from).toLowerCase()} → ${String(p.to).toLowerCase()} (${p.by ?? "owner"})`;
    case "evolution.proposed": return p.rejected
      ? `Restructure declined: ${strs(p.subject_cell_ids).map(name).join(", ") || who} (${p.rule_id ?? "rule"})`
      : `Restructure proposed: ${strs(p.subject_cell_ids).map(name).join(", ") || who} (${p.rule_id ?? "rule"}) — waiting on owner`;
    case "council.opened": return `Council opened: ${p.question ?? ""}`;
    case "council.resolved": return `Council resolved: ${short(String(p.recommendation ?? ""), 140)}`;
    default: return `${e.type} · ${who}`;
  }
}
