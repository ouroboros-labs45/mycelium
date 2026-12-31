import { plainText, placeName, appName, orderShort, maskApps, maskDeep } from "./plain";
import { useEffect, useState } from "react";
import { capName } from "./capNames";
import { api, scopedUrl } from "./api";
import type { Cell, DecisionDetail, Finding, HumanTouchLine, MemoryCard, OrgData, SharedClaim } from "./types";
import { fmtInr, fmtMoney, fmtNum, fmtTime, humanize, short } from "./format";
import { Chip, Dial, Dot, Empty, ResidencyChip, Skeleton, Tag, VerdictChip, type DotTone } from "./ui";
import { findLockLine } from "./AutonomyPanel";

const isMoneyKey = (k: string) => /_inr$|^claim|^amount/.test(k);

function sentenceCase(s: string): string {
  const c = humanize(s);
  return c ? c[0].toUpperCase() + c.slice(1) : c;
}

function statusDot(status: string, humanOnly: boolean): DotTone {
  if (humanOnly || status === "rejected" || status === "denied") return "redline";
  if (status === "pending" || status === "proposed") return "wait";
  if (status === "approved" || status === "executed" || status === "auto") return "accent";
  return "idle";
}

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
              <td className="mono-sm">{f.order_id}</td>
              <td>{sentenceCase(f.kind)}{f.note && <div className="sub">{plainText(f.note)}</div>}</td>
              <td className="mono-sm num nowrap">{fmtInr(f.claim_inr)}</td>
            </tr>
          ))}
        </tbody>
        {total != null && (
          <tfoot>
            <tr>
              <td colSpan={2}>Total claim</td>
              <td className="mono-sm num nowrap">{fmtInr(total)}</td>
            </tr>
          </tfoot>
        )}
      </table>
    </div>
  );
}

export function Evidence({ m, asPartition }: { m: MemoryCard; asPartition: string }) {
  const [full, setFull] = useState<MemoryCard | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const card = full ?? m;

  useEffect(() => {
    if (m.kind === "reconciliation_report" && m.content_truncated) void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.id]);

  async function load() {
    setLoading(true); setErr(null);
    try { setFull(maskDeep(await api.memory(m.id, asPartition))); } catch (e) { setErr(e instanceof Error ? e.message : String(e)); } finally { setLoading(false); }
  }

  const report = parseReport(card);
  const text = card.content ?? card.content_preview ?? "";

  return (
    <li className="ev">
      <div className="ev-top">
        <Dot tone="memory" />
        <span className="ev-title">{sentenceCase(card.kind)}</span>
        {card.synthetic && <Tag title="synthetic">Made-up data</Tag>}
      </div>
      <div className="ev-src">
        <span title={card.partition_id}>{placeName(card.partition_id)}</span> · <ResidencyChip r={card.residency} />
        {card.source_ref && <> · {card.source_ref}</>}
      </div>
      <div className="ev-body">
        {report ? (
          <Findings findings={report.findings} total={report.total} />
        ) : (
          <>
            <pre className="preview">{short(text, 320) || "(empty)"}</pre>
            {card.content_truncated && !full && (
              <button type="button" className="link" onClick={() => void load()} disabled={loading}>
                {loading ? "Working…" : "Load full content"}
              </button>
            )}
            {full && text.length > 320 && (
              <details>
                <summary>Full content ({fmtNum(text.length)} chars)</summary>
                <pre className="preview full">{text}</pre>
              </details>
            )}
          </>
        )}
        {err && <div className="err">{err}</div>}
      </div>
    </li>
  );
}

function subjectSummary(d: DecisionDetail["decision"]): string {
  const p = d.proposed_action.params ?? {};
  const parts: string[] = [];
  if (typeof p.platform === "string") parts.push(appName(p.platform));
  if (typeof p.order_id === "string") parts.push(orderShort(p.order_id));
  else if (typeof p.outlet_id === "string") parts.push(placeName(p.outlet_id));
  else if (typeof p.client === "string") parts.push(p.client);
  else parts.push(placeName(d.partition_id));
  return parts.join(" · ");
}

