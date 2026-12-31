import { helperName, plainText, placeName, appName, orderShort } from "./plain";
import { useState } from "react";
import { capName } from "./capNames";
import type { Cell, DecisionRecord, HumanTouchLine, OrgData, PrepRoute } from "./types";
import { fmtClock, fmtMoney } from "./format";
import { Card, DIAL_LEVELS, DIAL_WORD, Empty, Skeleton, StatusChip, Tabs, Tag, VerdictChip, type TabItem } from "./ui";
import { findLockLine } from "./AutonomyPanel";

export type LedgerFilter = "all" | "pending" | "auto" | "approved" | "rejected";

export function LineChips({ ids, lines }: { ids: string[]; lines: HumanTouchLine[] }) {
  if (!ids.length) return null;
  return (
    <>
      {ids.map((id) => (
        <Tag key={id} title={lines.find((l) => l.id === id)?.description ?? id}>
          {id === "owner_defined_work" ? "Only you decide" : id}
        </Tag>
      ))}
    </>
  );
}

function fmtHHMM(iso: string | undefined | null): string {
  const full = fmtClock(iso);
  return full.length >= 5 && full.includes(":") ? full.slice(0, 5) : full;
}

export function subjectOf(d: DecisionRecord): string {
  const p = d.proposed_action.params ?? {};
  if (d.capability === "work.review") return String(p.action);
  const platform = typeof p.platform === "string" ? p.platform : null;
  const orderId = typeof p.order_id === "string" ? p.order_id : null;
  if (platform && orderId) return `${appName(platform)} · ${orderShort(orderId)}`;
  if (orderId) return orderShort(orderId);
  if (typeof p.client === "string") return p.client;
  if (typeof p.outlet_id === "string") return placeName(p.outlet_id);
  if (typeof p.item === "string") return p.item;
  return placeName(d.partition_id);
}

const ISSUE_WORDS: Record<string, string> = {
  missing_supplier_trn: "Supplier invoice has no tax number",
  platform_statement_mismatch: "Delivery-app statement doesn't match our books",
  refund_missing_credit_note: "Refund given without a credit note",
};
const PLATFORM = (s: string) => appName(s);
const CAPS = (s: string) => (s ? s[0].toUpperCase() + s.slice(1) : s);
const tailNum = (id: string) => `#${id.split("-").pop() ?? id}`;

/** One short second line that tells similar rows apart. Stored decision data only; null when there is nothing to add. */
export function detailLine(d: DecisionRecord): string | null {
  const p = (d.proposed_action.params ?? {}) as Record<string, unknown>;
  if (d.capability === "work.review") return p.due ? `Due ${p.due} · ${p.timing}` : null;
  if (d.capability === "payout.raise_dispute" && Array.isArray(p.order_ids) && p.order_ids.length) {
    const ids = p.order_ids.map(String);
    const who = typeof p.platform === "string" ? `${PLATFORM(p.platform)} · ` : "";
    return ids.length === 1
      ? `${who}Order ${tailNum(ids[0])} · 1 order`
      : `${who}${ids.length} orders, starting with ${tailNum(ids[0])}`;
  }
  if (d.capability === "compliance.fix_issue" && typeof p.issue_type === "string") {
    const what = ISSUE_WORDS[p.issue_type] ?? CAPS(p.issue_type.replace(/_/g, " "));
    const ref = typeof p.ref_id === "string" ? ` · ${tailNum(p.ref_id)}` : "";
    const amt = typeof p.amount_aed === "string" ? ` · AED ${p.amount_aed}` : "";
    return `${what}${ref}${amt}`;
  }
  return null;
}

