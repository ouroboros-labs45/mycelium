import { useEffect, useState } from "react";
import { api } from "./api";
import type { Cell, CouncilPosition, CouncilSession, MemoryCard } from "./types";
import { fmtTime, humanize } from "./format";
import { Card, Chip, Empty, Skeleton, StatusChip } from "./ui";
import { Evidence } from "./DetailPanel";

const ITEMS = ["chicken_dum", "mutton_dum", "veg_biryani", "double_ka_meetha", "mirchi_ka_salan"] as const;

/** "finance: support" -> {lens:"finance", verdict:"support"} */
const parseStance = (s: string) => {
  const [lens, verdict] = s.split(":").map((x) => x.trim());
  return { lens: lens ?? s, verdict: (verdict ?? "").toLowerCase() };
};
const stanceTone = (v: string) => (v === "support" ? "green" : v === "oppose" ? "red" : "neutral");

/** Opens one memory item the council cited, read as the citing cell's partition. */
function MemoryModal({ id, partition, onClose }: { id: string; partition: string; onClose: () => void }) {
  const [m, setM] = useState<MemoryCard | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    let alive = true;
    api.memory(id, partition).then((x) => alive && setM(x)).catch((e) => alive && setErr(e instanceof Error ? e.message : String(e)));
    return () => { alive = false; };
  }, [id, partition]);
  useEffect(() => {
    const h = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [onClose]);
  return (
    <div className="modal-bg" onClick={onClose}>
      <div className="modal modal-wide" role="dialog" aria-label="Evidence" onClick={(e) => e.stopPropagation()}>
        <div className="panel-h"><h3>Evidence <code className="dim">{id}</code></h3><button className="btn btn-sm" onClick={onClose} aria-label="Close">✕</button></div>
        {err ? <p className="err">{err}</p> : !m ? <Skeleton lines={4} /> : <ul className="evlist"><Evidence m={m} asPartition={partition} /></ul>}
      </div>
    </div>
  );
}

function PositionCard({ p, cellName, onEvidence }: { p: CouncilPosition; cellName: string; onEvidence: (id: string, cellId: string) => void }) {
  const { lens, verdict } = parseStance(p.stance);
  return (
    <li className={`pos pos-${stanceTone(verdict)}`}>
      <div className="pos-top">
        <b>{humanize(lens)}</b>
        <Chip tone={stanceTone(verdict)}>{verdict || p.stance}</Chip>
        <span className="sub">{cellName}</span>
      </div>
      <p>{p.argument}</p>
      {p.evidence_memory_ids.length > 0 && (
        <div className="pos-ev" aria-label="Evidence">
          <span className="sub">Evidence</span>
          {p.evidence_memory_ids.map((id) => (
            <button key={id} className="ev-id" title={`Open ${id}`} onClick={() => onEvidence(id, p.cell_id)}>{id.replace(/^mem_/, "").slice(0, 6)}</button>
          ))}
        </div>
      )}
      {p.world_sim_id && <div className="sub mono">World Engine run {p.world_sim_id}</div>}
    </li>
  );
}

