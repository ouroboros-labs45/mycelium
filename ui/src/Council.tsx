import { helperName, plainText, placeName } from "./plain";
import { useEffect, useState } from "react";
import { api } from "./api";
import type { Cell, CouncilPosition, CouncilSession, MemoryCard } from "./types";
import { fmtTime, humanize } from "./format";
import { Card, Chip, Dot, Empty, Skeleton, StatusChip, type DotTone } from "./ui";
import { Evidence } from "./DetailPanel";

const ITEMS = ["chicken_dum", "mutton_dum", "veg_biryani", "double_ka_meetha", "mirchi_ka_salan"] as const;

const parseStance = (s: string) => {
  const [lens, verdict] = s.split(":").map((x) => x.trim());
  return { lens: lens ?? s, verdict: (verdict ?? "").toLowerCase() };
};

const stanceDot = (v: string): DotTone => (v === "support" ? "accent" : v === "oppose" ? "redline" : "idle");

function sentenceCase(s: string): string {
  const c = humanize(s);
  return c ? c[0].toUpperCase() + c.slice(1) : c;
}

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
      <div className="modal modal-wide" role="dialog" aria-modal="true" aria-label="Evidence" onClick={(e) => e.stopPropagation()}>
        <div className="kv-inline" style={{ justifyContent: "space-between" }}>
          <h3 className="modal-title">Evidence <span className="mono-sm dim">{id}</span></h3>
          <button type="button" className="btn btn-ghost btn-sm" onClick={onClose}>Close</button>
        </div>
        {err ? <p className="err">{err}</p> : !m ? <Skeleton lines={4} /> : <ul className="evlist"><Evidence m={m} asPartition={partition} /></ul>}
      </div>
    </div>
  );
}

function PositionRow({
  p,
  cellName,
  onEvidence,
}: {
  p: CouncilPosition;
  cellName: string;
  onEvidence: (id: string, cellId: string) => void;
}) {
  const { lens, verdict } = parseStance(p.stance);
  return (
    <li className="pos">
      <div className="pos-top">
        <Dot tone={stanceDot(verdict)} />
        <b>{cellName}</b>
        <span className="sub">{sentenceCase(lens)} · {verdict || p.stance}</span>
      </div>
      <p>{plainText(p.argument)}</p>
      {(p.evidence_memory_ids.length > 0 || p.world_sim_id) && (
        <details className="pos-evd">
          <summary>See the evidence</summary>
          {p.evidence_memory_ids.length > 0 && (
            <div className="pos-ev" aria-label="Evidence">
              {p.evidence_memory_ids.map((id) => (
                <button key={id} type="button" className="ev-id" title={`Open ${id}`} onClick={() => onEvidence(id, p.cell_id)}>
                  <Dot tone="memory" />
                  <span>{id.replace(/^mem_/, "").slice(0, 8)}</span>
                </button>
              ))}
            </div>
          )}
          {p.world_sim_id && <div className="sub mono-sm">Forecast check run {p.world_sim_id}</div>}
        </details>
      )}
    </li>
  );
}

function Session({
  s,
  cells,
  onOpenDecision,
  onEvidence,
}: {
  s: CouncilSession;
  cells: Cell[];
  onOpenDecision: (id: string) => void;
  onEvidence: (id: string, cellId: string) => void;
}) {
  const name = (id: string) => helperName(cells.find((c) => c.id === id)?.name) || id;
  const rounds = [...new Set(s.positions.map((p) => p.round))].sort((a, b) => a - b);
  return (
    <div className="session">
      <div>
        <h3 className="q">{plainText(s.question)}</h3>
        <p className="sub">
          Chair: {name(s.chair_cell_id)} · members: {s.member_cell_ids.map(name).join(", ")}
          {s.created_at && <> · {fmtTime(s.created_at)}</>}
        </p>
      </div>

      {rounds.map((r) => (
        <section key={r} aria-label={`Round ${r}`}>
          <div className="eyebrow" style={{ marginBottom: 6 }}>
            Round {r}
            {rounds.length > 1 && r === 1 && " · opening positions"}
            {r > 1 && " · after counter-proposal"}
          </div>
          <ul className="pos-list">
            {s.positions.filter((p) => p.round === r).map((p, i) => (
              <PositionRow key={i} p={p} cellName={name(p.cell_id)} onEvidence={onEvidence} />
            ))}
          </ul>
        </section>
      ))}

      <div className="reco-block">
        <div className="eyebrow">Recommendation</div>
        <p className="reco">{plainText(s.recommendation)}</p>
      </div>

      <div className="dissent-block">
        <div className="eyebrow t-wait">Who disagreed · {s.dissent.length}</div>
        {s.dissent.length === 0 ? (
          <p className="sub">Nobody disagreed with the suggestion.</p>
        ) : (
          <ul className="dissent">{s.dissent.map((d, i) => <li key={i}>{plainText(d)}</li>)}</ul>
        )}
      </div>

      {s.decision_id && (
        <div className="session-dec">
          {s.decision_status && <StatusChip status={s.decision_status} />}
          <button type="button" className="link" onClick={() => onOpenDecision(s.decision_id!)}>
            Open in decisions
          </button>
          {s.decision_status === "pending" && <span className="sub">waiting for a human: pricing is human-only</span>}
        </div>
      )}
    </div>
  );
}