export function DetailPanel({
  id,
  org,
  cells,
  lines,
  onClose,
  onApprove,
  onReject,
  refreshKey,
  busy,
  nameOf,
}: {
  nameOf: (id: string) => string;
  id: string;
  org?: OrgData;
  cells?: Cell[];
  lines: HumanTouchLine[];
  onClose: () => void;
  busy: boolean;
  onApprove: (id: string) => void;
  onReject: (id: string) => void;
  refreshKey: number;
}) {
  const [detail, setDetail] = useState<DecisionDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    api.decision(id)
      .then((d) => { if (live) { setDetail(maskDeep(d)); setError(null); } })
      .catch((e) => { if (live) setError(String(e.message ?? e)); });
    return () => { live = false; };
  }, [id, refreshKey]);

  useEffect(() => {
    const h = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [onClose]);

  const d = detail?.decision;
  const shared = (d?.proposed_action.params.from_shared_memory ?? []) as SharedClaim[];
  const cell = d ? (org?.cells ?? cells ?? []).find((c) => c.id === d.cell_id) : undefined;
  const hasDial = Boolean(d && cell && Object.prototype.hasOwnProperty.call(cell.autonomy, d.capability));
  const lockLine = d ? findLockLine(d.capability, lines) : undefined;
  const isHumanOnly = Boolean(
    d && ((d.policy?.verdict === "deny" && d.policy.matched_line_ids.length > 0) || (d.approval_status === "denied" && lockLine)),
  );
  const residency = d ? (org?.partitions.find((p) => p.id === d.partition_id)?.residency ?? "GLOBAL") : "GLOBAL";
  const scalarParams = d ? Object.entries(d.proposed_action.params).filter(([, v]) => v != null && typeof v !== "object") : [];

  return (
    <>
      <div className="scrim" onClick={onClose} />
      <aside className="panel" aria-label="Decision detail">
        <header className="panel-h">
          <div className="panel-h-title">
            {d && <Dot tone={statusDot(d.approval_status, isHumanOnly)} />}
            <h2>{d ? sentenceCase(d.decision_type) : "Decision"}</h2>
            {d && <span className="mono-sm dim" title={d.capability}>{capName(d.capability)}</span>}
          </div>
          <button type="button" className="btn btn-ghost btn-sm" onClick={onClose}>Close</button>
        </header>

        {error ? (
          <div className="panel-b"><Empty>{error}</Empty></div>
        ) : !d || !detail ? (
          <div className="panel-b"><Skeleton lines={6} /></div>
        ) : (
          <>
            <div className="panel-b">
              <div className="detail-headline">
                {d.proposed_action.amount ? (
                  <>
                    <span className="detail-amt">{fmtMoney(d.proposed_action.amount)}</span>
                    <span className="detail-sub">{humanize(d.proposed_action.kind)} · {subjectSummary(d)}</span>
                  </>
                ) : (
                  <>
                    <span className="detail-title">{sentenceCase(d.proposed_action.kind)}</span>
                    <span className="detail-sub">{subjectSummary(d)}</span>
                  </>
                )}
              </div>

              <p className="detail-rationale" data-plain>
                {plainText(d.rationale) || <span className="dim">No rationale recorded.</span>}
              </p>
              {d.route_rationale && <p className="sub">Router: {plainText(d.route_rationale)}</p>}

              <dl className="kv">
                <div>
                  <dt title="cell">Helper</dt>
                  <dd>{nameOf(d.cell_id)} <span className="mono-sm dim" title={d.partition_id}>· {placeName(d.partition_id)}</span></dd>
                </div>
                <div>
                  <dt title="dial">How much it may do alone</dt>
                  <dd>
                    {hasDial ? (
                      <Dial
                        level={cell!.autonomy[d.capability] ?? 0}
                        locked={isHumanOnly || Boolean(lockLine)}
                        lockReason={lockLine?.description && maskApps(lockLine.description)}
                        readOnly
                      />
                    ) : (
                      <span className="mono-sm faint">—</span>
                    )}
                  </dd>
                </div>
                <div>
                  <dt>Policy</dt>
                  <dd>
                    <div className="kv-inline">
                      {d.policy ? <VerdictChip verdict={d.policy.verdict} humanOnly={isHumanOnly} /> : <span className="faint">—</span>}
                      {d.proposed_action.external_facing && <span className="dim">· external-facing</span>}
                      {d.proposed_action.reversible && <span className="dim">· reversible</span>}
                    </div>
                  </dd>
                </div>
                <div>
                  <dt>Routed to</dt>
                  <dd><Tag>{d.routed_to === "none" ? "deterministic" : d.routed_to}</Tag></dd>
                </div>
                <div>
                  <dt>Residency</dt>
                  <dd><ResidencyChip r={residency} /></dd>
                </div>
                {shared.length > 0 && (
                  <div>
                    <dt>Without sharing</dt>
                    <dd>With private memory, this claim is never made.</dd>
                  </div>
                )}
              </dl>

              {scalarParams.length > 0 && (
                <>
                  <div className="eyebrow">Parameters</div>
                  <dl className="kv">
                    {scalarParams.map(([k, v]) => (
                      <div key={k}>
                        <dt>{sentenceCase(k)}</dt>
                        <dd className="wrap">{typeof v === "number" ? fmtNum(v) : String(v)}</dd>
                      </div>
                    ))}
                  </dl>
                </>
              )}

              {d.proposed_action.draft && (
                <>
                  <div className="kv-inline">
                    <span className="eyebrow">Draft</span>
                    <Chip tone="amber">Draft{d.proposed_action.external_facing ? " · simulated delivery" : ""}</Chip>
                  </div>
                  <pre className="draft">{d.proposed_action.draft}</pre>
                </>
              )}

              {d.actual_outcome && (
                <>
                  <div className="eyebrow">Outcome · {d.actual_outcome.source}</div>
                  <dl className="kv">
                    {Object.entries(d.actual_outcome.values).map(([k, v]) => (
                      <div key={k}>
                        <dt>{sentenceCase(k)}</dt>
                        <dd className="mono-sm">{isMoneyKey(k) ? fmtInr(v) : fmtNum(v)}</dd>
                      </div>
                    ))}
                  </dl>
                  {d.actual_outcome.note && <p className="sub">{plainText(d.actual_outcome.note)}</p>}
                </>
              )}

              {d.policy && (d.policy.reasons.length > 0 || d.policy.matched_line_ids.length > 0) && (
                <>
                  <div className="eyebrow">Policy details</div>
                  {d.policy.reasons.length > 0 && (
                    <ul className="reasons">{d.policy.reasons.map((r, i) => <li key={i}>{plainText(r)}</li>)}</ul>
                  )}
                  {d.policy.matched_line_ids.length > 0 && (
                    <ul className="lines">
                      {d.policy.matched_line_ids.map((lid) => {
                        const l = lines.find((x) => x.id === lid);
                        return (
                          <li key={lid} className="kv-inline">
                            <Tag>{lid}</Tag>
                            <span className="body-text">{l?.description && maskApps(l.description)}</span>
                          </li>
                        );
                      })}
                    </ul>
                  )}
                  <p className="sub">
                    executor: {d.policy.executor} · effective autonomy: {["suggest", "approve", "auto"][d.policy.effective_autonomy] ?? d.policy.effective_autonomy}
                    {d.approved_by && <> · by {d.approved_by}</>}
                  </p>
                </>
              )}

              <div className="eyebrow">Evidence · {detail.evidence.length + (shared.length > 0 ? 1 : 0)}</div>
              {detail.evidence.length === 0 && shared.length === 0 ? (
                <Empty>No evidence linked.</Empty>
              ) : (
                <ul className="evlist">
                  {shared.length > 0 && (
                    <li className="ev">
                      <div className="ev-top">
                        <Dot tone="memory" />
                        <span className="ev-title">Learned from another helper</span>
                        <span className="mono-sm dim">{fmtInr(shared.reduce((a, s) => a + Number(s.claim_inr), 0))}</span>
                      </div>
                      <div className="ev-src">
                        {[...new Set(shared.map((s) => nameOf(s.author_cell_id)))].join(", ")} · shared memory
                      </div>
                      <div className="ev-body">
                        <ul className="reasons">
                          {shared.map((s) => (
                            <li key={s.order_id}>
                              <span className="mono-sm">{s.order_id}</span> · {fmtInr(Number(s.claim_inr))} · {humanize(s.reason)} · from {nameOf(s.author_cell_id)}
                            </li>
                          ))}
                        </ul>
                      </div>
                    </li>
                  )}
                  {detail.evidence.map((m) => (
                    <Evidence key={m.id} m={m} asPartition={d.partition_id} />
                  ))}
                </ul>
              )}

              <p className="sub mono-sm">
                {d.id} · created {fmtTime(d.created_at)}
                {d.resolved_at && <> · resolved {fmtTime(d.resolved_at)}</>}
              </p>
            </div>

            <footer className="panel-f">
              <div className="panel-f-l">
                {d.approval_status === "pending" && (
                  <>
                    <button
                      type="button"
                      className="btn btn-primary"
                      disabled={busy}
                      onClick={() => onApprove(d.id)}
                    >
                      {busy ? "Working…" : "Approve and send"}
                    </button>
                    <button
                      type="button"
                      className="btn btn-ghost"
                      disabled={busy}
                      onClick={() => onReject(d.id)}
                    >
                      Reject
                    </button>
                  </>
                )}
              </div>
              <div className="panel-f-r">
                <a
                  className="btn btn-ghost"
                  href={scopedUrl(`api/decisions/${encodeURIComponent(d.id)}/why?download=1`)}
                  onClick={async (e) => {
                    // Download the export with delivery-app names hidden (display only).
                    e.preventDefault();
                    const res = await api.fetchScoped(`/api/decisions/${encodeURIComponent(d.id)}/why?download=1`);
                    const name = /filename="?([^";]+)/.exec(res.headers.get("content-disposition") ?? "")?.[1] ?? `${d.id}-why.md`;
                    const url = URL.createObjectURL(new Blob([maskApps(await res.text())], { type: "text/markdown" }));
                    const a = document.createElement("a"); a.href = url; a.download = name; a.click();
                    setTimeout(() => URL.revokeObjectURL(url), 1000);
                  }}
                  title="Download everything behind this decision as Markdown"
                >
                  Export why
                </a>
              </div>
            </footer>
          </>
        )}
      </aside>
    </>
  );
}
