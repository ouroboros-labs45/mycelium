import { helperName, ruleShown, placeName } from "./plain";
import { useEffect, useMemo, useRef, useState } from "react";
import type { Cell, DecisionRecord, EvolutionRecord, MemoryReads, OrgData } from "./types";
import { fmtNum, humanize } from "./format";
import { Card, Dot, Empty, JudgeDetails, Skeleton, Tag, type DotTone } from "./ui";
import { evoLabel } from "./EvolutionPanel";

const NODE_W = 106;
const NODE_H = 104;
const COL_GAP = 6;
const ROW_GAP = 72;
const PAD_X = 20;
const PAD_TOP = 16;

interface NodePos {
  cell: Cell;
  x: number;
  y: number;
  depth: number;
}

function layoutTree(roots: Cell[], kids: Map<string | null, Cell[]>): { nodes: NodePos[]; width: number; height: number } {
  // Compute subtree leaf widths so siblings never overlap
  const subW = new Map<string, number>();
  const measure = (c: Cell): number => {
    const ch = kids.get(c.id) ?? [];
    if (ch.length === 0) {
      subW.set(c.id, NODE_W);
      return NODE_W;
    }
    const sum = ch.reduce((acc, k) => acc + measure(k), 0) + (ch.length - 1) * COL_GAP;
    const w = Math.max(NODE_W, sum);
    subW.set(c.id, w);
    return w;
  };
  roots.forEach(measure);

  const nodes: NodePos[] = [];
  let maxDepth = 0;

  const place = (c: Cell, left: number, depth: number) => {
    maxDepth = Math.max(maxDepth, depth);
    const w = subW.get(c.id) ?? NODE_W;
    const x = left + (w - NODE_W) / 2;
    const y = PAD_TOP + depth * (NODE_H + ROW_GAP);
    nodes.push({ cell: c, x, y, depth });

    const ch = kids.get(c.id) ?? [];
    if (ch.length > 0) {
      const childrenTotal = ch.reduce((acc, k) => acc + (subW.get(k.id) ?? NODE_W), 0) + (ch.length - 1) * COL_GAP;
      let curX = left + (w - childrenTotal) / 2;
      for (const k of ch) {
        place(k, curX, depth + 1);
        curX += (subW.get(k.id) ?? NODE_W) + COL_GAP;
      }
    }
  };

  let curLeft = PAD_X;
  for (const r of roots) {
    place(r, curLeft, 0);
    curLeft += (subW.get(r.id) ?? NODE_W) + COL_GAP * 2;
  }

  const totalW = Math.max(640, curLeft - COL_GAP * 2 + PAD_X);
  const totalH = PAD_TOP + (maxDepth + 1) * NODE_H + maxDepth * ROW_GAP + 48;
  return { nodes, width: totalW, height: totalH };
}

function orthoPath(x1: number, y1: number, x2: number, y2: number): string {
  if (Math.abs(x1 - x2) < 1) return `M ${x1} ${y1} V ${y2}`;
  const midY = y1 + (y2 - y1) * 0.48;
  const r = Math.min(8, Math.abs(x2 - x1) / 2, Math.abs(midY - y1), Math.abs(y2 - midY));
  const dx = x2 > x1 ? r : -r;
  return `M ${x1} ${y1} V ${midY - r} Q ${x1} ${midY} ${x1 + dx} ${midY} H ${x2 - dx} Q ${x2} ${midY} ${x2} ${midY + r} V ${y2}`;
}

function cellDotTone(
  cell: Cell,
  decisions: DecisionRecord[] | undefined,
  changedIds: Set<string>,
  newIds: Set<string>,
): DotTone {
  if (changedIds.has(cell.id)) return "memory";
  if (newIds.has(cell.id)) return "accent";
  const mine = (decisions ?? []).filter((d) => d.cell_id === cell.id);
  if (mine.some((d) => d.policy?.verdict === "deny" || d.approval_status === "denied")) return "redline";
  if (mine.some((d) => d.approval_status === "pending")) return "wait";
  if (cell.status !== "active") return "idle";
  if (mine.some((d) => d.approval_status === "executed" || d.approval_status === "auto" || d.approval_status === "approved")) {
    return "accent";
  }
  const hasAutoOrApprove = Object.values(cell.autonomy).some((v) => v >= 1);
  return hasAutoOrApprove ? "accent" : "idle";
}

