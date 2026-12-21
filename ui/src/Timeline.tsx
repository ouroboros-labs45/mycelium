import { useState } from "react";
import type { BusEvent, Cell } from "./types";
import { fmtClock, fmtInr, short, summarizePayload } from "./format";
import { Card, Chip, Empty, Skeleton } from "./ui";

const GROUPS: Record<string, (t: string) => boolean> = {
  all: () => true,
  decisions: (t) => t.startsWith("decision.") || t.startsWith("outcome.") || t.startsWith("policy."),
  tasks: (t) => t.startsWith("task."),
  memory: (t) => t.startsWith("memory."),
  cost: (t) => t.startsWith("cost."),
};

function tone(t: string): string {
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

export function Timeline({ events, cells, error, onOpenDecision }: {
  events?: BusEvent[]; cells: Cell[]; error: string | null; onOpenDecision: (id: string) => void;
}) {
  const [group, setGroup] = useState<keyof typeof GROUPS>("all");
  const rows = (events ?? []).filter((e) => GROUPS[group](e.type)).slice(0, 120);
  const cellName = (id: string | null) => (id ? cells.find((c) => c.id === id)?.name ?? id : "—");
  return (
    <Card title="Timeline" className="timeline"
      right={<div className="filters">{Object.keys(GROUPS).map((g) => (
        <button key={g} className={`pill ${group === g ? "on" : ""}`} onClick={() => setGroup(g as keyof typeof GROUPS)}>{g}</button>))}</div>}>
      {!events ? (error ? <Empty>Can't load events: {error}</Empty> : <Skeleton lines={5} />) :
        rows.length === 0 ? <Empty>{events.length === 0 ? "No events yet." : `No ${group} events.`}</Empty> : (
        <ol className="events">
          {rows.map((e) => {
            const did = typeof e.payload.decision_id === "string" ? e.payload.decision_id : null;
            return (
              <li key={e.seq} className={did ? "clickable" : ""} onClick={did ? () => onOpenDecision(did) : undefined}>
                <span className="t mono">{fmtClock(e.wall_time)}</span>
                <Chip tone={tone(e.type)}>{e.type}</Chip>
                <span className="who">{cellName(e.source_cell_id)}</span>
                <span className="what">{short(describe(e), 110)}</span>
              </li>
            );
          })}
        </ol>
      )}
      <p className="foot dim">live · polling every 3s{events ? ` · ${events.length} events` : ""}</p>
    </Card>
  );
}