export function Ledger({
  decisions,
  error,
  org,
  cells,
  lines,
  selected,
  busyId,
  dimIds,
  filter: controlledFilter,
  onFilterChange,
  onSelect,
  onApprove,
  onReject,
}: {
  decisions?: DecisionRecord[];
  error: string | null;
  org?: OrgData;
  cells: Cell[];
  lines: HumanTouchLine[];
  selected: string | null;
  busyId: string | null;
  dimIds?: Set<string>;
  filter?: LedgerFilter;
  onFilterChange?: (f: LedgerFilter) => void;
  onSelect: (id: string) => void;
  onApprove: (id: string) => void;
  onReject: (id: string) => void;
}) {
  const [innerFilter, setInnerFilter] = useState<LedgerFilter>("all");
  const filter = controlledFilter ?? innerFilter;
  const setFilter = onFilterChange ?? setInnerFilter;

  const cellMap = new Map((org?.cells ?? cells).map((c) => [c.id, c]));
  const pending = decisions?.filter((d) => d.approval_status === "pending").length ?? 0;
  const rows = decisions?.filter((d) => filter === "all" || d.approval_status === filter) ?? [];

  const filterItems: TabItem<LedgerFilter>[] = [
    { value: "all", label: "All" },
    { value: "pending", label: "Needs you", count: pending },
    { value: "auto", label: "Done alone" },
    { value: "approved", label: "Approved" },
    { value: "rejected", label: "Rejected" },
  ];

  return (
    <Card
      title={<span title="ledger">What the team did</span>}
      sub="recent decisions: who did what, and what is waiting for you"
      className="ledger"
      flush
      right={<Tabs items={filterItems} value={filter} onChange={setFilter} label="Filter decisions" />}
    >
      {!decisions ? (
        error ? <Empty>Can't load decisions: {error}</Empty> : <Skeleton lines={5} />
      ) : decisions.length === 0 ? (
        <Empty>No decisions yet. Open <b>Demo controls</b>, choose <b>Load an example week</b>, then <b>Run weekly check</b>.</Empty>
      ) : rows.length === 0 ? (
        <Empty>No {filter === "pending" ? "waiting" : filter === "auto" ? "done-alone" : filter} decisions.</Empty>
      ) : (
        <div className="table-wrap">
          <table className="tbl tbl-ledger">
            <thead>
              <tr>
                <th>Time</th>
                <th title="capability">Job</th>
                <th title="cell">Helper</th>
                <th>Subject</th>
                <th className="num">Amount</th>
                <th title="dial">How much it may do alone</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((d) => {
                const cell = cellMap.get(d.cell_id);
                const hasDial = cell != null && Object.prototype.hasOwnProperty.call(cell.autonomy, d.capability);
                const lockLine = findLockLine(d.capability, lines);
                const isHumanOnly =
                  (d.policy?.verdict === "deny" && d.policy.matched_line_ids.length > 0) ||
                  (d.approval_status === "denied" && Boolean(lockLine));
                const route = d.proposed_action.params.route as PrepRoute | undefined;
                const isShadow = d.approval_status === "proposed" && route?.acted_by === "baseline_stub";
                const dialLocked = isHumanOnly || Boolean(lockLine);
                const lockDesc =
                  (d.policy?.matched_line_ids.length
                    ? lines.find((l) => l.id === d.policy!.matched_line_ids[0])?.description
                    : undefined) ?? lockLine?.description;

                return (
                  <tr
                    key={d.id}
                    className={`row ${selected === d.id ? "sel" : ""} ${dimIds?.has(d.id) ? "future" : ""}`}
                    onClick={() => onSelect(d.id)}
                    tabIndex={0}
                    onKeyDown={(e) => { if (e.key === "Enter") onSelect(d.id); }}
                  >
                    <td className="mono-sm dim nowrap c-time" title={d.created_at}>
                      {fmtHHMM(d.created_at)}
                    </td>
                    <td className="nowrap c-cap" title={d.capability}>{capName(d.capability)}</td>
                    <td className="c-cell cell-name" title={cell?.name}>{cell ? helperName(cell.name) : d.cell_id}</td>
                    <td className="sec c-subj">{plainText(subjectOf(d))}{detailLine(d) && <div className="needs-sub">{detailLine(d)}</div>}</td>
                    <td className={`mono num nowrap c-amt ${d.proposed_action.amount ? "" : "faint"}`}>
                      {fmtMoney(d.proposed_action.amount)}
                    </td>
                    <td className="c-dial">
                      {hasDial ? (
<span className="nowrap" title={dialLocked ? (lockDesc ?? "Fixed rule: only you") : undefined}>
                          {dialLocked ? "Only you" : DIAL_WORD[DIAL_LEVELS[cell!.autonomy[d.capability] ?? 0] ?? "SUGGEST"]}
                        </span>
                      ) : (
                        <span className="mono faint">—</span>
                      )}
                    </td>
                    <td className="c-status nowrap">
                      {isHumanOnly ? (
                        <StatusChip status="denied" label="Human only" tone="red" />
                      ) : isShadow ? (
                        <StatusChip status="proposed" label="Practice mode (not acting yet)" tone="neutral" />
                      ) : (
                        <StatusChip status={d.approval_status} />
                      )}
                    </td>
                    <td className="c-policy-mob">
                      {d.policy && (
                        <div className="chips">
                          <VerdictChip verdict={d.policy.verdict} humanOnly={isHumanOnly} />
                          <LineChips ids={d.policy.matched_line_ids} lines={lines} />
                        </div>
                      )}
                    </td>
                    <td className="c-act" onClick={(e) => e.stopPropagation()}>
                      {d.approval_status === "pending" && (
                        <div className="actions">
                          <button
                            type="button"
                            className="btn btn-sm btn-primary"
                            disabled={busyId === d.id}
                            onClick={() => onApprove(d.id)}
                          >
                            Approve
                          </button>
                          <button
                            type="button"
                            className="btn btn-sm btn-ghost"
                            disabled={busyId === d.id}
                            onClick={() => onReject(d.id)}
                          >
                            Reject
                          </button>
                        </div>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}