export function OrgGraph({
  org,
  error,
  decisions,
  evolution,
  memoryReads,
  selectedEvo,
  selectedCellId,
  onSelectCell,
  onOpenEvolution,
  hl,
  replayLabel,
}: {
  org?: OrgData;
  error: string | null;
  decisions?: DecisionRecord[];
  evolution?: EvolutionRecord[];
  memoryReads?: MemoryReads;
  selectedEvo?: EvolutionRecord;
  selectedCellId?: string | null;
  onSelectCell?: (cellId: string) => void;
  onOpenEvolution: (id: string) => void;
  hl?: Set<string>;
  replayLabel?: string;
}) {
  const { edgeByResult, proposedRecs, changedIds, newIds } = useMemo(() => {
    const edge = new Map<string, EvolutionRecord>();
    const prop: EvolutionRecord[] = [];
    const changed = new Set<string>();
    const created = new Set<string>();
    for (const r of evolution ?? []) {
      if (r.status === "proposed") {
        prop.push(r);
      } else if (r.status === "applied") {
        r.subject_cell_ids.forEach((id) => changed.add(id));
        r.result_cell_ids.forEach((id) => {
          created.add(id);
          edge.set(id, r);
        });
      } else {
        r.result_cell_ids.forEach((id) => edge.set(id, r));
      }
    }
    return { edgeByResult: edge, proposedRecs: prop, changedIds: changed, newIds: created };
  }, [evolution]);

  const { roots, kids } = useMemo(() => {
    const m = new Map<string | null, Cell[]>();
    const all = org?.cells ?? [];
    const uaeParts = new Set((org?.partitions ?? []).filter((p) => p.residency === "UAE").map((p) => p.id));
    const crossEdge = (memoryReads?.edges ?? []).find((e) => e.cross_cell && e.author_cell_id);

    for (const c of all) {
      const list = m.get(c.parent_id) ?? [];
      list.push(c);
      m.set(c.parent_id, list);
    }

    // Order siblings so cross-cell memory partners sit side-by-side (clean non-crossing arc)
    // and UAE residency cells sit on the right edge inside their dashed box.
    for (const [pid, list] of m.entries()) {
      if (list.length <= 2) continue;
      const ordered = [...list].sort((a, b) => {
        const aUae = uaeParts.has(a.partition_id) ? 1 : 0;
        const bUae = uaeParts.has(b.partition_id) ? 1 : 0;
        if (aUae !== bUae) return aUae - bUae;
        if (crossEdge) {
          const aMem = a.id === crossEdge.reader_cell_id ? 0 : a.id === crossEdge.author_cell_id ? 1 : 2;
          const bMem = b.id === crossEdge.reader_cell_id ? 0 : b.id === crossEdge.author_cell_id ? 1 : 2;
          if (aMem !== bMem) return aMem - bMem;
        }
        return 0;
      });
      m.set(pid, ordered);
    }

    const r = all.filter((c) => !c.parent_id || !all.some((x) => x.id === c.parent_id));
    return { roots: r, kids: m };
  }, [org, memoryReads]);

  const layout = useMemo(() => layoutTree(roots, kids), [roots, kids]);
  const posById = useMemo(() => new Map(layout.nodes.map((n) => [n.cell.id, n])), [layout.nodes]);

  // UAE residency bounding boxes
  const uaeBoxes = useMemo(() => {
    if (!org) return [];
    const uaePartitions = new Set(org.partitions.filter((p) => p.residency === "UAE").map((p) => p.id));
    const uaeNodes = layout.nodes.filter((n) => uaePartitions.has(n.cell.partition_id));
    if (uaeNodes.length === 0) return [];
    const minX = Math.min(...uaeNodes.map((n) => n.x)) - 10;
    const minY = Math.min(...uaeNodes.map((n) => n.y)) - 10;
    const maxX = Math.max(...uaeNodes.map((n) => n.x + NODE_W)) + 10;
    const maxY = Math.max(...uaeNodes.map((n) => n.y + NODE_H)) + 28;
    return [{ x: minX, y: minY, w: maxX - minX, h: maxY - minY }];
  }, [org, layout.nodes]);

  // First cross-cell memory link between two visible nodes
  const memLink = useMemo(() => {
    const edge = (memoryReads?.edges ?? []).find(
      (e) => e.cross_cell && e.author_cell_id && posById.has(e.author_cell_id) && posById.has(e.reader_cell_id),
    );
    if (!edge || !edge.author_cell_id) return null;
    const a = posById.get(edge.author_cell_id)!;
    const b = posById.get(edge.reader_cell_id)!;
    const x1 = a.x + NODE_W / 2;
    const y1 = a.y + NODE_H;
    const x2 = b.x + NODE_W / 2;
    const y2 = b.y + NODE_H;
    const dropY = Math.max(y1, y2) + 26;
    const d = `M ${x1} ${y1} V ${dropY - 6} Q ${x1} ${dropY} ${x1 + (x2 > x1 ? 6 : -6)} ${dropY} H ${x2 + (x2 > x1 ? -6 : 6)} Q ${x2} ${dropY} ${x2} ${dropY - 6} V ${y2}`;
    const kind = edge.kinds[0] ? humanize(edge.kinds[0]) : "shared";
    return { d, lx: (x1 + x2) / 2, ly: dropY + 16, label: `used its notes · ${kind.replace(/_/g, " ")}` };
  }, [memoryReads, posById]);

  const partitionCount = org ? new Set(org.cells.map((c) => c.partition_id)).size : 0;
  const activeEvo = selectedEvo ?? evolution?.[0];

  const sublabel = (c: Cell) => {
    const part = org?.partitions.find((p) => p.id === c.partition_id);
    if (part?.residency === "UAE") return placeName(c.partition_id);
    const afterTasks = activeEvo?.metrics_after?.cells?.[c.id]?.tasks;
    if (newIds.has(c.id) && afterTasks != null) return `${afterTasks} tasks`;
    return placeName(c.partition_id);
  };

  return (
    <Card
      title="Team"
      sub={org ? `${org.cells.length} helpers · ${partitionCount} data areas` : undefined}
      flush
      right={
        <div className="legend">
          {replayLabel && <Tag className="tag-memory">{replayLabel}</Tag>}
          <span className="legend-item"><Dot tone="accent" />acting</span>
          <span className="legend-item"><Dot tone="wait" />waiting on you</span>
          <span className="legend-item"><Dot tone="redline" />blocked by a rule</span>
          <span className="legend-item"><Dot tone="memory" />changed</span>
        </div>
      }
      foot={
        activeEvo ? (
          <JudgeDetails>
            <div className="kv-inline">
            {activeEvo.metrics_before?.active_cells != null && activeEvo.metrics_after?.active_cells != null && (
              <span>
                Active helpers{" "}
                <span className="mono-sm t-accent">
                  {activeEvo.metrics_before.active_cells} → {activeEvo.metrics_after.active_cells}
                </span>
              </span>
            )}
            {activeEvo.metrics_before?.org_tokens_per_day != null && (
              <span>
                AI usage per day{" "}
                <span className="mono-sm" style={{ color: "var(--color-text)" }}>
                  {fmtNum(activeEvo.metrics_before.org_tokens_per_day)} →{" "}
                  {activeEvo.metrics_after?.org_tokens_per_day != null
                    ? fmtNum(activeEvo.metrics_after.org_tokens_per_day)
                    : "—"}
                </span>
              </span>
            )}
            <span className="mono-sm" title={activeEvo.id}>{"#" + activeEvo.id.slice(-4)}</span>
</div>
          </JudgeDetails>
        ) : (
          <span>The setting controls how much a helper may do alone. Your rules can still cap it.</span>
        )
      }
    >
      {!org ? (
        error ? <Empty>Can't reach the API: {error}</Empty> : <Skeleton lines={4} />
      ) : roots.length === 0 ? (
        <Empty>No helpers yet.</Empty>
      ) : (
        <>
          <ul className="org-list" aria-label="Helpers">
            {(() => {
              const TONE_WORD: Record<string, string> = { accent: "acting", wait: "waiting on you", redline: "blocked by a rule", memory: "changed" };
              const out: JSX.Element[] = [];
              const walk = (c: Cell, depth: number) => {
                const tone = cellDotTone(c, decisions, changedIds, newIds);
                out.push(
                  <li key={c.id} style={{ paddingLeft: 12 + depth * 18 }} className={depth ? "is-child" : ""}>
                    <button type="button" className="org-list-btn" onClick={() => onSelectCell?.(c.id)}>
                      <Dot tone={tone} />
                      <span className="org-list-name">{depth ? "↳ " : ""}{helperName(c.name)}</span>
                      <span className="org-list-sub">{placeName(c.partition_id)}{TONE_WORD[tone] ? ` · ${TONE_WORD[tone]}` : ""}</span>
                    </button>
                  </li>,
                );
                (kids.get(c.id) ?? []).forEach((k) => walk(k, depth + 1));
              };
              roots.forEach((r) => walk(r, 0));
              return out;
            })()}
          </ul>
          <FitWidth width={layout.width} height={layout.height}>
            <div className="org-canvas" style={{ width: layout.width, height: layout.height }}>
              <svg className="org-svg" width={layout.width} height={layout.height} aria-hidden>
                {layout.nodes.map((n) => {
                  if (!n.cell.parent_id) return null;
                  const parent = posById.get(n.cell.parent_id);
                  if (!parent) return null;
                  const x1 = parent.x + NODE_W / 2;
                  const y1 = parent.y + NODE_H;
                  const x2 = n.x + NODE_W / 2;
                  const y2 = n.y;
                  const isNew = newIds.has(n.cell.id);
                  return (
                    <path
                      key={`${parent.cell.id}->${n.cell.id}`}
                      d={orthoPath(x1, y1, x2, y2)}
                      className={`org-edge ${isNew ? "org-edge-new" : ""}`}
                      vectorEffect="non-scaling-stroke"
                    />
                  );
                })}
                {memLink && (
                  <g>
                    <path d={memLink.d} className="org-edge org-edge-mem" vectorEffect="non-scaling-stroke" />
                    <text x={memLink.lx} y={memLink.ly} textAnchor="middle" className="org-edge-cap">
                      {memLink.label}
                    </text>
                  </g>
                )}
              </svg>

              {uaeBoxes.map((b, i) => (
                <div key={i} className="org-uae-box" style={{ left: b.x, top: b.y, width: b.w, height: b.h }}>
                  <span className="org-uae-lbl">UAE DATA</span>
                </div>
              ))}

              {layout.nodes.map((n) => {
                const c = n.cell;
                const dot = cellDotTone(c, decisions, changedIds, newIds);
                const isChanged = changedIds.has(c.id);
                const isNew = newIds.has(c.id);
                const isSel = selectedCellId === c.id;
                const isHl = Boolean(hl?.has(c.id));
                const edgeRec = edgeByResult.get(c.id);
                return (
                  <div key={c.id}>
                    {edgeRec && (
                      <button
                        type="button"
                        className={`org-node-edgebtn ${edgeRec.status === "reverted" ? "dead" : edgeRec.status === "proposed" ? "prop" : ""}`}
                        style={{ left: n.x + NODE_W / 2, top: n.y - 20 }}
                        onClick={() => onOpenEvolution(edgeRec.id)}
                        title={`${evoLabel(edgeRec.kind)} (${edgeRec.status}) · ${ruleShown(edgeRec.rule_id) || edgeRec.rule_id}`}
                      >
                        {evoLabel(edgeRec.kind).toLowerCase()}
                        {edgeRec.status === "reverted" ? " · reverted" : ""}
                      </button>
                    )}
                    <button
                      type="button"
                      className={`org-node ${isChanged ? "is-changed" : ""} ${isNew ? "is-new" : ""} ${isSel ? "is-sel" : ""} ${isHl ? "is-hl" : ""}`}
                      style={{ left: n.x, top: n.y, width: NODE_W, height: NODE_H }}
                      onClick={() => {
                        if (edgeRec) onOpenEvolution(edgeRec.id);
                        else onSelectCell?.(c.id);
                      }}
                      title={`${helperName(c.name)} (${c.name}) · ${c.role} · ${placeName(c.partition_id)}`}
                    >
                      <div className="org-node-head">
                        <Dot tone={dot} />
                        <span>{helperName(c.name)}</span>
                      </div>
                      <div className="org-node-sub" title={sublabel(c)}>{sublabel(c)}</div>
                    </button>
                  </div>
                );
              })}
            </div>
          </FitWidth>

          {proposedRecs.length > 0 && (
            <div className="org-proposed-bar">
              {proposedRecs.map((r) => (
                <button
                  key={r.id}
                  type="button"
                  className="chip chip-amber chip-btn"
                  onClick={() => onOpenEvolution(r.id)}
                >
                  {evoLabel(r.kind)} proposed · review
                </button>
              ))}
            </div>
          )}
        </>
      )}
    </Card>
  );
}

// The team picture grows sideways as helpers are added (e.g. a Dubai helper). Shrink it to the card's width
// instead of cutting it off at the right edge; never shrink below 70% (it scrolls sideways past that).
function FitWidth({ width, height, children }: { width: number; height: number; children: React.ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  const [k, setK] = useState(1);
  useEffect(() => {
    const el = ref.current; if (!el) return;
    const fit = () => { const cs = getComputedStyle(el); const avail = el.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
      setK(avail > 0 ? Math.max(0.7, Math.min(1, avail / width)) : 1); };
    fit(); const ro = new ResizeObserver(fit); ro.observe(el); return () => ro.disconnect();
  }, [width]);
  return (
    <div className="org-canvas-wrap" ref={ref}>
      <div style={{ width: width * k, height: height * k, margin: "0 auto" }}>
        <div style={{ width, height, transform: k < 1 ? `scale(${k})` : undefined, transformOrigin: "0 0" }}>{children}</div>
      </div>
    </div>
  );
}
