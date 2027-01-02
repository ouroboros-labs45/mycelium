import { useEffect, useMemo, useState } from "react";
import { getSample } from "../../data/samples";
import type { CatchRow, ContractDecision } from "../../data/types";
import { count, KIND_LABEL } from "../../lib/format";
import { Link, useRoute } from "../../lib/router";
import { decisionKey, store, useStore } from "../../lib/store";
import { Badge, KeyHint, Money, NumButton, PageHeader, Status } from "../../ui/ui";
import { SourceRows } from "../../ui/SourceRows";
import { DecisionPanel } from "./DecisionPanel";
import "./today.css";

/**
 * Today: "What needs my yes, and is this draft right?"
 * Two columns on desktop (queue | open decision); evidence sits directly under the draft
 * until >= 1600px wide where evidence moves to a third column.
 */
export function Today({ openUid }: { openUid?: string }) {
  const { go } = useRoute();
  const sampleId = useStore((s) => s.sample);
  const splitActive = useStore((s) => s.splitActive[s.sample]);
  const overrides = useStore((s) => s.decisions);

  const [briefOpenIdx, setBriefOpenIdx] = useState<number | null>(null);
  const [liveMsg, setLiveMsg] = useState("");

  const idx = getSample(sampleId);
  const { bundle } = idx;
  const work = splitActive ? bundle.work_after_split : bundle.work_before_split;

  const items = useMemo(() => {
    return work.drafts.map((d) => {
      const ov = overrides[decisionKey(sampleId, d.uid)];
      return {
        decision: d,
        state: ov?.state ?? "waiting",
        draft: ov?.draft ?? d.text,
        edited: ov?.edited ?? false,
        reason: ov?.reason,
      };
    });
  }, [work.drafts, overrides, sampleId]);

  const waitingItems = items.filter((x) => x.state === "waiting");
  const doneCount = items.length - waitingItems.length;

  // On desktop (>=1024px) we always keep a decision open; on phone, openUid controls whether detail replaces list.
  const activeItem =
    (openUid ? items.find((x) => x.decision.uid === openUid) : undefined) ??
    waitingItems[0] ??
    items[0];

  const move = (delta: number) => {
    if (!items.length) return;
    const curIdx = activeItem ? items.findIndex((x) => x.decision.uid === activeItem.decision.uid) : 0;
    const nextIdx = Math.max(0, Math.min(items.length - 1, curIdx + delta));
    go(`/today/${items[nextIdx].decision.uid}`);
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement;
      if (t.closest("input, textarea, [contenteditable=true], select, dialog")) return;
      if (e.key === "j" || e.key === "J") { e.preventDefault(); move(1); }
      if (e.key === "k" || e.key === "K") { e.preventDefault(); move(-1); }
    };
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  });

  const advanceAfterVerdict = (currentUid: string, msg: string) => {
    setLiveMsg(msg);
    const nextWaiting = items.find((x) => x.decision.uid !== currentUid && x.state === "waiting");
    if (nextWaiting) {
      go(`/today/${nextWaiting.decision.uid}`, { replace: true });
    }
  };

  const handleApprove = (d: ContractDecision, draftText: string, edited: boolean) => {
    store.decide(sampleId, d.uid, "approved", { draft: draftText, edited });
    advanceAfterVerdict(
      d.uid,
      `${edited ? "Approved edited draft" : "Approved draft"} for ${d.job.who}.`,
    );
  };

  const handleReject = (d: ContractDecision, reason: string) => {
    store.decide(sampleId, d.uid, "rejected", { reason });
    advanceAfterVerdict(d.uid, `Rejected draft for ${d.job.who}.`);
  };

  const handleUndo = (d: ContractDecision) => {
    store.undoDecision(sampleId, d.uid);
    setLiveMsg(`Undid decision for ${d.job.who}. Back in waiting queue.`);
  };

  const briefRows = (sources: string[]): CatchRow[] =>
    sources.map((id) => idx.catchById.get(id)).filter((r): r is CatchRow => Boolean(r));

  return (
    <div className={`today ${openUid ? "mobile-detail" : ""}`}>
      <div className="sr-only" aria-live="polite">{liveMsg}</div>

      <section className="today-left" aria-labelledby="page-title">
        <PageHeader
          title="Today"
          badge="REAL"
          badgeTitle="Rule-based drafts generated from this business's CSV files and your corrections."
          sub={
            <>
              <span>{count(waitingItems.length)} waiting for your yes</span>
              {doneCount > 0 && <span> · {count(doneCount)} handled now</span>}
              <span> · {count(work.jobs_total)} total open items across {bundle.meta.name}</span>
              {work.judged > 0 && (
                <span className="sample-note"> · {count(work.judged)} already judged in a sample run on this made-up business</span>
              )}
            </>
          }
        />

        {/* 3-sentence Morning Brief above the queue (from real seeded simulation) */}
        <section className="brief" aria-labelledby="brief-h">
          <div className="brief-head">
            <h2 id="brief-h" className="brief-h">Morning brief</h2>
            <Badge kind="REAL" title={`${bundle.dream_meta.runs} seeded runs (seed ${bundle.dream_meta.seed}).`} />
          </div>
          <ol className="brief-list">
            {bundle.brief.slice(0, 3).map((b, i) => {
              const rows = briefRows(b.sources);
              const isOpen = briefOpenIdx === i;
              return (
                <li key={i} className="brief-item">
                  <p className="brief-text">
                    {b.text}{" "}
                    {rows.length > 0 && (
                      <NumButton
                        onClick={() => setBriefOpenIdx(isOpen ? null : i)}
                        className="brief-src-btn"
                        title="Tap to inspect the source rows cited by this brief line"
                      >
                        {isOpen ? "Hide rows" : `${count(rows.length)} source rows`}
                      </NumButton>
                    )}
                  </p>
                  {isOpen && (
                    <div className="brief-proof">
                      <SourceRows rows={rows} caption={`Rows cited by brief item ${i + 1}`} initialLimit={6} />
                    </div>
                  )}
                </li>
              );
            })}
          </ol>
        </section>

        {/* Queue */}
        <section className="queue" aria-labelledby="queue-h">
          <div className="queue-head">
            <h2 id="queue-h" className="queue-h">Queue ({count(items.length)})</h2>
            <KeyHint id="today-keys">
              <kbd>J</kbd>/<kbd>K</kbd> move · <kbd>A</kbd> approve · <kbd>E</kbd> edit · <kbd>R</kbd> reject
            </KeyHint>
          </div>

          {work.last_correction && (
            <p className="queue-learned">
              <strong>Learned:</strong> {work.last_correction.summary}
            </p>
          )}

          {waitingItems.length === 0 ? (
            <div className="queue-done">
              <p className="queue-done-h">Nothing waiting for your yes.</p>
              <p className="queue-done-sub">
                You handled {count(doneCount)} {doneCount === 1 ? "draft" : "drafts"} in this queue.
                Each correction updates future drafts and feeds your helpers’ scorecards in{" "}
                <Link to="/team" className="textlink">Team</Link>.
              </p>
            </div>
          ) : null}

          <ol className="queue-list">
            {items.map(({ decision: d, state, edited }) => {
              const isSelected = activeItem?.decision.uid === d.uid;
              return (
                <li key={d.uid} className={`q-item ${state !== "waiting" ? "is-handled" : ""}`}>
                  <Link
                    to={`/today/${d.uid}`}
                    className="q-row"
                    aria-current={isSelected ? "true" : undefined}
                  >
                    <span className="q-main">
                      <span className="q-who">{d.job.who}</span>
                      <span className="q-work">{d.job.work}</span>
                      <span className="q-meta">
                        {d.job.helper} · {count(d.job.count)} {d.job.count === 1 ? "row" : "rows"}
                        {d.changes.length > 0 && state === "waiting" ? " · updated by #6" : ""}
                      </span>
                    </span>
                    <span className="q-right">
                      <Money
                        minor={d.job.money}
                        currency={d.job.currency}
                        found={d.job.kind === "unpaid_in" || d.job.kind === "fee"}
                        alwaysDecimals
                        className="q-amt"
                      />
                      {state === "approved" && (
                        <Status kind="done">{edited ? "Approved (edited)" : "Approved"}</Status>
                      )}
                      {state === "rejected" && (
                        <Status kind="broken">Rejected</Status>
                      )}
                      {state === "waiting" && (
                        <span className="q-kind">{KIND_LABEL[d.job.kind]}</span>
                      )}
                    </span>
                  </Link>
                  {state !== "waiting" && (
                    <div className="q-undo">
                      <button type="button" className="textlink" onClick={() => handleUndo(d)}>
                        Undo
                      </button>
                    </div>
                  )}
                </li>
              );
            })}
          </ol>
        </section>
      </section>

      {activeItem && (
        <DecisionPanel
          key={`${sampleId}:${activeItem.decision.uid}`}
          decision={activeItem.decision}
          state={activeItem.state}
          draft={activeItem.draft}
          edited={activeItem.edited}
          reason={activeItem.reason}
          statusNote={bundle.status.model.note}
          onDraftChange={(next) =>
            store.saveDraft(sampleId, activeItem.decision.uid, next, next !== activeItem.decision.text)
          }
          onApprove={() => handleApprove(activeItem.decision, activeItem.draft, activeItem.edited)}
          onReject={(r) => handleReject(activeItem.decision, r)}
          onUndo={() => handleUndo(activeItem.decision)}
          onBack={() => go("/today")}
        />
      )}
    </div>
  );
}