function Session({ s, cells, onOpenDecision, onEvidence }: {
  s: CouncilSession; cells: Cell[]; onOpenDecision: (id: string) => void; onEvidence: (id: string, cellId: string) => void;
}) {
  const name = (id: string) => cells.find((c) => c.id === id)?.name ?? id;
  const rounds = [...new Set(s.positions.map((p) => p.round))].sort((a, b) => a - b);
  return (
    <div className="session">
      <h3 className="q">{s.question}</h3>
      <p className="sub">Chair: {name(s.chair_cell_id)} · members: {s.member_cell_ids.map(name).join(", ")}{s.created_at && <> · {fmtTime(s.created_at)}</>}</p>

      {rounds.map((r) => (
        <section key={r} aria-label={`Round ${r}`}>
          <h3>Round {r}{rounds.length > 1 && r === 1 && <span className="dim"> · opening positions</span>}{r > 1 && <span className="dim"> · after the chair's counter-proposal</span>}</h3>
          <ul className="pos-list">
            {s.positions.filter((p) => p.round === r).map((p, i) => <PositionCard key={i} p={p} cellName={name(p.cell_id)} onEvidence={onEvidence} />)}
          </ul>
        </section>
      ))}

      <h3>Recommendation</h3>
      <p className="reco">{s.recommendation}</p>

      <h3>Dissent <span className="dim">· {s.dissent.length}</span></h3>
      {s.dissent.length === 0 ? <p className="sub">No member dissented from the recommendation.</p> : (
        <ul className="dissent">{s.dissent.map((d, i) => <li key={i}>{d}</li>)}</ul>
      )}

      {s.decision_id && (
        <div className="session-dec">
          <span className="sub">Decision</span>
          {s.decision_status && <StatusChip status={s.decision_status} />}
          <button className="link" onClick={() => onOpenDecision(s.decision_id!)}>Open in ledger <code>{s.decision_id.slice(0, 14)}…</code></button>
          {s.decision_status === "pending" && <span className="sub">waiting for a human: pricing is human-only</span>}
        </div>
      )}
    </div>
  );
}

export function CouncilCard({ sessions, error, cells, partitions, busy, onConvene, onOpenDecision }: {
  sessions?: CouncilSession[]; error: string | null; cells: Cell[]; partitions: string[]; busy: boolean;
  onConvene: (outlet: string, item: string, pct: number) => void; onOpenDecision: (id: string) => void;
}) {
  const [outlet, setOutlet] = useState("");
  const [item, setItem] = useState<(typeof ITEMS)[number]>("chicken_dum");
  const [pct, setPct] = useState(25);
  const [ev, setEv] = useState<{ id: string; partition: string } | null>(null);
  const used = outlet || partitions[0] || "";
  const openEv = (id: string, cellId: string) => setEv({ id, partition: cells.find((c) => c.id === cellId)?.partition_id ?? "global" });
  const [latest, ...older] = sessions ?? [];
  return (
    <Card title="Council" className="council"
      right={<Chip tone="amber" title="Convening creates a real PENDING decision in the ledger. It never executes without a human.">writes a pending decision</Chip>}>
      <p className="sub">Finance, kitchen and procurement argue a price change from evidence, the chair scores the options, and dissent is kept.</p>
      <div className="form">
        <label className="field"><span className="lbl">Outlet</span>
          <select value={used} onChange={(e) => setOutlet(e.target.value)} disabled={partitions.length === 0}>
            {partitions.map((id) => <option key={id} value={id}>{id}</option>)}
          </select></label>
        <label className="field"><span className="lbl">Item</span>
          <select value={item} onChange={(e) => setItem(e.target.value as (typeof ITEMS)[number])}>
            {ITEMS.map((i) => <option key={i} value={i}>{humanize(i)}</option>)}
          </select></label>
        <label className="field wide"><span className="lbl">Proposed price change <b className="slider-v">{pct > 0 ? "+" : pct < 0 ? "−" : ""}{Math.abs(pct)}%</b></span>
          <input type="range" min={-30} max={30} step={1} value={pct} onChange={(e) => setPct(Number(e.target.value))} aria-label="Price change percent" />
          <span className="slider-ticks"><span>−30%</span><span>0</span><span>+30%</span></span></label>
        <button className="btn btn-primary" disabled={busy || !used} onClick={() => onConvene(used, item, pct)}>{busy ? "Council is debating…" : "Convene council"}</button>
      </div>

      {!sessions ? (error ? <Empty>Can't load council sessions: {error}</Empty> : <Skeleton lines={4} />) :
        !latest ? <Empty>No council sessions yet. Convene one above.</Empty> : (
        <>
          <Session s={latest} cells={cells} onOpenDecision={onOpenDecision} onEvidence={openEv} />
          {older.length > 0 && (
            <details className="more"><summary>{older.length} earlier session{older.length > 1 ? "s" : ""}</summary>
              {older.map((s) => <div key={s.id} className="older"><Session s={s} cells={cells} onOpenDecision={onOpenDecision} onEvidence={openEv} /></div>)}
            </details>
          )}
        </>
      )}
      {ev && <MemoryModal id={ev.id} partition={ev.partition} onClose={() => setEv(null)} />}
    </Card>
  );
}
