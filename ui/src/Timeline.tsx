import { helperName, plainText, placeName } from "./plain";
import { useMemo, useState } from "react";
import type { BusEvent, Cell } from "./types";
import { fmtClock, fmtInr, short, summarizePayload } from "./format";
import { Card, Chip, Dot, Empty, Skeleton, Tabs, type TabItem } from "./ui";
import { evoRecord, isEvoEvent } from "./replay";

const GROUPS: Record<string, (t: string, e: BusEvent) => boolean> = {
  all: () => true,
  decisions: (t) => t.startsWith("decision.") || t.startsWith("outcome.") || t.startsWith("policy."),
  tasks: (t) => t.startsWith("task."),
  memory: (t) => t.startsWith("memory."),
  cost: (t) => t.startsWith("cost."),
  evolution: (_t, e) => isEvoEvent(e),
};

const GROUP_ITEMS: TabItem<keyof typeof GROUPS>[] = [
  { value: "all", label: "All" },
  { value: "decisions", label: "Decisions" },
  { value: "tasks", label: "Tasks" },
  { value: "memory", label: "Shared notes" },
  { value: "cost", label: "Cost" },
  { value: "evolution", label: "Team changes" },
];

type LaneId = "Payouts" | "Kitchen" | "Customer" | "Owner";
const LANES: LaneId[] = ["Payouts", "Kitchen", "Customer", "Owner"];

function laneOf(e: BusEvent, cellName: string): LaneId {
  const t = e.type;
  const hay = `${e.source_cell_id ?? ""} ${e.partition_id ?? ""} ${cellName}`.toLowerCase();
  if (
    t.includes("approved") ||
    t.includes("rejected") ||
    t.includes("pending") ||
    t === "control.changed" ||
    t.startsWith("council.") ||
    hay.includes("council")
  ) {
    return "Owner";
  }
  if (hay.includes("kitchen") || hay.includes("prep") || hay.includes("forecast")) return "Kitchen";
  if (hay.includes("customer") || hay.includes("rating") || hay.includes("support")) return "Customer";
  return "Payouts";
}

function signalOf(e: BusEvent): { tone: "accent" | "wait" | "redline" | "memory" | "idle"; css: string; chipTone: string } {
  const t = e.type;
  if (isEvoEvent(e) || t.startsWith("memory.")) return { tone: "memory", css: "var(--color-memory)", chipTone: "violet" };
  if (t.includes("denied") || t.includes("rejected") || t.startsWith("policy.")) return { tone: "redline", css: "var(--color-redline)", chipTone: "red" };
  if (t.includes("pending") || t.includes("proposed") || t === "control.changed" || t.startsWith("council.")) {
    return { tone: "wait", css: "var(--color-wait)", chipTone: "amber" };
  }
  if (t.startsWith("decision.executed") || t.includes("approved") || t.startsWith("task.")) {
    return { tone: "accent", css: "var(--color-accent)", chipTone: "green" };
  }
  return { tone: "idle", css: "var(--color-idle)", chipTone: "neutral" };
}

function plainType(t: string): string {
  const s = t.replace(/[._]/g, " ").replace("evolution", "team change").replace("council", "team review").replace("memory", "shared note").trim();
  return s ? s[0].toUpperCase() + s.slice(1) : t;
}

