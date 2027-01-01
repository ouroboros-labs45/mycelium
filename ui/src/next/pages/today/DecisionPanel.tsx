import { useEffect, useRef, useState } from "react";
import { getSample } from "../../data/samples";
import type { CatchRow, ContractDecision, DecisionState } from "../../data/types";
import { count, KIND_LABEL, TRUST_LABELS } from "../../lib/format";
import { Link } from "../../lib/router";
import { useStore } from "../../lib/store";
import { Badge, Button, Money, NumButton, Status } from "../../ui/ui";
import { SourceRows } from "../../ui/SourceRows";

/**
 * Open Decision panel.
 * Draft sits on top (editable in place); Evidence (sum + source rows) sits directly under it
 * until >= 1600px wide, when Evidence shifts into a third column.
 * One main action (Approve) stays pinned at the bottom.
 */
export function DecisionPanel({
  decision,
  state,
  draft,
  edited,
  reason,
  statusNote,
  onDraftChange,
  onApprove,
  onReject,
  onUndo,
  onBack,
}: {
  decision: ContractDecision;
  state: DecisionState;
  draft: string;
  edited: boolean;
  reason?: string;
  statusNote: string;
  onDraftChange: (text: string) => void;
  onApprove: () => void;
  onReject: (reason: string) => void;
  onUndo: () => void;
  onBack: () => void;
}) {
  const sampleId = useStore((s) => s.sample);
  const idx = getSample(sampleId);

  const [rejecting, setRejecting] = useState(false);
  const [rejectReason, setRejectReason] = useState(reason ?? "");
  const [evidenceFlash, setEvidenceFlash] = useState(false);

  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const rejectInputRef = useRef<HTMLInputElement>(null);
  const evidenceRef = useRef<HTMLElement>(null);

  const rows: CatchRow[] = decision.source_uids
    .map((uid) => idx.catchByUid.get(uid))
    .filter((r): r is CatchRow => Boolean(r));

  const jumpToEvidence = () => {
    evidenceRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    setEvidenceFlash(true);
    setTimeout(() => setEvidenceFlash(false), 900);
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement;
      if (t.closest("input, textarea, [contenteditable=true], select, dialog")) {
        if (e.key === "Escape") {
          (t as HTMLElement).blur();
          setRejecting(false);
        }
        return;
      }
      if (state !== "waiting") return;
      if (e.key === "a" || e.key === "A") { e.preventDefault(); onApprove(); }
      if (e.key === "e" || e.key === "E") { e.preventDefault(); textareaRef.current?.focus(); }
      if (e.key === "r" || e.key === "R") {
        e.preventDefault();
        setRejecting(true);
        requestAnimationFrame(() => rejectInputRef.current?.focus());
      }
    };
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  }, [state, onApprove]);

  const isRecoverable = decision.job.kind === "unpaid_in" || decision.job.kind === "fee";
  const trustLabel = TRUST_LABELS[decision.level] ?? decision.level_name;

  return (
    <article className="decision" aria-labelledby="decision-h">
      <div className="decision-scroll">
        <div className="decision-top">
          <button type="button" className="decision-back textlink" onClick={onBack}>
            ← Today queue
          </button>
          <div className="decision-top-badges">
            <Badge kind="TEST MODE" title="No message or payment leaves this browser in test mode." />
            <span className="decision-step">Step {decision.level + 1} of 4 · {trustLabel}</span>
          </div>
        </div>

        <header className="decision-head">
          <p className="panel-kicker">
            <Link to={`/team/${decision.helper_uid}`} className="textlink">{decision.job.helper}</Link>
            <span> · {KIND_LABEL[decision.job.kind]}</span>
            {decision.job.branch ? <span> · {decision.job.branch}</span> : null}
          </p>
          <h2 id="decision-h" className="decision-h" tabIndex={-1}>
            {decision.job.who} — {decision.job.work}
          </h2>
          <div className="decision-worth-row">
            <NumButton
              onClick={jumpToEvidence}
              className="decision-worth-btn"
              title="Jump to the exact CSV rows summed into this amount"
            >
              <Money minor={decision.job.money} currency={decision.job.currency} found={isRecoverable} alwaysDecimals />
              <span className="decision-worth-rows">
                from {count(decision.job.count)} {decision.job.count === 1 ? "row" : "rows"}
              </span>
            </NumButton>
            <span className="decision-channel">
              Via {decision.channel} to {decision.to}
            </span>
          </div>
        </header>

        <div className="decision-grid">
          {/* Column A: Draft (editable in place) */}
          <div className="decision-draft-col">
            {decision.changes.length > 0 && (
              <section className="diff-box" aria-label="What your earlier corrections changed">
                <p className="diff-h">
                  Shaped by your earlier corrections
                  {decision.changed_by.length > 0
                    ? `: ${decision.changed_by.map((l) => l.because).slice(0, 2).join("; ")}`
                    : ""}
                </p>
                <div className="diff-lines">
                  {decision.changes.map((ch, i) => (
                    <div key={i} className="diff-chunk">
                      {ch.before.map((line, j) => (
                        <p key={`b-${j}`} className="diff-del"><span aria-hidden="true">− </span>{line}</p>
                      ))}
                      {ch.after.map((line, j) => (
                        <p key={`a-${j}`} className="diff-add"><span aria-hidden="true">+ </span>{line}</p>
                      ))}
                    </div>
                  ))}
                </div>
              </section>
            )}

            <div className="draft-field">
              <div className="draft-label-row">
                <label htmlFor="draft-editor" className="draft-label">Draft message (edit in place)</label>
                {edited && (
                  <button
                    type="button"
                    className="textlink draft-reset"
                    onClick={() => onDraftChange(decision.text)}
                  >
                    Reset to helper draft
                  </button>
                )}
              </div>
              <textarea
                id="draft-editor"
                ref={textareaRef}
                className="draft-textarea"
                rows={4}
                value={draft}
                disabled={state !== "waiting"}
                onChange={(e) => onDraftChange(e.target.value)}
              />
              <div className="draft-provenance">
                <Badge kind="REAL" title="Written by the deterministic rule-based template from your files and corrections." />
                <span className="draft-prov-sep" aria-hidden="true">·</span>
                <Badge kind="PREPARED EARLIER BY AI" title="Prepared AI wording is never presented as live; none generated for this sample yet." />
                <span className="draft-prov-note">{statusNote}</span>
              </div>
            </div>

            {state !== "waiting" && (
              <div className="decision-verdict">
                {state === "approved" ? (
                  <Status kind="done">
                    {edited ? "Approved with your edits" : "Approved as written"} · recorded in test mode (not sent externally)
                  </Status>
                ) : (
                  <Status kind="broken">
                    Rejected{reason ? `: “${reason}”` : ""} · helper will learn from this
                  </Status>
                )}
                <button type="button" className="textlink" onClick={onUndo}>Undo</button>
              </div>
            )}
          </div>

          {/* Column B (directly UNDER the draft until >=1600px wide): Evidence & source rows */}
          <section
            ref={evidenceRef}
            className={`decision-evidence ${evidenceFlash ? "is-flash" : ""}`}
            aria-labelledby="evidence-h"
          >
            <div className="evidence-head">
              <h3 id="evidence-h" className="evidence-h">
                How it knows ({count(rows.length)} source {rows.length === 1 ? "row" : "rows"})
              </h3>
              <Link to={`/past/${decision.finding_uid}`} className="textlink evidence-finding">
                Open finding in Past
              </Link>
            </div>

            <p className="evidence-sum num">{decision.sum_text}</p>

            <SourceRows
              rows={rows}
              caption={`Source rows supporting draft to ${decision.job.who}`}
              initialLimit={6}
            />
          </section>
        </div>
      </div>

      {/* Pinned action bar: ONE primary action per screen */}
      <footer className="decision-bar">
        {state === "waiting" ? (
          <>
            {rejecting ? (
              <form
                className="reject-form"
                onSubmit={(e) => {
                  e.preventDefault();
                  onReject(rejectReason.trim());
                  setRejecting(false);
                }}
              >
                <label htmlFor="reject-reason" className="sr-only">Why reject this draft?</label>
                <input
                  id="reject-reason"
                  ref={rejectInputRef}
                  className="reject-input"
                  value={rejectReason}
                  onChange={(e) => setRejectReason(e.target.value)}
                  placeholder="Why reject? (e.g. I handle this customer myself)"
                />
                <Button type="submit" variant="secondary" size="md">Confirm reject</Button>
                <Button variant="quiet" size="md" onClick={() => setRejecting(false)}>Cancel</Button>
              </form>
            ) : (
              <div className="decision-bar-row">
                <Button variant="primary" size="lg" kbd="A" onClick={onApprove}>
                  {edited ? "Approve edited draft" : "Approve draft"}
                </Button>
                <Button
                  variant="secondary"
                  size="md"
                  kbd="R"
                  onClick={() => {
                    setRejecting(true);
                    requestAnimationFrame(() => rejectInputRef.current?.focus());
                  }}
                >
                  Reject
                </Button>
                <span className="decision-bar-note">
                  {decision.would} Nothing leaves this browser in TEST MODE.
                </span>
              </div>
            )}
          </>
        ) : (
          <div className="decision-bar-row">
            <Status kind={state === "approved" ? "done" : "broken"}>
              {state === "approved" ? "Approved in this session" : "Rejected in this session"}
            </Status>
            <Button variant="secondary" size="md" onClick={onUndo}>Undo decision</Button>
          </div>
        )}
      </footer>
    </article>
  );
}
