import { useEffect, useState } from "react";
import { api } from "./api";
import type { DecisionDetail, Finding, HumanTouchLine, MemoryCard, SharedClaim } from "./types";
import { fmtInr, fmtMoney, fmtNum, fmtTime, humanize, short } from "./format";
import { Chip, Empty, ResidencyChip, Skeleton, StatusChip, VerdictChip } from "./ui";

const isMoneyKey = (k: string) => /_inr$|^claim|^amount/.test(k);

function parseReport(m: MemoryCard): { findings: Finding[]; total?: string } | null {
  if (m.kind !== "reconciliation_report" || !m.content) return null;
  try {
    const j = JSON.parse(m.content);
    return Array.isArray(j.findings) ? { findings: j.findings, total: j.claim_total_inr } : null;
  } catch { return null; }
}

function Findings({ findings, total }: { findings: Finding[]; total?: string }) {
  return (
    <div className="table-wrap">
      <table className="tbl tbl-sm">
        <thead><tr><th>Order</th><th>Kind</th><th className="num">Claim</th></tr></thead>
        <tbody>
          {findings.map((f, i) => (
            <tr key={`${f.order_id}-${i}`} title={f.note}>
              <td><code>{f.order_id}</code></td>
              <td>{humanize(f.kind)}{f.note && <div className="sub">{f.note}</div>}</td>
              <td className="num nowrap">{fmtInr(f.claim_inr)}</td>
            </tr>
          ))}
        </tbody>
        {total != null && <tfoot><tr><td colSpan={2}>Total claim</td><td className="num nowrap">{fmtInr(total)}</td></tr></tfoot>}
      </table>
    </div>
  );
}

export function Evidence({ m, asPartition }: { m: MemoryCard; asPartition: string }) {
  const [full, setFull] = useState<MemoryCard | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const card = full ?? m;
  // reports are small and structured: fetch the full item when the list view truncated it
  useEffect(() => {
    if (m.kind === "reconciliation_report" && m.content_truncated) void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.id]);
  async function load() {
    setLoading(true); setErr(null);
    try { setFull(await api.memory(m.id, asPartition)); } catch (e) { setErr(e instanceof Error ? e.message : String(e)); } finally { setLoading(false); }
  }
  const report = parseReport(card);
  const text = card.content ?? card.content_preview ?? "";
  return (
    <li className="ev">
      <div className="ev-top">
        <Chip tone="blue">{humanize(card.kind)}</Chip>
        <code title="partition">{card.partition_id}</code>
        <ResidencyChip r={card.residency} />
        {card.synthetic && <Chip tone="synthetic">SYNTHETIC</Chip>}
      </div>
      {card.source_ref && <div className="sub mono">{card.source_ref}</div>}
      {report ? <Findings findings={report.findings} total={report.total} /> : (
        <>
          <pre className="preview">{short(text, 320) || "(empty)"}</pre>
          {card.content_truncated && !full && <button className="link" onClick={() => void load()} disabled={loading}>{loading ? "loading…" : "load full content"}</button>}
          {full && text.length > 320 && <details><summary>full content ({fmtNum(text.length)} chars)</summary><pre className="preview full">{text}</pre></details>}
        </>
      )}
      {err && <div className="err">{err}</div>}
    </li>
  );
}

