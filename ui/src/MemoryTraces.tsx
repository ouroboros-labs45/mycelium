import { useEffect, useMemo, useState } from "react";
import { api } from "./api";
import type { Cell, DecisionRecord, MemoryCard, MemoryReadEdge, MemoryReads, SharedClaim } from "./types";
import { fmtInr, fmtNum, fmtPct, fmtTime, humanize, short } from "./format";
import { Card, Chip, Empty, Skeleton } from "./ui";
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

/** Modal to inspect a cited memory item via /api/memory/{id}. */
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
        <div className="panel-h">
          <h3>Evidence <code className="dim">{id}</code></h3>
          <button className="btn btn-sm" onClick={onClose} aria-label="Close">✕</button>
        </div>
        {err ? <p className="err">{err}</p> : !m ? <Skeleton lines={4} /> : <ul className="evlist"><Evidence m={m} asPartition={partition} /></ul>}
      </div>
    </div>
  );
}

const W = 388;
const PAD_X = 4;
const NODE_W = 144;
const NODE_H = 22;
const ROW_GAP = 8;
const TOP_Y = 22;
const BOT_PAD = 8;

/** Keep split suffixes ("… · meat", "… · staples") visible when truncating node labels. */
function shortNodeLabel(label: string, max = 21): string {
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

  const { leftNodes, rightNodes, aggEdges, maxReads } = useMemo(() => {
    const byPair = new Map<string, GraphEdge>();
    for (const e of edges) {
      const isIngest = e.author === "ingest";
      const authorKey = isIngest ? "__ingest__" : (e.author_cell_id ?? e.author);
      const author = isIngest ? "ingest" : e.author;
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
          reader: e.reader,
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
    const maxR = Math.max(1, ...list.map((e) => e.reads));
    // Draw muted edges underneath cross-cell edges so cross-cell reuse stands out cleanly.
    list.sort((a, b) => Number(a.cross_cell) - Number(b.cross_cell) || a.reads - b.reads);
    return { leftNodes: left, rightNodes: right, aggEdges: list, maxReads: maxR };
  }, [edges]);

  const rows = Math.max(leftNodes.length, rightNodes.length, 1);
  const contentH = rows * NODE_H + (rows - 1) * ROW_GAP;
  const H = TOP_Y + contentH + BOT_PAD;

  const leftStartY = TOP_Y + (contentH - (leftNodes.length * NODE_H + Math.max(0, leftNodes.length - 1) * ROW_GAP)) / 2;
  const rightStartY = TOP_Y + (contentH - (rightNodes.length * NODE_H + Math.max(0, rightNodes.length - 1) * ROW_GAP)) / 2;

  const leftPos = new Map(leftNodes.map((n, i) => [n.key, leftStartY + i * (NODE_H + ROW_GAP)]));
  const rightPos = new Map(rightNodes.map((n, i) => [n.key, rightStartY + i * (NODE_H + ROW_GAP)]));

  const x1 = PAD_X + NODE_W;
  const x2 = W - PAD_X - NODE_W;
  const cx = (x1 + x2) / 2;

  const activeEdge = activeKey ? aggEdges.find((e) => e.key === activeKey) ?? null : null;
  const orderedEdges = activeEdge ? [...aggEdges.filter((e) => e.key !== activeEdge.key), activeEdge] : aggEdges;

  return (
    <div className="mt-graph">
      <div className="mt-legend">
        <span><i className="mt-dot mt-dot-cross" />cross-cell</span>
        <span><i className="mt-dot mt-dot-ingest" />ingest</span>
      </div>
      <svg className="mt-svg" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Memory reads bipartite graph from authors to readers">
        <text x={PAD_X + 2} y={13} className="mt-col-h">AUTHORS</text>
        <text x={W - PAD_X - 2} y={13} textAnchor="end" className="mt-col-h">READERS</text>

        {orderedEdges.map((e) => {
          const y1 = (leftPos.get(e.authorKey) ?? TOP_Y) + NODE_H / 2;
          const y2 = (rightPos.get(e.readerKey) ?? TOP_Y) + NODE_H / 2;
          const d = `M ${x1} ${y1} C ${cx} ${y1}, ${cx} ${y2}, ${x2} ${y2}`;
          const sw = 1.6 + (Math.log1p(e.reads) / Math.log1p(maxReads)) * 5.2;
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
              <path d={d} className="mt-edge-hit" strokeWidth={Math.max(12, sw + 6)} />
              <path d={d} className="mt-edge-line" strokeWidth={sw} />
            </g>
          );
        })}

        {leftNodes.map((n) => {
          const y = leftPos.get(n.key) ?? TOP_Y;
          const hl = activeEdge?.authorKey === n.key;
          return (
            <g key={n.key} className={`mt-node ${n.isIngest ? "mt-node-ingest" : "mt-node-cell"}${hl ? " is-hl" : ""}`}>
              <title>{`${n.label} (${fmtNum(n.reads)} read${n.reads === 1 ? "" : "s"})`}</title>
              <rect x={PAD_X} y={y} width={NODE_W} height={NODE_H} rx={6} />
              <text x={PAD_X + 7} y={y + NODE_H / 2 + 3.5}>{shortNodeLabel(n.label)}</text>
            </g>
          );
        })}

        {rightNodes.map((n) => {
          const y = rightPos.get(n.key) ?? TOP_Y;
          const hl = activeEdge?.readerKey === n.key;
          return (
            <g key={n.key} className={`mt-node mt-node-cell${hl ? " is-hl" : ""}`}>
              <title>{`${n.label} (${fmtNum(n.reads)} read${n.reads === 1 ? "" : "s"})`}</title>
              <rect x={x2} y={y} width={NODE_W} height={NODE_H} rx={6} />
              <text x={x2 + 7} y={y + NODE_H / 2 + 3.5}>{shortNodeLabel(n.label)}</text>
            </g>
          );
        })}
      </svg>

      <div className="mt-tip" aria-live="polite">
        {activeEdge ? (
          <>
            <div className="mt-tip-h">
              <b>{activeEdge.author}</b> <span className="dim">→</span> <b>{activeEdge.reader}</b>
              <Chip tone={activeEdge.cross_cell ? "green" : "neutral"}>
                {activeEdge.cross_cell ? "cross-cell" : activeEdge.isIngest ? "ingest" : "self"}
              </Chip>
            </div>
            <div className="sub">
              <b>{fmtNum(activeEdge.reads)}</b> read{activeEdge.reads === 1 ? "" : "s"} ·{" "}
              <b>{fmtNum(activeEdge.distinct_items)}</b> distinct item{activeEdge.distinct_items === 1 ? "" : "s"} ·{" "}
              kinds: {activeEdge.kinds.length > 0 ? activeEdge.kinds.map(humanize).join(", ") : "—"}
            </div>
          </>
        ) : (
          <span className="sub">Hover or tap an edge to inspect reads, distinct items and kinds.</span>
        )}
      </div>
    </div>
  );
}

