import { useEffect } from "react";
import type { Cell, CellMetrics, DecisionRecord, EvolutionRecord } from "./types";
import { fmtNum, fmtPct, fmtTime, fmtUsd, humanize } from "./format";
import { Chip, Empty, StatusChip } from "./ui";

export const EVO_LABEL: Record<string, string> = {
  "cell.split": "SPLIT", "cell.merged": "MERGE", "cell.retired": "RETIRE", "cell.hibernated": "HIBERNATE", "cell.woken": "WAKE",
  "control.federated": "FEDERATE", "control.reclaimed": "RECLAIM", "org.fission": "FISSION",
};
export const evoLabel = (kind: string) => EVO_LABEL[kind] ?? kind.replace(/^cell\./, "").toUpperCase();
export const evoTone = (status: string, kind?: string) => (kind === "cell.hibernated" ? "hibernate" : status === "applied" ? "violet" : status === "proposed" ? "amber" : "neutral");

const SUBJECT_NOTE: Record<string, string> = { "cell.split": "split", "cell.merged": "merged" };

const fmtCheck = (n: number) => (Number.isInteger(n) ? fmtNum(n) : String(Math.round(n * 1000) / 1000));

/** override rate before → after, per cell, for every cell that did work in either window. */
function MetricsTable({ rec, cellName }: { rec: EvolutionRecord; cellName: (id: string) => string }) {
  const before = rec.metrics_before?.cells ?? {};
  const after = rec.metrics_after?.cells ?? {};
  const ids = [...new Set([...rec.subject_cell_ids, ...rec.result_cell_ids, ...Object.keys(before), ...Object.keys(after)])]
    .filter((id) => (before[id]?.tasks ?? 0) > 0 || (after[id]?.tasks ?? 0) > 0);
  if (!rec.metrics_before && !rec.metrics_after) return <p className="sub">No before/after metrics recorded.</p>;
  if (ids.length === 0) return <p className="sub">No cell handled tasks in either window.</p>;
  const cell = (m: CellMetrics | undefined, f: (m: CellMetrics) => string) => (m && m.tasks > 0 ? f(m) : "—");
  const tone = (b?: CellMetrics, a?: CellMetrics) =>
    b?.override_rate != null && a?.override_rate != null ? (a.override_rate < b.override_rate ? "good" : a.override_rate > b.override_rate ? "bad" : "") : "";
  return (
    <div className="table-wrap">
      <table className="tbl tbl-sm tbl-evo">
        <thead><tr><th>Cell</th><th className="num">Tasks</th><th className="num">Override rate</th><th className="num">Cost</th></tr></thead>
        <tbody>
          {ids.map((id) => {
            const b = before[id], a = after[id];
            return (
              <tr key={id}>
                <td>{cellName(id)}{rec.subject_cell_ids.includes(id) && SUBJECT_NOTE[rec.kind] && <span className="sub"> · {SUBJECT_NOTE[rec.kind]}</span>}
                  {rec.result_cell_ids.includes(id) && <span className="sub"> · new</span>}</td>
                <td className="num nowrap">{cell(b, (m) => String(m.tasks))} <i className="arrow">→</i> {cell(a, (m) => String(m.tasks))}</td>
                <td className={`num nowrap ${tone(b, a)}`}>{cell(b, (m) => fmtPct(m.override_rate))} <i className="arrow">→</i> <b>{cell(a, (m) => fmtPct(m.override_rate))}</b></td>
                <td className="num nowrap">{cell(b, (m) => fmtUsd(m.cost_usd))} <i className="arrow">→</i> {cell(a, (m) => fmtUsd(m.cost_usd))}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function EvolutionPanel({ rec, cells, decisions, busy, blocked, onClose, onApprove, onReject, onRevert, onOpenDecision }: {
  rec: EvolutionRecord | undefined; cells: Cell[]; decisions?: DecisionRecord[]; busy: boolean; blocked: boolean;
  onClose: () => void; onApprove: (id: string) => void; onReject: (id: string) => void; onRevert: (id: string) => void; onOpenDecision: (id: string) => void;
}) {
  useEffect(() => {
    const h = (e: KeyboardEvent) => { if (e.key === "Escape" && !blocked) onClose(); };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [onClose, blocked]);

  const cellName = (id: string) => cells.find((c) => c.id === id)?.name ?? id;
  const failed = rec?.checks.filter((c) => !c.passed).length ?? 0;
  const canRevert = rec?.status === "applied" && rec.kind === "cell.split";
  return (
    <>
      <div className="scrim" onClick={onClose} />
      <aside className="panel panel-evo" aria-label="Org evolution detail">
        <header className="panel-h">
          <div>
            <h2>{rec ? `${evoLabel(rec.kind)} · ${humanize(rec.rule_id)}` : "Evolution"}</h2>
            <code className="dim">{rec?.id}</code>
          </div>
          <button className="btn btn-sm" onClick={onClose} aria-label="Close">✕</button>
        </header>
        {!rec ? <Empty>Record not found (it may have been reloaded).</Empty> : (
          <div className="panel-b">
            <div className="chips">
              <Chip tone={evoTone(rec.status, rec.kind)}>{evoLabel(rec.kind)}</Chip>
              <StatusChip status={rec.status} />
              {rec.requires_owner && <Chip tone="amber" title="This change needs the owner's yes">owner-gated</Chip>}
              {rec.approved_by && <Chip title="who decided">by {rec.approved_by}</Chip>}
              <span className="sub">{fmtTime(rec.applied_at ?? rec.created_at)}</span>
            </div>

            {(rec.status === "proposed" || canRevert) && (
              <div className="panel-actions">
                {rec.status === "proposed" && <button className="btn btn-approve" disabled={busy} onClick={() => onApprove(rec.id)}>Approve</button>}
                {rec.status === "proposed" && <button className="btn btn-danger" disabled={busy} onClick={() => onReject(rec.id)}>Reject</button>}
                {canRevert && <button className="btn btn-danger" disabled={busy} onClick={() => onRevert(rec.id)}>Revert</button>}
              </div>
            )}

            <h3>Cells</h3>
            <p className="evo-flow">
              {rec.subject_cell_ids.map((id) => <Chip key={id} tone="blue">{cellName(id)}</Chip>)}
              <i className="arrow">→</i>
              {rec.result_cell_ids.length === 0 ? <span className="dim">nothing yet</span> : rec.result_cell_ids.map((id) => <Chip key={id} tone="green">{cellName(id)}</Chip>)}
            </p>

            <h3>Why</h3>
            <p>{rec.reason || <span className="dim">no reason recorded</span>}</p>
            {rec.est_reward_gain != null && (
              <p className="sub">Estimated gain {fmtNum(rec.est_reward_gain)} /day{rec.est_added_cost_usd_per_day != null && <> · added cost {fmtUsd(rec.est_added_cost_usd_per_day)}/day</>}</p>
            )}

            <h3>Checks <span className="dim">· {rec.checks.length - failed} of {rec.checks.length} passed</span></h3>
            {rec.checks.length === 0 ? <p className="sub">No checks recorded.</p> : (
              <div className="table-wrap">
                <table className="tbl tbl-sm tbl-checks">
                  <thead><tr><th /><th>Check</th><th className="num">Value</th><th className="num">Threshold</th></tr></thead>
                  <tbody>
                    {rec.checks.map((c) => (
                      <tr key={c.name} className={c.passed ? "" : "fail"}>
                        <td className={`tick ${c.passed ? "ok" : "no"}`} aria-label={c.passed ? "passed" : "failed"}>{c.passed ? "✓" : "✗"}</td>
                        <td>{humanize(c.name)}</td>
                        <td className="num">{fmtCheck(c.value)}</td>
                        <td className="num dim">{fmtCheck(c.threshold)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            <h3>Before → after</h3>
            <MetricsTable rec={rec} cellName={cellName} />
            {(rec.metrics_before?.active_cells != null || rec.metrics_after?.active_cells != null) && (
              <p className="sub">Active cells {rec.metrics_before?.active_cells ?? "—"} → {rec.metrics_after?.active_cells ?? "—"}
                {rec.metrics_before?.org_tokens_per_day != null && <> · org tokens/day {fmtNum(rec.metrics_before.org_tokens_per_day)} → {rec.metrics_after?.org_tokens_per_day != null ? fmtNum(rec.metrics_after.org_tokens_per_day) : "—"}</>}</p>
            )}

            <h3>Evidence decisions <span className="dim">· {rec.evidence_decision_ids.length}</span></h3>
            {rec.evidence_decision_ids.length === 0 ? <p className="sub">None linked.</p> : (
              <ul className="evo-ev">
                {rec.evidence_decision_ids.map((id) => {
                  const d = decisions?.find((x) => x.id === id);
                  return (
                    <li key={id}>
                      <button className="link" onClick={() => onOpenDecision(id)} title="Open decision detail">
                        {d ? humanize(d.decision_type) : "decision"} <code>{id.slice(0, 12)}…</code>
                      </button>
                      {d && <StatusChip status={d.approval_status} />}
                      {d && <span className="sub">{fmtTime(d.created_at)}</span>}
                    </li>
                  );
                })}
              </ul>
            )}
            {rec.evidence_memory_ids.length > 0 && (
              <details className="evo-mem"><summary>{rec.evidence_memory_ids.length} memory items cited</summary>
                <p className="mono wrap">{rec.evidence_memory_ids.join("  ")}</p></details>
            )}
          </div>
        )}
      </aside>
    </>
  );
}