export function DetailPanel({ id, lines, onClose, onApprove, onReject, refreshKey, busy, nameOf }: {
  nameOf: (id: string) => string; id: string; lines: HumanTouchLine[]; onClose: () => void; busy: boolean;
  onApprove: (id: string) => void; onReject: (id: string) => void; refreshKey: number;
}) {
  const [detail, setDetail] = useState<DecisionDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    api.decision(id).then((d) => { if (live) { setDetail(d); setError(null); } }).catch((e) => { if (live) setError(String(e.message ?? e)); });
    return () => { live = false; };
  }, [id, refreshKey]);
  useEffect(() => {
    const h = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [onClose]);

  const d = detail?.decision;
  const shared = (d?.proposed_action.params.from_shared_memory ?? []) as SharedClaim[];
  return (
    <>
      <div className="scrim" onClick={onClose} />
      <aside className="panel" aria-label="Decision detail">
        <header className="panel-h">
          <div>
            <h2>{d ? humanize(d.decision_type) : "Decision"}</h2>
            <code className="dim">{id}</code>
          </div>
          <button className="btn btn-sm" onClick={onClose} aria-label="Close">✕</button>
        </header>
        {error ? <Empty>{error}</Empty> : !d || !detail ? <Skeleton lines={6} /> : (
          <div className="panel-b">
            <div className="chips">
              <StatusChip status={d.approval_status} />
              {d.policy && <VerdictChip verdict={d.policy.verdict} />}
              <Chip>{d.partition_id}</Chip>
              <Chip title="routed to">{d.routed_to === "none" ? "deterministic" : d.routed_to}</Chip>
              <span className="amt">{fmtMoney(d.proposed_action.amount)}</span>
              <a className="btn btn-sm" href={`api/decisions/${encodeURIComponent(d.id)}/why?download=1`}
                 title="Download everything behind this decision as Markdown">Export why</a>
            </div>
            {d.approval_status === "pending" && (
              <div className="panel-actions">
                <button className="btn btn-primary" disabled={busy} onClick={() => onApprove(d.id)}>Approve</button>
                <button className="btn btn-danger" disabled={busy} onClick={() => onReject(d.id)}>Reject</button>
              </div>
            )}

            {Object.keys(d.proposed_action.params).length > 0 && (
              <>
                <h3>Proposed action <span className="dim">· {d.proposed_action.kind}</span></h3>
                <dl className="kv">
                  {Object.entries(d.proposed_action.params).filter(([, v]) => typeof v !== "object").map(([k, v]) => (
                    <div key={k}><dt>{humanize(k)}</dt><dd className="wrap">{typeof v === "number" ? fmtNum(v) : String(v)}</dd></div>
                  ))}
                </dl>
              </>
            )}

            {shared.length > 0 && (
              <>
                <h3>Learned from another cell <Chip tone="green">{fmtInr(shared.reduce((a, s) => a + Number(s.claim_inr), 0))}</Chip></h3>
                <p>{shared.length === 1 ? "1 of these claims exists" : `${shared.length} of these claims exist`} only because another cell wrote down why the refund happened. The order rows don't say.</p>
                <ul className="reasons">
                  {shared.map((s) => (
                    <li key={s.order_id}>
                      <code>{s.order_id}</code> · {fmtInr(Number(s.claim_inr))} · {humanize(s.reason)} · from <b>{nameOf(s.author_cell_id)}</b>
                    </li>
                  ))}
                </ul>
              </>
            )}

            <h3>Rationale</h3>
            <p>{d.rationale || <span className="dim">none recorded</span>}</p>
            {d.route_rationale && <p className="sub">Router: {d.route_rationale}</p>}

            {d.proposed_action.draft && (<><h3>Draft dispute text{d.proposed_action.external_facing && <Chip tone="amber"> external-facing</Chip>}</h3><pre className="draft">{d.proposed_action.draft}</pre></>)}

            {d.actual_outcome && (
              <>
                <h3>Outcome <span className="dim">· {d.actual_outcome.source}</span></h3>
                <dl className="kv">
                  {Object.entries(d.actual_outcome.values).map(([k, v]) => (
                    <div key={k}><dt>{humanize(k)}</dt><dd>{isMoneyKey(k) ? fmtInr(v) : fmtNum(v)}</dd></div>
                  ))}
                </dl>
                {d.actual_outcome.note && <p className="sub">{d.actual_outcome.note}</p>}
              </>
            )}

            <h3>Policy</h3>
            {d.policy ? (
              <>
                <ul className="reasons">{d.policy.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>
                {d.policy.matched_line_ids.length === 0 ? <p className="sub">No human-touch lines matched.</p> : (
                  <ul className="lines">
                    {d.policy.matched_line_ids.map((lid) => {
                      const l = lines.find((x) => x.id === lid);
                      return <li key={lid}><Chip tone="violet">{lid}</Chip> {l?.description}</li>;
                    })}
                  </ul>
                )}
                <p className="sub">executor: {d.policy.executor} · effective autonomy: {["suggest", "approve", "auto"][d.policy.effective_autonomy] ?? d.policy.effective_autonomy}
                  {d.approved_by && <> · by {d.approved_by}</>}</p>
              </>
            ) : <p className="dim">No policy verdict yet.</p>}

            <h3>Evidence trace <span className="dim">· {detail.evidence.length} memory items</span></h3>
            {detail.evidence.length === 0 ? <Empty>No evidence linked.</Empty> : (
              <ul className="evlist">{detail.evidence.map((m) => <Evidence key={m.id} m={m} asPartition={d.partition_id} />)}</ul>
            )}
            <p className="sub">created {fmtTime(d.created_at)}{d.resolved_at && <> · resolved {fmtTime(d.resolved_at)}</>}</p>
          </div>
        )}
      </aside>
    </>
  );
}
