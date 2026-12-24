import { helperName } from "./plain";
import { useEffect, useMemo, useState } from "react";
import { api } from "./api";
import type { Cell, DecisionRecord, MemoryCard, MemoryReadEdge, MemoryReads, SharedClaim } from "./types";
import { fmtClock, fmtInr, fmtNum, fmtPct, humanize, short } from "./format";
import { Card, Chip, Dot, Empty, JudgeDetails, Skeleton } from "./ui";
import { Evidence } from "./DetailPanel";

interface GraphEdge {
  key: string;
  authorKey: string;
  author: string;
  readerKey: string;
  reader: string;
  reads: number;
  distinct_items: number;
  kinds: string[];
  cross_cell: boolean;
  isIngest: boolean;
}

interface GraphNode {
  key: string;
  label: string;
  isIngest?: boolean;
  reads: number;
  crossReads: number;
}

function MemoryModal({ id, partition, onClose }: { id: string; partition: string; onClose: () => void }) {
  const [m, setM] = useState<MemoryCard | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    let alive = true;
    api.memory(id, partition)
      .then((x) => { if (alive) setM(x); })
      .catch((e) => { if (alive) setErr(e instanceof Error ? e.message : String(e)); });
    return () => { alive = false; };
  }, [id, partition]);
  useEffect(() => {
    const h = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [onClose]);
  return (
    <div className="modal-bg" onClick={onClose}>
      <div className="modal modal-wide" role="dialog" aria-modal="true" aria-label="Memory evidence" onClick={(e) => e.stopPropagation()}>
        <div className="kv-inline" style={{ justifyContent: "space-between" }}>
          <h3 className="modal-title">Evidence <span className="mono-sm dim">{id}</span></h3>
          <button type="button" className="btn btn-ghost btn-sm" onClick={onClose}>Close</button>
        </div>
        {err ? <p className="err">{err}</p> : !m ? <Skeleton lines={4} /> : <ul className="evlist"><Evidence m={m} asPartition={partition} /></ul>}
      </div>
    </div>
  );
}

const W = 680;
const PAD_X = 12;
const LABEL_W = 168;
const ROW_H = 30;
const TOP_Y = 26;
const BOT_PAD = 12;

function shortNodeLabel(label: string, max = 22): string {
  if (label.length <= max) return label;
  const sep = label.lastIndexOf(" · ");
  if (sep > 0 && label.length - sep <= max - 4) {
    const suffix = label.slice(sep);
    return label.slice(0, max - suffix.length - 1).trimEnd() + "…" + suffix;
  }
  return short(label, max);
}

