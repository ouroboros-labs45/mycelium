import { helperName, plainText, ruleShown } from "./plain";
import { useEffect } from "react";
import type { Cell, CellMetrics, DecisionRecord, EvolutionRecord } from "./types";
import { fmtNum, fmtPct, fmtTime, fmtUsd, humanize } from "./format";
import { Card, Chip, Dot, Empty, JudgeDetails, StatusChip } from "./ui";

export const EVO_LABEL: Record<string, string> = {
  "cell.split": "Split",
  "cell.merged": "Merge",
  "cell.retired": "Retire",
  "cell.hibernated": "Hibernate",
  "cell.woken": "Wake",
  "control.federated": "Keep UAE data in UAE",
  "control.reclaimed": "Reclaim",
  "org.fission": "Split into two helpers",
};
export const evoLabel = (kind: string) => {
  if (EVO_LABEL[kind]) return EVO_LABEL[kind];
  const s = kind.replace(/^cell\./, "").replace(/[_.]/g, " ");
  return s ? s[0].toUpperCase() + s.slice(1) : s;
};
const FEDERATE_PLAIN =
  "UAE data has to stay in the UAE, so the team suggests a separate local helper for the Karama shop. It only makes suggestions at first, and it needs your yes.";
const isFederate = (rec: EvolutionRecord) => rec.kind === "control.federated" || rec.rule_id === "federate.v1";

export const evoTone = (status: string) => (status === "applied" ? "violet" : status === "proposed" ? "amber" : "neutral");

const SUBJECT_NOTE: Record<string, string> = { "cell.split": "split", "cell.merged": "merged" };
const fmtCheck = (n: number) => (Number.isInteger(n) ? fmtNum(n) : String(Math.round(n * 1000) / 1000));

