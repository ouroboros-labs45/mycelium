import { useState } from "react";
import type { BusEvent, Cell } from "./types";
import { fmtClock, fmtInr, short, summarizePayload } from "./format";
import { Card, Chip, Empty, Skeleton } from "./ui";
import { evoLabel, evoTone } from "./EvolutionPanel";
import { evoRecord, isEvoEvent } from "./replay";


const GROUPS: Record<string, (t: string, e: BusEvent) => boolean> = {
  all: () => true,
  decisions: (t) => t.startsWith("decision.") || t.startsWith("outcome.") || t.startsWith("policy."),
  tasks: (t) => t.startsWith("task."),
  memory: (t) => t.startsWith("memory."),
  cost: (t) => t.startsWith("cost."),
  evolution: (_t, e) => isEvoEvent(e),
};

function tone(e: BusEvent): string {
  const t: string = e.type;
  if (isEvoEvent(e)) return "violet";
  if (t.includes("denied") || t.includes("rejected") || t.startsWith("policy")) return "red";
  if (t.startsWith("decision.executed") || t.includes("approved")) return "green";
  if (t.startsWith("decision")) return "blue";
  if (t.startsWith("task")) return "teal";
  if (t.startsWith("cost")) return "amber";
  return "neutral";
}

function describe(e: BusEvent): string {
  const p = e.payload as Record<string, unknown>;
  switch (e.type) {
    case "task.received": return `${(p.task as { kind?: string } | undefined)?.kind ?? "task"} → ${p.routed_to_name ?? p.routed_to ?? "?"}`;
    case "cost.recorded": return `${p.model} · ${Number(p.tokens_in ?? 0) + Number(p.tokens_out ?? 0)} tokens · ${p.purpose ?? ""}`;
    case "memory.written": return `${p.kind} → ${p.partition_id}`;
    default:
      if (String(e.type).startsWith("decision.")) {
        const amt = (p.amount as { amount?: string } | null | undefined)?.amount;
        return [p.decision_type, p.status, amt ? fmtInr(amt) : null].filter(Boolean).join(" · ");
      }
      return summarizePayload(p);
  }
}

function evoInfo(e: BusEvent, cellName: (id: string | null) => string) {
  const p = evoRecord(e) as { id?: string; status?: string; subject_cell_ids?: string[]; result_cell_ids?: string[]; rule_id?: string };
  const subj = (p.subject_cell_ids ?? []).map(cellName).join(", ");
  const res = (p.result_cell_ids ?? []).map(cellName).join(", ");
  return { id: p.id, status: p.status ?? "", text: `${subj} → ${res || "—"} · ${p.rule_id ?? ""} · ${p.status ?? ""}` };
}

export function Timeline({ events, cells, error, onOpenDecision, onOpenEvolution, replaySeq }: {
  replaySeq?: number | null;
  events?: BusEvent[]; cells: Cell[]; error: string | null; onOpenDecision: (id: string) => void; onOpenEvolution: (id: string) => void;
}) {
  const [group, setGroup] = useState<keyof typeof GROUPS>("all");
  const rows = (events ?? []).filter((e) => GROUPS[group](e.type, e)).slice(0, 120);
  const cellName = (id: string | null) => (id ? cells.find((c) => c.id === id)?.name ?? id : "—");
  const evoEvents = (events ?? []).filter(isEvoEvent);
  return (
    <Card title="Timeline" className="timeline"
      right={<div className="filters">{Object.keys(GROUPS).map((g) => (
        <button key={g} className={`pill ${group === g ? "on" : ""}`} onClick={() => setGroup(g as keyof typeof GROUPS)}>{g}</button>))}</div>}>
      {!events ? (error ? <Empty>Can't load events: {error}</Empty> : <Skeleton lines={5} />) :
        rows.length === 0 ? <Empty>{events.length === 0 ? "No events yet." : `No ${group} events.`}</Empty> : (
        <>
        {evoEvents.length > 0 && (
          <div className="evo-strip" aria-label="Evolution">
            <span className="evo-strip-l">Evolution</span>
            {evoEvents.map((e) => {
              const i = evoInfo(e, cellName);
              return (
                <button key={e.seq} className="evo-pill" disabled={!i.id} onClick={() => i.id && onOpenEvolution(i.id)} title={i.text}>
                  <Chip tone={evoTone(i.status, String(evoRecord(e).kind ?? ""))}>{evoLabel(String(evoRecord(e).kind ?? e.type))}</Chip> {fmtClock(e.wall_time)} · {cellName(e.source_cell_id)}
                </button>
              );
            })}
          </div>
        )}
        <ol className="events">
          {rows.map((e) => {
            const did = typeof e.payload.decision_id === "string" ? e.payload.decision_id : null;
            const evo = isEvoEvent(e) ? evoInfo(e, cellName) : null;
            const open = evo?.id ? () => onOpenEvolution(evo.id!) : did ? () => onOpenDecision(did) : undefined;
            return (
              <li key={e.seq} className={`${open ? "clickable" : ""} ${evo ? "evo-row" : ""}`} onClick={open}>
                <span className="t mono">{fmtClock(e.wall_time)}</span>
                <Chip tone={tone(e)}>{e.type}</Chip>
                <span className="who">{cellName(e.source_cell_id)}</span>
                <span className="what">{short(evo ? evo.text : describe(e), 110)}</span>
              </li>
            );
          })}
        </ol>
        </>
      )}
      <p className="foot dim">{replaySeq != null ? `replay · up to event #${replaySeq}` : "live · polling every 3s"}{events ? ` · ${events.length} events` : ""}</p>
    </Card>
  );
}