function BipartiteGraph({ edges }: { edges: MemoryReadEdge[] }) {
  const [activeKey, setActiveKey] = useState<string | null>(null);

  const { leftNodes, rightNodes, aggEdges } = useMemo(() => {
    const byPair = new Map<string, GraphEdge>();
    for (const e of edges) {
      const isIngest = e.author === "ingest";
      const authorKey = isIngest ? "__ingest__" : (e.author_cell_id ?? e.author);
      const author = isIngest ? "Shop records" : helperName(e.author);
      const readerKey = e.reader_cell_id;
      const key = `${authorKey}->${readerKey}`;
      const kinds = e.kinds.filter(Boolean);
      const prev = byPair.get(key);
      if (prev) {
        prev.reads += e.reads;
        prev.distinct_items += e.distinct_items;
        prev.kinds = [...new Set([...prev.kinds, ...kinds])].sort();
        prev.cross_cell = prev.cross_cell || e.cross_cell;
      } else {
        byPair.set(key, {
          key,
          authorKey,
          author,
          readerKey,
          reader: helperName(e.reader),
          reads: e.reads,
          distinct_items: e.distinct_items,
          kinds: [...new Set(kinds)].sort(),
          cross_cell: e.cross_cell,
          isIngest,
        });
      }
    }

    const list = [...byPair.values()];
    const leftMap = new Map<string, GraphNode>();
    const rightMap = new Map<string, GraphNode>();
    for (const e of list) {
      const ln = leftMap.get(e.authorKey) ?? { key: e.authorKey, label: e.author, isIngest: e.isIngest, reads: 0, crossReads: 0 };
      ln.reads += e.reads;
      if (e.cross_cell) ln.crossReads += e.reads;
      leftMap.set(e.authorKey, ln);

      const rn = rightMap.get(e.readerKey) ?? { key: e.readerKey, label: e.reader, reads: 0, crossReads: 0 };
      rn.reads += e.reads;
      if (e.cross_cell) rn.crossReads += e.reads;
      rightMap.set(e.readerKey, rn);
    }

    const left = [...leftMap.values()].sort((a, b) => {
      if (!!a.isIngest !== !!b.isIngest) return a.isIngest ? 1 : -1;
      return b.crossReads - a.crossReads || b.reads - a.reads || a.label.localeCompare(b.label);
    });
    const right = [...rightMap.values()].sort(
      (a, b) => b.crossReads - a.crossReads || b.reads - a.reads || a.label.localeCompare(b.label),
    );
    list.sort((a, b) => Number(a.cross_cell) - Number(b.cross_cell) || a.reads - b.reads);
    return { leftNodes: left, rightNodes: right, aggEdges: list };
  }, [edges]);

  const rows = Math.max(leftNodes.length, rightNodes.length, 1);
  const contentH = rows * ROW_H;
  const H = TOP_Y + contentH + BOT_PAD;

  const leftStartY = TOP_Y + (contentH - leftNodes.length * ROW_H) / 2;
  const rightStartY = TOP_Y + (contentH - rightNodes.length * ROW_H) / 2;
  const leftPos = new Map(leftNodes.map((n, i) => [n.key, leftStartY + i * ROW_H + ROW_H / 2]));
  const rightPos = new Map(rightNodes.map((n, i) => [n.key, rightStartY + i * ROW_H + ROW_H / 2]));

  const x1 = PAD_X + LABEL_W;
  const x2 = W - PAD_X - LABEL_W;
  const cx = (x1 + x2) / 2;

  const activeEdge = activeKey ? aggEdges.find((e) => e.key === activeKey) ?? null : null;
  const orderedEdges = activeEdge ? [...aggEdges.filter((e) => e.key !== activeEdge.key), activeEdge] : aggEdges;

  return (
    <div className="mt-graph">
      <div className="mt-legend">
        <span className="legend-item"><Dot tone="memory" />between helpers</span>
        <span className="legend-item"><Dot tone="idle" />shop records</span>
      </div>
      <svg className="mt-svg" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Who learned from whom: which helper wrote a note and which helper used it">
        <text x={PAD_X} y={14} className="mt-col-h">Wrote it</text>
        <text x={W - PAD_X} y={14} textAnchor="end" className="mt-col-h">Used it</text>

        {orderedEdges.map((e) => {
          const y1 = leftPos.get(e.authorKey) ?? TOP_Y;
          const y2 = rightPos.get(e.readerKey) ?? TOP_Y;
          const d = `M ${x1} ${y1} C ${cx} ${y1}, ${cx} ${y2}, ${x2} ${y2}`;
          const isActive = activeEdge?.key === e.key;
          const dimmed = activeEdge !== null && !isActive;
          const kindsText = e.kinds.length > 0 ? e.kinds.map(humanize).join(", ") : "—";
          const tip = `${e.author} → ${e.reader}\n${fmtNum(e.reads)} read${e.reads === 1 ? "" : "s"} · ${fmtNum(e.distinct_items)} distinct item${e.distinct_items === 1 ? "" : "s"}\nKinds: ${kindsText}`;
          const cls = `mt-edge ${e.cross_cell ? "mt-edge-cross" : e.isIngest ? "mt-edge-ingest" : "mt-edge-self"}${isActive ? " is-active" : ""}${dimmed ? " is-dim" : ""}`;
          return (
            <g
              key={e.key}
              className={cls}
              tabIndex={0}
              role="button"
              aria-label={tip.replace(/\n/g, ". ")}
              onMouseEnter={() => setActiveKey(e.key)}
              onMouseLeave={() => setActiveKey((k) => (k === e.key ? null : k))}
              onFocus={() => setActiveKey(e.key)}
              onBlur={() => setActiveKey((k) => (k === e.key ? null : k))}
              onClick={() => setActiveKey((k) => (k === e.key ? null : e.key))}
            >
              <title>{tip}</title>
              <path d={d} className="mt-edge-hit" strokeWidth={14} />
              <path d={d} className="mt-edge-line" vectorEffect="non-scaling-stroke" />
            </g>
          );
        })}

        {leftNodes.map((n) => {
          const y = leftPos.get(n.key) ?? TOP_Y;
          const hl = activeEdge?.authorKey === n.key;
          return (
            <g key={n.key} className={`mt-node ${n.isIngest ? "mt-node-ingest" : "mt-node-cell"}${hl ? " is-hl" : ""}`}>
              <title>{`${n.label} (${fmtNum(n.reads)} read${n.reads === 1 ? "" : "s"})`}</title>
              <circle cx={x1} cy={y} r={3} className="mt-node-dot" />
              <text x={x1 - 10} y={y + 4} textAnchor="end">{shortNodeLabel(n.label)}</text>
            </g>
          );
        })}

        {rightNodes.map((n) => {
          const y = rightPos.get(n.key) ?? TOP_Y;
          const hl = activeEdge?.readerKey === n.key;
          return (
            <g key={n.key} className={`mt-node mt-node-cell${hl ? " is-hl" : ""}`}>
              <title>{`${n.label} (${fmtNum(n.reads)} read${n.reads === 1 ? "" : "s"})`}</title>
              <circle cx={x2} cy={y} r={3} className="mt-node-dot" />
              <text x={x2 + 10} y={y + 4}>{shortNodeLabel(n.label)}</text>
            </g>
          );
        })}
      </svg>

      <div className="mt-tip" aria-live="polite">
        {activeEdge ? (
          <>
            <div className="mt-tip-h">
              <span className="cell-name">{activeEdge.author}</span>
              <span className="dim">→</span>
              <span className="cell-name">{activeEdge.reader}</span>
              <Chip tone={activeEdge.cross_cell ? "violet" : "neutral"}>
                {activeEdge.cross_cell ? "between helpers" : activeEdge.isIngest ? "shop records" : "own notes"}
              </Chip>
            </div>
            <div>
              {fmtNum(activeEdge.reads)} read{activeEdge.reads === 1 ? "" : "s"} ·{" "}
              {fmtNum(activeEdge.distinct_items)} distinct item{activeEdge.distinct_items === 1 ? "" : "s"} ·{" "}
              kinds: {activeEdge.kinds.length > 0 ? activeEdge.kinds.map(humanize).join(", ") : "—"}
            </div>
          </>
        ) : (
          <span>Hover or tap an edge to inspect reads, distinct items and kinds.</span>
        )}
      </div>
    </div>
  );
}