export function MemoryTraces({ data, error, cells, decisions, onOpenDecision }: {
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
    for (const c of cells) m.set(c.id, c.name);
    return m;
  }, [cells, data?.edges]);

  const nameOf = (id: string) => cellNames.get(id) ?? id;
  const openMemory = (memoryId: string, readerCellId: string) => {
    const partition = cells.find((c) => c.id === readerCellId)?.partition_id ?? "global";
    setMemView({ id: memoryId, partition });
  };

  // one line per order, so a repeated reconciliation can't count the same money twice
  const learned = new Map<string, { inr: number; decision: string }>();
  for (const d of decisions ?? []) {
    for (const s of (d.proposed_action.params.from_shared_memory ?? []) as SharedClaim[]) {
      learned.set(s.order_id, { inr: Number(s.claim_inr), decision: d.id });
    }
  }
  const learnedInr = [...learned.values()].reduce((a, v) => a + v.inr, 0);

  const totals = data?.totals;
  const recent = (data?.recent_cross_cell ?? []).slice(0, 10);
  const shareDigits = totals && totals.cross_cell_share > 0 && totals.cross_cell_share < 0.1 ? 1 : 0;

  return (
    <Card
      title="Who read whose memory"
      className="mem-traces"
      right={totals && (
        totals.cross_cell_reads > 0
          ? <Chip tone="green">{fmtPct(totals.cross_cell_share, shareDigits)} cross-cell</Chip>
          : <Chip>ingest only</Chip>
      )}
    >
      {!data ? (
        error ? <Empty>Can't load memory reads: {error}</Empty> : <Skeleton lines={4} />
      ) : (
        <>
          <dl className="mt-stats">
            <div className="mt-stat">
              <dt>Total reads</dt>
              <dd>{fmtNum(data.totals.reads)}</dd>
              <span className="sub">{fmtNum(data.totals.ingest_reads)} ingest</span>
            </div>
            <div className={`mt-stat ${data.totals.cross_cell_reads > 0 ? "is-accent" : ""}`}>
              <dt>Cross-cell reads</dt>
              <dd>{fmtNum(data.totals.cross_cell_reads)}</dd>
              <span className="sub">another cell's memory</span>
            </div>
            <div className="mt-stat">
              <dt>Share</dt>
              <dd>{fmtPct(data.totals.cross_cell_share, shareDigits)}</dd>
              <span className="sub">cross-cell / total</span>
            </div>
          </dl>

          {learned.size > 0 && (
            <p className="mt-learned">
              <b>{fmtInr(learnedInr)}</b> in {learned.size} claim{learned.size === 1 ? "" : "s"} found only because one cell
              read what another wrote.{" "}
              <button type="button" className="link" onClick={() => onOpenDecision([...learned.values()][0].decision)}>Show one</button>
            </p>
          )}

          {data.totals.cross_cell_reads === 0 && (
            <p className="mt-empty">No cell has reused another cell's memory yet. Cells only read raw ingest.</p>
          )}

          {data.edges.length > 0 && <BipartiteGraph edges={data.edges} />}

          {recent.length > 0 && (
            <>
              <h3>Recent cross-cell reads <span className="dim">· last {recent.length}</span></h3>
              <ul className="mt-recent">
                {recent.map((r, i) => (
                  <li key={`${r.memory_id}-${r.reader_cell_id}-${r.sim_time}-${i}`}>
                    <div className="mt-recent-line">
                      <b>{nameOf(r.reader_cell_id)}</b>{" "}
                      <span className="dim">read</span>{" "}
                      <span className="mt-kind">{humanize(r.kind)}</span>{" "}
                      <span className="dim">by</span>{" "}
                      <b>{nameOf(r.author_cell_id)}</b>{" "}
                      <span className="dim">· {fmtTime(r.sim_time)}</span>
                    </div>
                    <button
                      type="button"
                      className="ev-id"
                      title={`Open memory ${r.memory_id}`}
                      onClick={() => openMemory(r.memory_id, r.reader_cell_id)}
                    >
                      {r.memory_id.replace(/^mem_/, "").slice(0, 8)}
                    </button>
                  </li>
                ))}
              </ul>
            </>
          )}
        </>
      )}
      {memView && <MemoryModal id={memView.id} partition={memView.partition} onClose={() => setMemView(null)} />}
    </Card>
  );
}
