import { useEffect, useMemo, useRef, useState } from "react";
import { getSample, rowsForHelper } from "../../data/samples";
import type { ContractHelper, ContractProposal } from "../../data/types";
import { count, KIND_LABEL, pct, TRUST_LABELS } from "../../lib/format";
import { Link, useRoute } from "../../lib/router";
import { useStore } from "../../lib/store";
import { Badge, Button, Money, NumButton, Status } from "../../ui/ui";
import { SourceRows } from "../../ui/SourceRows";

/**
 * Helper detail panel: "Has it earned more trust?"
 * Holds split evidence (or open split proposal), 4-step trust ladder, scorecard, payslip,
 * limits, and the exact CSV rows summed into this helper's total.
 */
export function HelperPanel({
  helper,
  proposal,
  splitActive,
  splitRefused,
  focusRowsTick,
  onAcceptSplit,
  onUndoSplit,
  onRefuseSplit,
  onBack,
}: {
  helper: ContractHelper;
  proposal?: ContractProposal;
  splitActive: boolean;
  splitRefused: boolean;
  focusRowsTick: number;
  onAcceptSplit: () => void;
  onUndoSplit: () => void;
  onRefuseSplit: () => void;
  onBack: () => void;
}) {
  const { go } = useRoute();
  const sampleId = useStore((s) => s.sample);
  const idx = getSample(sampleId);
  const { bundle } = idx;

  const work = splitActive ? bundle.work_after_split : bundle.work_before_split;
  const grow = splitActive ? bundle.grow_after_split : bundle.grow_before_split;

  const rowsRef = useRef<HTMLElement>(null);
  const [rowsFilter, setRowsFilter] = useState<"all" | "judged">("all");
  const [rowsFlash, setRowsFlash] = useState(false);

  const allRows = useMemo(() => rowsForHelper(helper, idx, splitActive), [helper, idx, splitActive]);

  // Exact rows behind the drafts judged for this helper in this session
  const judgedRows = useMemo(() => {
    const kindSet = new Set(helper.kinds);
    const baseName = helper.parent || helper.name;
    const judgedJobIds = new Set(
      bundle.session_corrections
        .filter((c) => {
          const f = idx.findingByJobId.get(c.job_id);
          if (!f || f.helper !== baseName) return false;
          return !splitActive || kindSet.has(f.kind);
        })
        .map((c) => c.job_id),
    );
    const uids = new Set<string>();
    for (const jid of judgedJobIds) {
      const f = idx.findingByJobId.get(jid);
      if (f) f.row_uids.forEach((u) => uids.add(u));
    }
    return allRows.filter((r) => uids.has(r.uid));
  }, [allRows, bundle.session_corrections, helper, idx, splitActive]);

  const jumpToRows = (mode: "all" | "judged") => {
    setRowsFilter(mode);
    requestAnimationFrame(() => {
      rowsRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
      setRowsFlash(true);
      setTimeout(() => setRowsFlash(false), 900);
    });
  };

  useEffect(() => {
    if (focusRowsTick > 0) jumpToRows("all");
  }, [focusRowsTick]);

  const parentHelper = helper.parent ? grow.helpers.find((x) => x.name === helper.parent) : undefined;
  const firstDraft = work.drafts.find((d) => d.helper_uid === helper.uid || d.job.helper === helper.name);

  const isSplitChild = Boolean(helper.parent && splitActive && proposal);
  const isSplitParentWithProposal = !splitActive && !splitRefused && proposal?.parent === helper.name;
  const isSplitParentActive = splitActive && proposal?.parent === helper.name;

  const activeLane = helper.trust[0];
  const currentStep = activeLane?.level ?? 1; // default step 1 ("Draft")
  const scoreRow = grow.scores.find((s) => s.helper === helper.name);
  const judgedMoney = scoreRow?.money ?? helper.payslip.money_in_its_drafts;

  const shownRows = rowsFilter === "judged" ? judgedRows : allRows;

  return (
    <aside className="panel helper-panel" aria-labelledby="helper-h">
      <div className="panel-top">
        <button type="button" className="panel-back helper-back textlink" onClick={onBack}>
          ← Team
        </button>
        <div className="panel-top-right">
          <Badge kind="REAL" title="Derived strictly from this session's corrections and uploaded CSVs." />
          <Status kind={helper.asleep ? "asleep" : "working"}>
            {helper.asleep ? "Asleep" : "Working"}
          </Status>
        </div>
      </div>


      <h2 id="helper-h" className="panel-h" tabIndex={-1}>{helper.name}</h2>

      <p className="panel-sub">
        {parentHelper ? (
          <>
            Split off from <Link to={`/team/${parentHelper.uid}`} className="textlink">{parentHelper.name}</Link>
          </>
        ) : (
          "Helper"
        )}
        <span> handles {helper.kinds.map((k) => KIND_LABEL[k].toLowerCase()).join(", ")}</span>
      </p>

      <div className="helper-hero-nums">
        <NumButton
          onClick={() => jumpToRows("all")}
          className="helper-hero-amt"
          title="Jump to the CSV rows summed into this helper's total"
        >
          <Money map={helper.money} alwaysDecimals />
        </NumButton>
        <NumButton
          onClick={() => jumpToRows("all")}
          className="helper-hero-sub"
          title="Jump to the source rows below"
        >
          across {count(helper.rows)} rows ({count(helper.jobs)} {helper.jobs === 1 ? "job" : "jobs"}, {count(helper.open_jobs)} still open)
        </NumButton>
      </div>

      {/* Split story OR open Split Proposal */}
      {(isSplitChild || isSplitParentActive) && proposal && (
        <section className="split-box" aria-labelledby="split-h">
          <div className="split-box-head">
            <h3 id="split-h" className="split-box-h">
              {isSplitChild ? `Why ${helper.name} split off from ${proposal.parent}` : `Split active: ${proposal.name}`}
            </h3>
            <button type="button" className="textlink split-undo" onClick={onUndoSplit}>
              Undo split
            </button>
          </div>
          <p className="split-box-why">{proposal.why}</p>
          <ul className="split-evidence">
            {proposal.evidence.map((ev) => {
              const corr = bundle.session_corrections[ev.correction - 1];
              const f = corr ? idx.findingByJobId.get(corr.job_id) : undefined;
              return (
                <li key={ev.correction}>
                  <span className="ev-num">#{ev.correction}</span>
                  <span className="ev-body">
                    <strong>{ev.who}</strong> ({ev.verdict}): {ev.note}
                  </span>
                  {f && (
                    <Link to={`/past/${f.uid}`} className="textlink ev-link">
                      {count(f.count)} {f.count === 1 ? "row" : "rows"}
                    </Link>
                  )}
                </li>
              );
            })}
          </ul>
          <p className="split-box-note">
            Undoing removes the split and merges the scorecards back at once. Everything is worked out again from the same corrections.
          </p>
        </section>
      )}

      {isSplitParentWithProposal && proposal && (
        <section className="split-box is-proposal" aria-labelledby="prop-h">
          <div className="split-box-head">
            <h3 id="prop-h" className="split-box-h">Proposed split: {proposal.name}</h3>
            <Status kind="proposed">Needs your yes</Status>
          </div>
          <p className="split-box-why">{proposal.why}</p>
          <ul className="split-evidence">
            {proposal.evidence.map((ev) => {
              const corr = bundle.session_corrections[ev.correction - 1];
              const f = corr ? idx.findingByJobId.get(corr.job_id) : undefined;
              return (
                <li key={ev.correction}>
                  <span className="ev-num">#{ev.correction}</span>
                  <span className="ev-body">
                    <strong>{ev.who}</strong> ({ev.verdict}): {ev.note}
                  </span>
                  {f && (
                    <Link to={`/past/${f.uid}`} className="textlink ev-link">
                      {count(f.count)} {f.count === 1 ? "row" : "rows"}
                    </Link>
                  )}
                </li>
              );
            })}
          </ul>
          <div className="split-actions">
            <Button variant="primary" size="lg" onClick={onAcceptSplit}>Accept split</Button>
            <Button variant="secondary" size="md" onClick={onRefuseSplit}>Refuse</Button>
          </div>
        </section>
      )}

      {/* 4-step Trust ladder */}
      <section className="helper-sec" aria-labelledby="trust-h">
        <h3 id="trust-h" className="panel-h3">
          <span>Trust ladder</span>
          <span className="panel-h3-meta">
            {activeLane ? `Streak: ${activeLane.streak} of 5 approvals to move up` : "Starts at Draft"}
          </span>
        </h3>
        <ol className="ladder">
          {TRUST_LABELS.map((label, idxStep) => {
            const isCurrent = idxStep === currentStep;
            const isDone = idxStep < currentStep;
            return (
              <li key={label} className={`ladder-step ${isCurrent ? "is-current" : ""} ${isDone ? "is-done" : ""}`}>
                <span className="ladder-n">{idxStep + 1}</span>
                <span className="ladder-label">{label}</span>
              </li>
            );
          })}
        </ol>
      </section>

      {/* Scorecard & Payslip (from this session only) */}
      <section className="helper-sec" aria-labelledby="pay-h">
        <h3 id="pay-h" className="panel-h3">
          <span>Scorecard &amp; payslip</span>
          <span className="panel-h3-meta">{helper.payslip.note}</span>
        </h3>
        <dl className="panel-facts">
          <div>
            <dt>Drafts judged</dt>
            <dd className="num">
              {helper.scorecard.judged > 0 ? (
                <NumButton
                  onClick={() => jumpToRows("judged")}
                  title="Show the CSV rows behind the drafts judged in this session"
                >
                  {count(helper.scorecard.judged)} judged
                </NumButton>
              ) : (
                "0 judged"
              )}
              {", "}
              {count(helper.scorecard.approved)} approved as written, {count(helper.scorecard.edited)} edited,{" "}
              {count(helper.scorecard.rejected)} rejected
              {helper.scorecard.rate_ok != null ? ` (${pct(helper.scorecard.rate_ok)} ok)` : ""}
            </dd>
          </div>
          <div>
            <dt>In its drafts</dt>
            <dd className="num">
              {Object.keys(judgedMoney).length > 0 ? (
                <NumButton
                  onClick={() => jumpToRows("judged")}
                  title="Show the exact CSV rows summed into this helper's judged drafts"
                >
                  <Money map={judgedMoney} alwaysDecimals />
                </NumButton>
              ) : (
                "No judged drafts yet"
              )}
            </dd>
          </div>
          <div>
            <dt>May do</dt>
            <dd>{helper.limits.may.join("; ")}.</dd>
          </div>
          <div>
            <dt>Never does</dt>
            <dd>{helper.limits.never.join("; ")}.</dd>
          </div>
          <div>
            <dt>Act alone</dt>
            <dd>{helper.limits.act_alone}.</dd>
          </div>
        </dl>
      </section>

      {/* Source rows behind this helper */}
      <section
        ref={rowsRef}
        className={`helper-sec helper-rows ${rowsFlash ? "is-flash" : ""}`}
        aria-labelledby="hrows-h"
      >
        <div className="hrows-head">
          <h3 id="hrows-h" className="panel-h3" style={{ margin: 0 }}>
            <span>
              {rowsFilter === "judged"
                ? `Rows in judged drafts (${count(judgedRows.length)})`
                : `Rows behind ${helper.name} (${count(allRows.length)})`}
            </span>
          </h3>
          {judgedRows.length > 0 && (
            <div className="hrows-toggle">
              <button
                type="button"
                className="textlink"
                aria-pressed={rowsFilter === "all"}
                onClick={() => setRowsFilter("all")}
              >
                All ({count(allRows.length)})
              </button>
              <span aria-hidden="true"> · </span>
              <button
                type="button"
                className="textlink"
                aria-pressed={rowsFilter === "judged"}
                onClick={() => setRowsFilter("judged")}
              >
                Judged ({count(judgedRows.length)})
              </button>
            </div>
          )}
        </div>
        <SourceRows
          rows={shownRows}
          caption={`Source rows assigned to ${helper.name}`}
          initialLimit={6}
        />
      </section>

      {/* ONE primary action per screen: omitted here if Accept split is already the primary action above */}
      {!isSplitParentWithProposal && firstDraft && (
        <div className="panel-action">
          <Button variant="primary" size="lg" onClick={() => go(`/today/${firstDraft.uid}`)}>
            Open {helper.name} drafts in Today
          </Button>
          <p className="panel-note">
            Next draft for {firstDraft.job.who}: {firstDraft.job.work}. Nothing sends without your yes.
          </p>
        </div>
      )}
    </aside>
  );
}
