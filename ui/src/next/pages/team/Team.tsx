import { useMemo, useState } from "react";
import { getSample } from "../../data/samples";
import type { ContractHelper, ContractProposal } from "../../data/types";
import { count, formatMoneyMap, KIND_LABEL, pct } from "../../lib/format";
import { Link, useRoute } from "../../lib/router";
import { store, useStore } from "../../lib/store";
import { Button, Money, NumButton, PageHeader, Status } from "../../ui/ui";
import { HelperPanel } from "./HelperPanel";
import "./team.css";

/**
 * Team: "Who is doing what, why did a helper split, and has it earned more trust?"
 * Nested list with the 2px amber thread running down its left edge — never a node map.
 * Line weight reflects real workload; a split visibly forks the thread into child rows.
 */
export function Team({ openUid }: { openUid?: string }) {
  const { go } = useRoute();
  const sampleId = useStore((s) => s.sample);
  const splitActive = useStore((s) => s.splitActive[s.sample]);
  const splitRefused = useStore((s) => s.splitRefused[s.sample]);
  const [focusRowsTick, setFocusRowsTick] = useState(0);

  const idx = getSample(sampleId);
  const { bundle } = idx;
  const grow = splitActive ? bundle.grow_after_split : bundle.grow_before_split;
  const proposal: ContractProposal | undefined = bundle.grow_before_split.proposals[0];

  // Build parent -> children tree while preserving deterministic workload order
  const { roots, childrenByParent, maxWorkload } = useMemo(() => {
    const children = new Map<string, ContractHelper[]>();
    const rootList: ContractHelper[] = [];
    let maxW = 1;
    for (const h of grow.helpers) {
      if (h.workload > maxW) maxW = h.workload;
      if (h.parent) {
        children.set(h.parent, [...(children.get(h.parent) ?? []), h]);
      } else {
        rootList.push(h);
      }
    }
    // Keep any parent that has a split child prominent at the top so the split is immediately scannable
    rootList.sort((a, b) => {
      const aHasChild = children.has(a.name) ? 1 : 0;
      const bHasChild = children.has(b.name) ? 1 : 0;
      if (aHasChild !== bHasChild) return bHasChild - aHasChild;
      return b.workload - a.workload;
    });
    return { roots: rootList, childrenByParent: children, maxWorkload: maxW };
  }, [grow.helpers]);

  // Default to the split child (or parent with proposal) on desktop so the split detail is immediately open
  const defaultHelper =
    grow.helpers.find((h) => Boolean(h.parent)) ??
    (proposal ? grow.helpers.find((h) => h.name === proposal.parent) : undefined) ??
    grow.helpers[0];

  const activeHelper =
    (openUid ? grow.helpers.find((h) => h.uid === openUid) : undefined) ?? defaultHelper;

  const openAndFocusRows = (uid: string) => {
    go(`/team/${uid}`);
    setFocusRowsTick((n) => n + 1);
  };

  const strokeWidthFor = (w: number) => {
    const ratio = Math.max(0, Math.min(1, w / maxWorkload));
    return Number((2 + ratio * 2.5).toFixed(1));
  };

  const activeSplit = grow.splits[0];

  return (
    <div className={`team ${openUid ? "mobile-detail" : ""}`}>
      <section className="team-left" aria-labelledby="page-title">
        <PageHeader
          title="Team"
          badge="REAL"
          badgeTitle="Helpers, scorecards, and splits from this business's files and the engine's scorecard. The corrections on samples are a labelled sample run."
          sub={
            <>
              <span>
                {count(grow.helpers.length)} helpers on {bundle.meta.name}
                {activeSplit ? ` · 1 split active (${activeSplit.parent} → ${activeSplit.name})` : ""}
                {!activeSplit && proposal && !splitRefused ? ` · 1 split proposed (${proposal.name})` : ""}
              </span>
              {bundle.session_corrections.length > 0 && (
                <span className="sample-note sample-note-block">
                  Sample run: {count(bundle.session_corrections.length)} corrections were played in on this made-up business
                  ({count(bundle.session_corrections.filter((c) => c.verdict === "approve").length)} approved,{" "}
                  {count(bundle.session_corrections.filter((c) => c.verdict === "edit").length)} edited) so you can see a split happen. With your own files it starts from zero.
                </span>
              )}
            </>
          }
        />

        <div className="team-tree-wrap">
          {/* Business owner root at the top of the thread */}
          <div className="tree-root">
            <span className="tree-root-node" aria-hidden="true" />
            <div className="tree-root-body">
              <span className="tree-root-name">{bundle.meta.name}</span>
              <span className="tree-root-meta">You (owner) · everything needs your yes until a helper earns trust</span>
            </div>
          </div>

          <ol className="tree-list" aria-label="Helpers organised along the thread">
            {roots.map((h) => {
              const kids = childrenByParent.get(h.name) ?? [];
              const hasProposalHere = !splitActive && !splitRefused && proposal?.parent === h.name;
              const isSelected = activeHelper?.uid === h.uid;
              const sw = strokeWidthFor(h.workload);

              return (
                <li key={h.uid} className="tree-node">
                  {/* Vertical amber thread segment scaled by real workload */}
                  <svg className="tree-rail" width="24" height="100%" aria-hidden="true" preserveAspectRatio="none">
                    <line x1="12" y1="0" x2="12" y2="100%" stroke="var(--thread)" strokeWidth={sw} />
                  </svg>

                  <div className="tree-entry">
                    <div className={`helper-row ${isSelected ? "is-selected" : ""} ${h.asleep ? "is-asleep" : ""}`}>
                      <Link
                        to={`/team/${h.uid}`}
                        className="helper-row-main"
                        aria-current={isSelected ? "true" : undefined}
                      >
                        <span className="helper-top">
                          <span className="helper-name">{h.name}</span>
                          <Status kind={h.asleep ? "asleep" : "working"}>
                            {h.asleep ? "Asleep" : "Working"}
                          </Status>
                        </span>
                        <span className="helper-kinds">
                          {h.kinds.map((k) => KIND_LABEL[k]).join(" · ")}
                        </span>
                        <span className="helper-score">
                          {h.scorecard.judged > 0
                            ? `${count(h.scorecard.judged)} judged · ${pct(h.scorecard.rate_ok)} approved as written`
                            : "No drafts judged yet in this session"}
                        </span>
                      </Link>
                      <div className="helper-nums">
                        <NumButton
                          onClick={() => openAndFocusRows(h.uid)}
                          className="helper-money"
                          title={`Open all ${h.rows} CSV rows summed into ${h.name}`}
                        >
                          <Money map={h.money} alwaysDecimals />
                        </NumButton>
                        <NumButton
                          onClick={() => openAndFocusRows(h.uid)}
                          className="helper-counts"
                          title={`Inspect the ${h.rows} rows across ${h.jobs} jobs`}
                        >
                          {count(h.jobs)} {h.jobs === 1 ? "job" : "jobs"} · {count(h.rows)} rows
                        </NumButton>
                      </div>
                    </div>

                    {/* Active split: visible amber SVG fork into nested child list */}
                    {kids.length > 0 && (
                      <ol className="tree-children" aria-label={`Helpers split from ${h.name}`}>
                        {kids.map((child) => {
                          const childSelected = activeHelper?.uid === child.uid;
                          const childSw = strokeWidthFor(child.workload);
                          return (
                            <li key={child.uid} className="tree-child-node">
                              <svg className="tree-fork" viewBox="0 0 36 80" width="36" height="100%" aria-hidden="true" preserveAspectRatio="none">
                                <path
                                  className="tree-fork-path"
                                  d="M 12 0 C 12 22, 28 18, 28 42 L 28 80"
                                  fill="none"
                                  stroke="var(--thread)"
                                  strokeWidth={childSw}
                                  vectorEffect="non-scaling-stroke"
                                />
                              </svg>

                              <div className="tree-child-entry">
                                {proposal && (
                                  <div className="split-note">
                                    <span className="split-note-text">
                                      Split off from {h.name}:{" "}
                                      <NumButton
                                        onClick={() => go(`/team/${child.uid}`)}
                                        title="Inspect the corrections that triggered this split"
                                      >
                                        {proposal.group_bad} of {proposal.group_judged} {proposal.value}
                                      </NumButton>{" "}
                                      needed edits vs {proposal.rest_bad} of {proposal.rest_judged} for the rest.
                                    </span>
                                    <button
                                      type="button"
                                      className="textlink split-undo split-undo-mobile"
                                      onClick={() => {
                                        store.undoSplit(sampleId);
                                        go(`/team/${h.uid}`, { replace: true });
                                      }}
                                    >
                                      Undo split
                                    </button>
                                  </div>
                                )}

                                <div className={`helper-row is-child ${childSelected ? "is-selected" : ""}`}>
                                  <Link
                                    to={`/team/${child.uid}`}
                                    className="helper-row-main"
                                    aria-current={childSelected ? "true" : undefined}
                                  >
                                    <span className="helper-top">
                                      <span className="helper-name">{child.name}</span>
                                      <Status kind={child.asleep ? "asleep" : "working"}>
                                        {child.asleep ? "Asleep" : "Working"}
                                      </Status>
                                    </span>
                                    <span className="helper-kinds">
                                      {child.kinds.map((k) => KIND_LABEL[k]).join(" · ")}
                                    </span>
                                    <span className="helper-score">
                                      {count(child.scorecard.judged)} judged · {pct(child.scorecard.rate_ok)} approved ·{" "}
                                      {count(child.scorecard.edited)} edited
                                    </span>
                                  </Link>
                                  <div className="helper-nums">
                                    <NumButton
                                      onClick={() => openAndFocusRows(child.uid)}
                                      className="helper-money"
                                      title={`Open all ${child.rows} CSV rows summed into ${child.name}`}
                                    >
                                      <Money map={child.money} alwaysDecimals />
                                    </NumButton>
                                    <NumButton
                                      onClick={() => openAndFocusRows(child.uid)}
                                      className="helper-counts"
                                      title={`Inspect the ${child.rows} rows across ${child.jobs} jobs`}
                                    >
                                      {count(child.jobs)} {child.jobs === 1 ? "job" : "jobs"} · {count(child.rows)} rows
                                    </NumButton>
                                  </div>
                                </div>
                              </div>
                            </li>
                          );
                        })}
                      </ol>
                    )}

                    {/* Proposed split (when split was undone): dashed branch + inline proposal notice */}
                    {hasProposalHere && proposal && (
                      <ol className="tree-children" aria-label={`Proposed split for ${h.name}`}>
                        <li className="tree-child-node">
                          <svg className="tree-fork" viewBox="0 0 36 44" width="36" height="44" aria-hidden="true">
                            <path
                              d="M 12 0 C 12 18, 28 16, 28 34 L 28 44"
                              fill="none"
                              stroke="var(--thread)"
                              strokeWidth="2"
                              strokeDasharray="4 3"
                            />
                          </svg>
                          <div className="tree-child-entry">
                            <div className="proposal-inline">
                              <div className="proposal-inline-top">
                                <span className="helper-name">{proposal.name}</span>
                                <Status kind="proposed">Proposed split</Status>
                              </div>
                              <p className="proposal-inline-why">{proposal.why}</p>
                              {!activeHelper && (
                                <div className="proposal-inline-actions">
                                  <Button variant="primary" size="sm" onClick={() => store.acceptSplit(sampleId)}>
                                    Accept split
                                  </Button>
                                  <Button variant="secondary" size="sm" onClick={() => store.refuseSplit(sampleId)}>
                                    Refuse
                                  </Button>
                                </div>
                              )}
                            </div>
                          </div>
                        </li>
                      </ol>
                    )}
                  </div>
                </li>
              );
            })}
          </ol>

          <p className="team-legend">
            Line weight along the amber thread shows real workload ({formatMoneyMap(grow.helpers[0]?.money ?? {})} on{" "}
            {grow.helpers[0]?.name}). Tap any amount or row count to inspect the CSV rows behind it.
          </p>
        </div>
      </section>

      {activeHelper && (
        <HelperPanel
          key={`${sampleId}:${activeHelper.uid}:${splitActive ? "split" : "merged"}`}
          helper={activeHelper}
          proposal={proposal}
          splitActive={splitActive}
          splitRefused={splitRefused}
          focusRowsTick={focusRowsTick}
          onAcceptSplit={() => {
            store.acceptSplit(sampleId);
            const childUid = bundle.grow_after_split.helpers.find((x) => Boolean(x.parent))?.uid;
            if (childUid) go(`/team/${childUid}`, { replace: true });
          }}
          onUndoSplit={() => {
            store.undoSplit(sampleId);
            if (proposal) {
              const parentUid = bundle.grow_before_split.helpers.find((x) => x.name === proposal.parent)?.uid;
              if (parentUid) go(`/team/${parentUid}`, { replace: true });
            }
          }}
          onRefuseSplit={() => store.refuseSplit(sampleId)}
          onBack={() => go("/team")}
        />
      )}
    </div>
  );
}
