import { useState } from "react";
import type { Cell, DecisionRecord, HumanTouchLine } from "./types";
import { fmtMoney, fmtTime, humanize } from "./format";
import { Card, Chip, Empty, Skeleton, StatusChip, VerdictChip } from "./ui";

export function LineChips({ ids, lines }: { ids: string[]; lines: HumanTouchLine[] }) {
  if (!ids.length) return null;
  return <>{ids.map((id) => <Chip key={id} tone="violet" title={lines.find((l) => l.id === id)?.description ?? id}>{id}</Chip>)}</>;
}

const FILTERS = ["all", "pending", "auto", "approved", "rejected"] as const;

export function Ledger({ decisions, error, cells, lines, selected, busyId, dimIds, onSelect, onApprove, onReject }: {
  decisions?: DecisionRecord[]; error: string | null; cells: Cell[]; lines: HumanTouchLine[];
  selected: string | null; busyId: string | null; dimIds?: Set<string>;
  onSelect: (id: string) => void; onApprove: (id: string) => void; onReject: (id: string) => void;
}) {
  const [filter, setFilter] = useState<(typeof FILTERS)[number]>("all");
  const name = (id: string) => cells.find((c) => c.id === id)?.name ?? id;
  const pending = decisions?.filter((d) => d.approval_status === "pending").length ?? 0;
  const rows = decisions?.filter((d) => filter === "all" || d.approval_status === filter) ?? [];
  return (
    <Card title="Decision ledger" className="ledger"
      right={<div className="filters">{FILTERS.map((f) => (
        <button key={f} className={`pill ${filter === f ? "on" : ""}`} onClick={() => setFilter(f)}>
          {f}{f === "pending" && pending > 0 ? ` · ${pending}` : ""}
        </button>))}</div>}>
      {!decisions ? (error ? <Empty>Can't load decisions: {error}</Empty> : <Skeleton lines={4} />) :
        decisions.length === 0 ? <Empty>No decisions yet. Hit <b>Load synthetic week</b>, then <b>Run weekly reconciliation</b>.</Empty> :
        rows.length === 0 ? <Empty>No {filter} decisions.</Empty> : (
        <div className="table-wrap">
          <table className="tbl tbl-ledger">
            <thead><tr><th>Type</th><th>Cell</th><th className="num">Amount</th><th>Status</th><th>Policy</th><th /></tr></thead>
            <tbody>
              {rows.map((d) => (
                <tr key={d.id} className={`row ${selected === d.id ? "sel" : ""} ${dimIds?.has(d.id) ? "future" : ""}`} onClick={() => onSelect(d.id)} tabIndex={0}
                  onKeyDown={(e) => { if (e.key === "Enter") onSelect(d.id); }}>
                  <td className="c-type"><b>{humanize(d.decision_type)}</b><div className="sub">{d.partition_id} · {fmtTime(d.created_at)}</div></td>
                  <td className="nowrap c-cell">{name(d.cell_id)}</td>
                  <td className="num nowrap c-amt">{fmtMoney(d.proposed_action.amount)}</td>
                  <td className="c-status"><StatusChip status={d.approval_status} /></td>
                  <td className="c-policy">
                    {d.policy ? <div className="chips"><VerdictChip verdict={d.policy.verdict} /><LineChips ids={d.policy.matched_line_ids} lines={lines} /></div> : <span className="dim">—</span>}
                  </td>
                  <td className="c-act" onClick={(e) => e.stopPropagation()}>
                    {d.approval_status === "pending" && (
                      <div className="actions">
                        <button className="btn btn-sm btn-approve" disabled={busyId === d.id} onClick={() => onApprove(d.id)}>Approve</button>
                        <button className="btn btn-sm btn-danger" disabled={busyId === d.id} onClick={() => onReject(d.id)}>Reject</button>
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}