function MetricsTable({ rec, cellName }: { rec: EvolutionRecord; cellName: (id: string) => string }) {
  const before = rec.metrics_before?.cells ?? {};
  const after = rec.metrics_after?.cells ?? {};
  const ids = [...new Set([...rec.subject_cell_ids, ...rec.result_cell_ids, ...Object.keys(before), ...Object.keys(after)])]
    .filter((id) => (before[id]?.tasks ?? 0) > 0 || (after[id]?.tasks ?? 0) > 0);
  if (!rec.metrics_before && !rec.metrics_after) return <p className="sub" style={{ padding: "8px 16px" }}>No before/after metrics recorded.</p>;
  if (ids.length === 0) return <p className="sub" style={{ padding: "8px 16px" }}>No helper handled tasks in either window.</p>;
  const val = (m: CellMetrics | undefined, f: (m: CellMetrics) => string) => (m && m.tasks > 0 ? f(m) : "—");
  const tone = (b?: CellMetrics, a?: CellMetrics) =>
    b?.override_rate != null && a?.override_rate != null
      ? a.override_rate < b.override_rate ? "good" : a.override_rate > b.override_rate ? "bad" : ""
      : "";
  return (
    <div className="table-wrap">
      <table className="tbl tbl-sm tbl-evo">
        <thead>
          <tr>
            <th title="cell">Helper</th>
            <th className="num">Tasks</th>
            <th className="num">Owner fixes</th>
            <th className="num">Cost/day</th>
          </tr>
        </thead>
        <tbody>
          {ids.map((id) => {
            const b = before[id], a = after[id];
            return (
              <tr key={id}>
                <td>
                  <span className="cell-name">{cellName(id)}</span>
                  {rec.subject_cell_ids.includes(id) && SUBJECT_NOTE[rec.kind] && <span className="sub"> · {SUBJECT_NOTE[rec.kind]}</span>}
                  {rec.result_cell_ids.includes(id) && <span className="sub"> · new</span>}
                </td>
                <td className="mono-sm num nowrap">{val(b, (m) => String(m.tasks))} <i className="arrow">→</i> {val(a, (m) => String(m.tasks))}</td>
                <td className={`mono-sm num nowrap ${tone(b, a)}`}>{val(b, (m) => fmtPct(m.override_rate))} <i className="arrow">→</i> {val(a, (m) => fmtPct(m.override_rate))}</td>
                <td className="mono-sm num nowrap">{val(b, (m) => fmtUsd(m.cost_usd))} <i className="arrow">→</i> {val(a, (m) => fmtUsd(m.cost_usd))}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function EvolutionBody({
  rec,
  cells,
  decisions,
  busy,
  onApprove,
  onReject,
  onRevert,
  onOpenDecision,
  inline = false,
}: {
  rec: EvolutionRecord;
  cells: Cell[];
  decisions?: DecisionRecord[];
  busy: boolean;
  onApprove: (id: string) => void;
  onReject: (id: string) => void;
  onRevert: (id: string) => void;
  onOpenDecision: (id: string) => void;
  inline?: boolean;
}) {
  const cellName = (id: string) => helperName(cells.find((c) => c.id === id)?.name) || id;
  const canRevert = rec.status === "applied" && (rec.kind === "cell.split" || rec.kind === "cell.hibernated");

  const bodyContent = (
    <>
      <div className="evo-reason">
        <p>{(isFederate(rec) ? FEDERATE_PLAIN : plainText(rec.reason)) || <span className="dim">No reason recorded.</span>}</p>
        <div className="chips">
          <StatusChip status={rec.status} />
          {rec.requires_owner && (
            <Chip tone="amber">{rec.approved_by ? "You said yes" : "Needs your yes"}</Chip>
          )}
          {rec.approved_by && <span className="sub">by {rec.approved_by}</span>}
          <span className="sub">{fmtTime(rec.applied_at ?? rec.created_at)}</span>
        </div>
        <div className="evo-flow">
          <span className="sub" title="cells">Helpers:</span>
          {rec.subject_cell_ids.map((id) => <span key={id} className="cell-name">{cellName(id)}</span>)}
          <span className="arrow">→</span>
          {rec.result_cell_ids.length === 0
            ? <span className="dim">none</span>
            : rec.result_cell_ids.map((id) => <span key={id} className="cell-name">{cellName(id)}</span>)}
        </div>
        {rec.status === "proposed" && (
          <div className="kv-inline">
            <button type="button" className="btn btn-primary btn-sm" disabled={busy} onClick={() => onApprove(rec.id)}>Approve</button>
            <button type="button" className="btn btn-ghost btn-sm" disabled={busy} onClick={() => onReject(rec.id)}>Reject</button>
          </div>
        )}
      </div>

      <div style={{ padding: "0 16px 12px" }}>
        <JudgeDetails>
        {rec.est_reward_gain != null && (
          <p className="sub">
            Estimated gain {fmtNum(rec.est_reward_gain)}/day
            {rec.est_added_cost_usd_per_day != null && <> · added cost {fmtUsd(rec.est_added_cost_usd_per_day)}/day</>}
          </p>
        )}
          {isFederate(rec) && rec.reason && <p className="mono-sm wrap" title="Original wording from the backend">{rec.reason}</p>}
      {rec.checks.length > 0 && (
            <div className="table-wrap">
              <table className="tbl tbl-sm tbl-checks">
                <thead>
                  <tr>
                    <th>Check</th>
                    <th className="num">Value</th>
                    <th className="num">Threshold</th>
                  </tr>
                </thead>
                <tbody>
                  {rec.checks.map((c) => (
                    <tr key={c.name}>
                      <td className="chk-name">
                        <Dot tone={c.passed ? "accent" : "redline"} />
                        <span title={c.name}>{plainText(humanize(c.name))}</span>
                      </td>
                      <td className="mono-sm num">{fmtCheck(c.value)}</td>
                      <td className="mono-sm num dim">{fmtCheck(c.threshold)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="eyebrow evo-section-lbl">Before → after</div>
          <MetricsTable rec={rec} cellName={cellName} />

          <span className="mono-sm dim" title={rec.id}>{"#" + rec.id.slice(-4)}</span>
        </JudgeDetails>
      </div>

      {!inline && (
        <div style={{ padding: "12px 16px" }}>
          <div className="eyebrow" style={{ marginBottom: 8 }}>Evidence decisions · {rec.evidence_decision_ids.length}</div>
          {rec.evidence_decision_ids.length === 0 ? (
            <p className="sub">None linked.</p>
          ) : (
            <ul className="evo-ev">
              {rec.evidence_decision_ids.map((id) => {
                const d = decisions?.find((x) => x.id === id);
                return (
                  <li key={id}>
                    <button type="button" className="link" onClick={() => onOpenDecision(id)}>
                      {d ? humanize(d.decision_type) : "Decision"} <span className="mono-sm dim">{id.slice(0, 12)}…</span>
                    </button>
                    {d && <StatusChip status={d.approval_status} />}
                  </li>
                );
              })}
            </ul>
          )}
          {rec.evidence_memory_ids.length > 0 && (
            <details className="evo-mem" style={{ marginTop: 12 }}>
              <summary><Dot tone="memory" />{rec.evidence_memory_ids.length} memory items cited</summary>
              <p className="mono wrap">{rec.evidence_memory_ids.join("  ")}</p>
            </details>
          )}
        </div>
      )}
    </>
  );

  if (inline) {
    return (
      <Card
        flush
        title={
          <span className="kv-inline">
            <Dot tone="memory" />
            <span>{evoLabel(rec.kind)}</span>
          </span>
        }
        sub={<span className="mono-sm" title={rec.rule_id}>{ruleShown(rec.rule_id)}</span>}
        right={
          canRevert ? (
            <button type="button" className="btn btn-danger btn-sm" disabled={busy} onClick={() => onRevert(rec.id)}>
              {rec.kind === "cell.hibernated" ? "Undo pause" : "Undo split"}
            </button>
          ) : undefined
        }
        foot={
          <>
            <span>Evidence: {rec.evidence_decision_ids.length} decisions</span>
            {rec.evidence_memory_ids.length > 0 && <span>· {rec.evidence_memory_ids.length} memory items</span>}
          </>
        }
      >
        {bodyContent}
      </Card>
    );
  }

  return bodyContent;
}

export function EvolutionPanel({
  rec,
  cells,
  decisions,
  busy,
  blocked,
  onClose,
  onApprove,
  onReject,
  onRevert,
  onOpenDecision,
}: {
  rec: EvolutionRecord | undefined;
  cells: Cell[];
  decisions?: DecisionRecord[];
  busy: boolean;
  blocked: boolean;
  onClose: () => void;
  onApprove: (id: string) => void;
  onReject: (id: string) => void;
  onRevert: (id: string) => void;
  onOpenDecision: (id: string) => void;
}) {
  useEffect(() => {
    const h = (e: KeyboardEvent) => { if (e.key === "Escape" && !blocked) onClose(); };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [onClose, blocked]);

  const canRevert = rec?.status === "applied" && (rec.kind === "cell.split" || rec.kind === "cell.hibernated");

  return (
    <>
      <div className="scrim" onClick={onClose} />
      <aside className="panel panel-evo" aria-label="Team change detail">
        <header className="panel-h">
          <div className="panel-h-title">
            <Dot tone="memory" />
            <h2>{rec ? evoLabel(rec.kind) : "Team change"}</h2>
            {rec && <span className="mono-sm dim" title={rec.rule_id}>{ruleShown(rec.rule_id)}</span>}
          </div>
          <div className="kv-inline">
            {canRevert && rec && (
              <button type="button" className="btn btn-danger btn-sm" disabled={busy} onClick={() => onRevert(rec.id)}>
                {rec.kind === "cell.hibernated" ? "Undo pause" : "Undo split"}
              </button>
            )}
            <button type="button" className="btn btn-ghost btn-sm" onClick={onClose}>Close</button>
          </div>
        </header>
        {!rec ? (
          <div className="panel-b"><Empty>Record not found (it may have been reloaded).</Empty></div>
        ) : (
          <div className="panel-b" style={{ padding: 0, gap: 0 }}>
            <EvolutionBody
              rec={rec}
              cells={cells}
              decisions={decisions}
              busy={busy}
              onApprove={onApprove}
              onReject={onReject}
              onRevert={onRevert}
              onOpenDecision={onOpenDecision}
            />
          </div>
        )}
      </aside>
    </>
  );
}