export function CouncilCard({
  sessions,
  error,
  cells,
  partitions,
  busy,
  onConvene,
  onOpenDecision,
}: {
  sessions?: CouncilSession[];
  error: string | null;
  cells: Cell[];
  partitions: string[];
  busy: boolean;
  onConvene: (outlet: string, item: string, pct: number) => void;
  onOpenDecision: (id: string) => void;
}) {
  const [outlet, setOutlet] = useState("");
  const [item, setItem] = useState<(typeof ITEMS)[number]>("chicken_dum");
  const [pct, setPct] = useState(25);
  const [ev, setEv] = useState<{ id: string; partition: string } | null>(null);
  const used = outlet || partitions[0] || "";
  const openEv = (id: string, cellId: string) => setEv({ id, partition: cells.find((c) => c.id === cellId)?.partition_id ?? "global" });
  const [latest, ...older] = sessions ?? [];
  const openCount = (sessions ?? []).filter((s) => s.decision_status === "pending" || s.status === "open").length;

  return (
    <div className="grid">
      <div className="col-main">
        <Card
          title={<span title="council">Team review</span>}
          sub="Helpers give their view, including who disagreed"
          className="council"
          right={
            <Chip tone="amber" title="Starting a team review creates a real decision that waits for your yes. Nothing happens without you.">
              {openCount > 0 ? `${openCount} open` : "Writes a pending decision"}
            </Chip>
          }
        >
          {!sessions ? (
            error ? <Empty>Can't load team reviews: {error}</Empty> : <Skeleton lines={4} />
          ) : !latest ? (
            <Empty>No team reviews yet. Start one on the right.</Empty>
          ) : (
            <>
              <Session s={latest} cells={cells} onOpenDecision={onOpenDecision} onEvidence={openEv} />
              {older.length > 0 && (
                <details className="more">
                  <summary>{older.length} earlier session{older.length > 1 ? "s" : ""}</summary>
                  {older.map((s) => (
                    <div key={s.id} className="older">
                      <Session s={s} cells={cells} onOpenDecision={onOpenDecision} onEvidence={openEv} />
                    </div>
                  ))}
                </details>
              )}
            </>
          )}
        </Card>
      </div>

      <div className="col-side">
        <Card title="Start a team review" sub="propose a price change">
          <p className="sub" style={{ marginBottom: 12 }}>
            Finance, kitchen and procurement argue a price change from evidence, the chair scores the options, and anyone who disagreed is kept on record.
          </p>
          <div className="council-form">
            <label className="field">
              <span className="lbl">Outlet</span>
              <select value={used} onChange={(e) => setOutlet(e.target.value)} disabled={partitions.length === 0}>
                {partitions.map((id) => <option key={id} value={id}>{placeName(id)}</option>)}
              </select>
            </label>
            <label className="field">
              <span className="lbl">Item</span>
              <select value={item} onChange={(e) => setItem(e.target.value as (typeof ITEMS)[number])}>
                {ITEMS.map((i) => <option key={i} value={i}>{humanize(i)}</option>)}
              </select>
            </label>
            <label className="field">
              <span className="lbl">
                Proposed price change <span className="slider-v">{pct > 0 ? "+" : pct < 0 ? "−" : ""}{Math.abs(pct)}%</span>
              </span>
              <input type="range" min={-30} max={30} step={1} value={pct} onChange={(e) => setPct(Number(e.target.value))} aria-label="Price change percent" />
              <span className="slider-ticks"><span>−30%</span><span>0</span><span>+30%</span></span>
            </label>
            <button
              type="button"
              className="btn btn-primary"
              disabled={busy || !used}
              onClick={() => onConvene(used, item, pct)}
            >
              {busy ? "Working…" : "Start team review"}
            </button>
          </div>
        </Card>
      </div>

      {ev && <MemoryModal id={ev.id} partition={ev.partition} onClose={() => setEv(null)} />}
    </div>
  );
}