export function MemoryTraces({
  data,
  error,
  cells,
  decisions,
  onOpenDecision,
}: {
  decisions?: DecisionRecord[];
  onOpenDecision: (id: string) => void;
  data?: MemoryReads;
  error: string | null;
  cells: Cell[];
}) {
  const [memView, setMemView] = useState<{ id: string; partition: string } | null>(null);

  const cellNames = useMemo(() => {
    const m = new Map<string, string>();
    for (const e of data?.edges ?? []) {
      m.set(e.reader_cell_id, e.reader);
      if (e.author_cell_id) m.set(e.author_cell_id, e.author);
    }
    for (const c of cells) m.set(c.id, helperName(c.name));
    return m;
  }, [cells, data?.edges]);

  const nameOf = (id: string) => cellNames.get(id) ?? id;
  const openMemory = (memoryId: string, readerCellId: string) => {
    const partition = cells.find((c) => c.id === readerCellId)?.partition_id ?? "global";
    setMemView({ id: memoryId, partition });
  };

  const learned = new Map<string, { inr: number; decision: string }>();
  for (const d of decisions ?? []) {
    for (const s of (d.proposed_action.params.from_shared_memory ?? []) as SharedClaim[]) {
      learned.set(s.order_id, { inr: Number(s.claim_inr), decision: d.id });
    }
  }
  const learnedInr = [...learned.values()].reduce((a, v) => a + v.inr, 0);

  const totals = data?.totals;
  const recent = (data?.recent_cross_cell ?? []).slice(0, 12);
  const shareDigits = totals && totals.cross_cell_share > 0 && totals.cross_cell_share < 0.1 ? 1 : 0;

  return (
    <>
    {learned.size > 0 && (
      <p className="mt-lead">
        <b>{fmtInr(learnedInr)}</b> in {learned.size} claim{learned.size === 1 ? "" : "s"} found
        only because one helper read what another wrote.{" "}
        <button type="button" className="link" onClick={() => onOpenDecision([...learned.values()][0].decision)}>
          Show one
        </button>
      </p>
    )}
    <div className="grid">
      <div className="col-main">
        <Card
          title="Who learned from whom"
          sub="who used whose notes"
          flush
          right={
            totals &&
            (totals.cross_cell_reads > 0 ? (
              <Chip tone="violet">Helpers learned from each other</Chip>
            ) : (
              <Chip tone="neutral">Shop records only</Chip>
            ))
          }
        >
          {!data ? (
            error ? <Empty>Can't load memory reads: {error}</Empty> : <Skeleton lines={5} />
          ) : data.edges.length === 0 ? (
            <Empty>No memory read edges recorded yet.</Empty>
          ) : (
            <BipartiteGraph edges={data.edges} />
          )}
        </Card>
      </div>

      <div className="col-side">
        <Card title="Notes passed between helpers" sub="who used whose notes" flush>
          {!data ? (
            error ? <Empty>{error}</Empty> : <Skeleton lines={4} />
          ) : (
            <>
              {data.totals.cross_cell_reads === 0 && (
                <p className="mt-empty">No helper has reused another helper's notes yet. They only read the raw orders so far.</p>
              )}

              {recent.length > 0 && (
                <div className="table-wrap">
                  <table className="tbl tbl-sm">
                    <thead>
                      <tr>
                        <th>Time</th>
                        <th>Used it → Wrote it</th>
                        <th>Kind</th>
                      </tr>
                    </thead>
                    <tbody>
                      {recent.map((r, i) => (
                        <tr
                          key={`${r.memory_id}-${r.reader_cell_id}-${r.sim_time}-${i}`}
                          className="row"
                          onClick={() => openMemory(r.memory_id, r.reader_cell_id)}
                        >
                          <td className="mono-sm dim nowrap">{fmtClock(r.sim_time).slice(0, 5)}</td>
                          <td>
                            <span className="cell-name">{nameOf(r.reader_cell_id)}</span>
                            <span className="dim"> → </span>
                            <span>{nameOf(r.author_cell_id)}</span>
                          </td>
                          <td className="mono-sm t-memory nowrap">{humanize(r.kind)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              <div style={{ padding: "0 16px 12px" }}>
                <JudgeDetails>
              <dl className="mt-stats">
                <div className="mt-stat">
                  <dt>Total reads</dt>
                  <dd>{fmtNum(data.totals.reads)}</dd>
                  <span className="sub">{fmtNum(data.totals.ingest_reads)} from shop records</span>
                </div>
                <div className="mt-stat">
                  <dt>Between helpers</dt>
                  <dd>
                    {data.totals.cross_cell_reads > 0 && <Dot tone="accent" />}
                    {fmtNum(data.totals.cross_cell_reads)}
                  </dd>
                  <span className="sub">shared memory</span>
                </div>
                <div className="mt-stat">
                  <dt>Share between helpers</dt>
                  <dd>{fmtPct(data.totals.cross_cell_share, shareDigits)}</dd>
                  <span className="sub">of all reads</span>
                </div>
              </dl>

                </JudgeDetails>
              </div>
            </>
          )}
        </Card>
      </div>

      {memView && <MemoryModal id={memView.id} partition={memView.partition} onClose={() => setMemView(null)} />}
    </div>
    </>
  );
}