function describe(e: BusEvent): string {
  const p = e.payload as Record<string, unknown>;
  switch (e.type) {
    case "task.received":
      return `${(p.task as { kind?: string } | undefined)?.kind ?? "task"} → ${p.routed_to_name ?? p.routed_to ?? "?"}`;
    case "cost.recorded":
      return `${p.model} · ${Number(p.tokens_in ?? 0) + Number(p.tokens_out ?? 0)} tokens · ${p.purpose ?? ""}`;
    case "memory.written":
      return `${p.kind} → ${placeName(String(p.partition_id ?? ""))}`;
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

function hourFraction(iso: string | undefined | null): number | null {
  if (!iso) return null;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return null;
  return (d.getHours() + d.getMinutes() / 60 + d.getSeconds() / 3600) / 24;
}

function simDayLabel(events?: BusEvent[]): string | undefined {
  const first = events?.[0];
  if (!first) return undefined;
  const d = new Date(first.sim_time || first.wall_time);
  if (Number.isNaN(d.getTime())) return undefined;
  const day = d.toLocaleDateString("en-GB", { day: "2-digit", month: "short" });
  return `${day} · example day`;
}

const SVG_W = 1340;
const SVG_H = 112;
const X_LEFT = 76;
const X_RIGHT = 1316;
const LANE_Y = [16, 38, 60, 82];
const TICKS = [0, 3, 6, 9, 12, 15, 18, 21, 24];

export function Timeline({
  events,
  cells,
  error,
  onOpenDecision,
  onOpenEvolution,
  replaySeq,
}: {
  replaySeq?: number | null;
  events?: BusEvent[];
  cells: Cell[];
  error: string | null;
  onOpenDecision: (id: string) => void;
  onOpenEvolution: (id: string) => void;
}) {
  const [group, setGroup] = useState<keyof typeof GROUPS>("all");
  const [hoverEv, setHoverEv] = useState<BusEvent | null>(null);
  const cellName = (id: string | null) => (id ? helperName(cells.find((c) => c.id === id)?.name) || id : "—");
  const rows = (events ?? []).filter((e) => GROUPS[group](e.type, e)).slice(0, 120);

  const { dots, nowX } = useMemo(() => {
    const list = (events ?? []).slice(0, 400);
    if (list.length === 0) return { dots: [] as { e: BusEvent; x: number; y: number; color: string }[], nowX: X_RIGHT };
    const times = list.map((e) => new Date(e.sim_time || e.wall_time).getTime()).filter((t) => !Number.isNaN(t));
    const minT = times.length ? Math.min(...times) : 0;
    const maxT = times.length ? Math.max(...times) : 0;
    const spanMs = maxT - minT;
    const useDayAxis = spanMs <= 24 * 3600 * 1000 && spanMs > 60 * 1000;

    const seqMin = Math.min(...list.map((e) => e.seq));
    const seqMax = Math.max(...list.map((e) => e.seq));
    const seqSpan = Math.max(1, seqMax - seqMin);

    const mapped = list.map((e) => {
      let frac: number;
      if (useDayAxis) {
        frac = hourFraction(e.sim_time || e.wall_time) ?? ((e.seq - seqMin) / seqSpan);
      } else if (spanMs > 60 * 1000) {
        const t = new Date(e.sim_time || e.wall_time).getTime();
        frac = Number.isNaN(t) ? 0.5 : (t - minT) / spanMs;
      } else {
        frac = (e.seq - seqMin) / seqSpan;
      }
      const x = X_LEFT + Math.max(0, Math.min(1, frac)) * (X_RIGHT - X_LEFT);
      const lane = laneOf(e, cellName(e.source_cell_id));
      const y = LANE_Y[LANES.indexOf(lane)];
      return { e, x, y, color: signalOf(e).css };
    });

    const latestX = mapped.length > 0 ? Math.max(...mapped.map((d) => d.x)) : X_RIGHT;
    return { dots: mapped, nowX: latestX };
  }, [events, cells]);

  const handleOpen = (e: BusEvent) => {
    const evo = isEvoEvent(e) ? evoInfo(e, cellName) : null;
    if (evo?.id) { onOpenEvolution(evo.id); return; }
    const did = typeof e.payload.decision_id === "string" ? e.payload.decision_id : null;
    if (did) onOpenDecision(did);
  };

  const daySub = simDayLabel(events);

  return (
    <Card
      title="Timeline"
      sub={daySub}
      className="timeline"
      flush
      right={
        <div className="legend" aria-label="Legend">
          <span className="legend-item"><Dot tone="accent" />acted</span>
          <span className="legend-item"><Dot tone="wait" />needs you</span>
          <span className="legend-item"><Dot tone="memory" />shared notes</span>
        </div>
      }
      foot={
        <span>
          {replaySeq != null ? `replay · up to event #${replaySeq}` : "live · updates every 3 seconds"}
          {events ? ` · ${events.length} events` : ""}
        </span>
      }
    >
      {!events ? (
        error ? <Empty>Can't load events: {error}</Empty> : <Skeleton lines={3} />
      ) : events.length === 0 ? (
        <Empty>Nothing has happened yet.</Empty>
      ) : (
        <>
          <div className="tl-svg-wrap">
            <svg className="tl-svg" viewBox={`0 0 ${SVG_W} ${SVG_H}`} role="img" aria-label="Event timeline lanes">
              {LANES.map((lane, idx) => (
                <g key={lane}>
                  <text x={0} y={LANE_Y[idx] + 4} className="tl-lane-lbl">{lane}</text>
                  <line
                    x1={X_LEFT}
                    y1={LANE_Y[idx]}
                    x2={X_RIGHT}
                    y2={LANE_Y[idx]}
                    className="tl-grid"
                    vectorEffect="non-scaling-stroke"
                  />
                </g>
              ))}
              {TICKS.map((h) => {
                const x = X_LEFT + (h / 24) * (X_RIGHT - X_LEFT);
                return (
                  <text key={h} x={x} y={106} textAnchor="middle" className="tl-tick-lbl">
                    {String(h).padStart(2, "0")}:00
                  </text>
                );
              })}
              <line x1={nowX} y1={4} x2={nowX} y2={92} className="tl-now" vectorEffect="non-scaling-stroke" />
              {dots.map(({ e, x, y, color }) => {
                const clickable = isEvoEvent(e) || typeof e.payload.decision_id === "string";
                return (
                  <circle
                    key={e.seq}
                    cx={x}
                    cy={y}
                    r={hoverEv?.seq === e.seq ? 4.5 : 3}
                    fill={color}
                    className={clickable ? "tl-dot" : undefined}
                    onMouseEnter={() => setHoverEv(e)}
                    onMouseLeave={() => setHoverEv((cur) => (cur?.seq === e.seq ? null : cur))}
                    onClick={() => handleOpen(e)}
                  >
                    <title>{`${fmtClock(e.sim_time || e.wall_time)} · ${cellName(e.source_cell_id)} · ${plainType(e.type)}`}</title>
                  </circle>
                );
              })}
            </svg>
            {hoverEv && (
              <div className="tl-tip" role="status">
                <span className="mono-sm dim">{fmtClock(hoverEv.sim_time || hoverEv.wall_time)}</span>
                <Chip tone={signalOf(hoverEv).chipTone} title={hoverEv.type}>{plainType(hoverEv.type)}</Chip>
                <span className="cell-name">{cellName(hoverEv.source_cell_id)}</span>
                <span className="dim">
                  {short(isEvoEvent(hoverEv) ? evoInfo(hoverEv, cellName).text : describe(hoverEv), 100)}
                </span>
              </div>
            )}
          </div>

          <details className="tl-details">
            <summary className="tl-summary">
              <span>All events · {events.length}</span>
              <span className="sub">Expand event log</span>
            </summary>
            <div className="tl-list-bar">
              <Tabs items={GROUP_ITEMS} value={group} onChange={setGroup} label="Filter event list" />
            </div>
            <div className="tl-list-wrap">
              {rows.length === 0 ? (
                <Empty>No {group === "evolution" ? "team change" : group === "memory" ? "shared note" : group} events.</Empty>
              ) : (
                <table className="tbl tbl-sm tbl-tl">
                  <thead>
                    <tr>
                      <th>Time</th>
                      <th>Event</th>
                      <th title="cell">Helper</th>
                      <th>Detail</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((e) => {
                      const did = typeof e.payload.decision_id === "string" ? e.payload.decision_id : null;
                      const evo = isEvoEvent(e) ? evoInfo(e, cellName) : null;
                      const open = evo?.id ? () => onOpenEvolution(evo.id!) : did ? () => onOpenDecision(did) : undefined;
                      const sig = signalOf(e);
                      return (
                        <tr key={e.seq} className={open ? "row" : undefined} onClick={open}>
                          <td className="mono-sm dim nowrap">{fmtClock(e.sim_time || e.wall_time)}</td>
                          <td className="nowrap"><Chip tone={sig.chipTone} title={e.type}>{plainType(e.type)}</Chip></td>
                          <td className="nowrap cell-name">{cellName(e.source_cell_id)}</td>
                          <td className="sec">{plainText(short(evo ? evo.text : describe(e), 110))}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              )}
            </div>
          </details>
        </>
      )}
    </Card>
  );
}
