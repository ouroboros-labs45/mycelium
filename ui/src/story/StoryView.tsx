import { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import { fmtInr } from "../format";
import { Mark } from "../Mark";
import type {
  DecisionRecord,
  EvolutionRecord,
  MemoryReads,
  OrgData,
  RouterSideBySide,
  Scoreboard,
} from "../types";
import { Dot } from "../ui";
import {
  BossStampIllustration,
  LockIllustration,
  NotePassIllustration,
  ReceiptGapIllustration,
  ShopIllustration,
  TeamSplitIllustration,
  WorkerAvatar,
} from "./StoryArt";
import {
  extractBossQueue,
  extractBoundaries,
  extractSharedNote,
  extractShop,
  extractTeamGrowth,
  extractTeamRoster,
  loadOrderMismatch,
  pickFeaturedDispute,
  type OrderMismatch,
} from "./storyData";

const HONESTY_COPY = "Example shop with made-up orders. The software is real and running live.";

export interface StoryViewProps {
  org?: OrgData;
  orgError: string | null;
  decisions?: DecisionRecord[];
  evolution?: EvolutionRecord[];
  memoryReads?: MemoryReads;
  scoreboard?: Scoreboard;
  busyId: string | null;
  onApprove: (id: string) => Promise<void>;
  onReject: (id: string, reason: string) => Promise<void>;
  onOpenHood: () => void;
  onRetry: () => void;
}

export function StoryView({
  org,
  orgError,
  decisions,
  evolution,
  memoryReads,
  scoreboard,
  busyId,
  onApprove,
  onReject,
  onOpenHood,
  onRetry,
}: StoryViewProps) {
  const shop = useMemo(() => extractShop(org), [org]);
  const roster = useMemo(() => extractTeamRoster(org, evolution), [org, evolution]);
  const featuredDispute = useMemo(() => pickFeaturedDispute(decisions), [decisions]);

  const [mismatch, setMismatch] = useState<OrderMismatch | null>(null);
  const [mismatchLoading, setMismatchLoading] = useState(false);

  useEffect(() => {
    if (!featuredDispute) {
      setMismatch(null);
      return;
    }
    let alive = true;
    setMismatchLoading(true);
    void loadOrderMismatch(featuredDispute).then((res) => {
      if (!alive) return;
      setMismatch(res);
      setMismatchLoading(false);
    });
    return () => {
      alive = false;
    };
  }, [featuredDispute?.id]);

  const [routerData, setRouterData] = useState<RouterSideBySide | null>(null);
  useEffect(() => {
    if (!shop.firstHydSlug || !shop.clockDay) return;
    let alive = true;
    api
      .router(shop.firstHydSlug, shop.clockDay)
      .then((res) => {
        if (alive) setRouterData(res);
      })
      .catch(() => {
        // Fallback uses scoreboard data already loaded
      });
    return () => {
      alive = false;
    };
  }, [shop.firstHydSlug, shop.clockDay]);

  const sharedNote = useMemo(
    () => extractSharedNote(decisions, memoryReads, org),
    [decisions, memoryReads, org],
  );
  const bossQueue = useMemo(
    () => extractBossQueue(decisions, org, featuredDispute, mismatch),
    [decisions, org, featuredDispute, mismatch],
  );
  const growth = useMemo(() => extractTeamGrowth(evolution, org), [evolution, org]);
  const boundaries = useMemo(
    () => extractBoundaries(org, scoreboard, routerData),
    [org, scoreboard, routerData],
  );

  // Tile 5 interactive boss controls
  const [queueIdx, setQueueIdx] = useState(0);
  const [holdOpen, setHoldOpen] = useState(false);
  const [holdNote, setHoldNote] = useState("");

  useEffect(() => {
    if (queueIdx >= bossQueue.pending.length && queueIdx > 0) {
      setQueueIdx(0);
    }
  }, [bossQueue.pending.length, queueIdx]);

  const activeBoss =
    bossQueue.pending.length > 0
      ? bossQueue.pending[Math.min(queueIdx, bossQueue.pending.length - 1)]
      : bossQueue.lastDecided;

  const bossBusy = Boolean(activeBoss && busyId === activeBoss.id);
  const offline = Boolean(orgError && !org);

  const hydCity = shop.cities.find((c) => c.city.toLowerCase().includes("hyderabad"));
  const otherOutlets = shop.outletCount - (hydCity?.branches.length ?? 0);

  const shouldRatio = 1;
  const paidRatio =
    mismatch && mismatch.shouldPaid > 0
      ? Math.max(0.08, Math.min(0.95, mismatch.actuallyPaid / mismatch.shouldPaid))
      : 0.82;

  const handleConfirmHold = async () => {
    if (!activeBoss) return;
    const reason = holdNote.trim() || "Owner chose not now";
    setHoldOpen(false);
    setHoldNote("");
    await onReject(activeBoss.id, reason);
  };

  // Scale context line for Tile 5 (truthful, live from the API)
  const bossScaleLine = useMemo(() => {
    if (!activeBoss || !activeBoss.isPending || bossQueue.pending.length <= 1) return null;
    if (activeBoss.decisionType === "payout.dispute" && bossQueue.disputePendingCount > 1) {
      const disputeIdx =
        bossQueue.pending
          .filter((d) => d.decisionType === "payout.dispute")
          .findIndex((d) => d.id === activeBoss.id) + 1;
      const claimsPart = `${disputeIdx} of ${bossQueue.disputePendingCount} delivery-app claims this week (${fmtInr(bossQueue.disputeTotalInr)} in all)`;
      if (bossQueue.pending.length > bossQueue.disputePendingCount) {
        return `${claimsPart} — ${bossQueue.pending.length} items waiting across the shop`;
      }
      return claimsPart;
    }
    return `1 of ${bossQueue.pending.length} waiting items this week`;
  }, [activeBoss, bossQueue]);

  return (
    <div className="st-shell">
      <header className="st-top">
        <div className="st-top-in">
          <div className="st-brand">
            <div className="st-brand-primary">
              <Mark size={20} />
              <span className="wordmark">mycelium</span>
            </div>
            <span className="top-sep" aria-hidden="true" />
            <span className="st-shop-name">{shop.name}</span>
          </div>
          <button
            type="button"
            className="btn btn-ghost st-hood-btn"
            onClick={onOpenHood}
          >
            <span className="st-hood-main">Look under the hood</span>
            <span className="st-hood-sub">the technical view</span>
          </button>
        </div>
      </header>

      <div className="st-intro-bar">
        <div className="st-intro-in">
          <p className="st-intro-line">
            A team of AI helpers for a restaurant&apos;s back office.{" "}
            <span className="st-intro-wink">
              Named after the fungus network that quietly feeds a forest.
            </span>
          </p>
          <div className="st-honesty-inline" role="note">
            <Dot tone={offline ? "redline" : "accent"} />
            <span>{HONESTY_COPY}</span>
          </div>
        </div>
      </div>

      {offline && (
        <div className="banner" role="alert">
          <div className="banner-in">
            <span className="banner-msg">
              <Dot tone="redline" />
              <span>Can&apos;t reach the shop server right now. Retrying…</span>
            </span>
            <button type="button" className="btn btn-ghost btn-sm" onClick={onRetry}>
              Retry
            </button>
          </div>
        </div>
      )}

      <main className="st-main">
        {/* ==================== TILE 1: MEET THE SHOP ==================== */}
        <section className="st-tile" data-tile="1" aria-labelledby="tile-1-title">
          <div className="st-tile-head">
            <span className="st-eyebrow">01 · Meet the shop</span>
            <h1 id="tile-1-title" className="st-tile-title">
              {shop.outletCount > 0
                ? `${shop.outletCount} outlets, ${shop.cityCount} cities, one tired owner`
                : shop.name}
            </h1>
            <p className="st-tile-lead">
              {shop.name} cooks across {shop.outletCount || "—"} busy kitchens while one owner tries to check every bill, order, and supplier quote.
            </p>
          </div>

          <div className="st-visual-box">
            <ShopIllustration
              hydCount={hydCity?.branches.length ?? Math.min(shop.outletCount, 4)}
              otherCount={otherOutlets}
            />
          </div>

          {shop.cities.length > 0 && (
            <div className="st-cities" aria-label="Shop outlets by city">
              {shop.cities.map((group) => (
                <div key={group.city} className="st-city-group">
                  <div className="st-city-head">
                    <Dot tone="accent" />
                    <span className="st-city-name">{group.city}</span>
                    <span className="st-city-count num">{group.branches.length}</span>
                  </div>
                  <p className="st-branch-plain">
                    {group.branches.map((b) => b.area).join(" · ")}
                  </p>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* ==================== TILE 2: MEET THE TEAM ==================== */}
        <section className="st-tile" data-tile="2" aria-labelledby="tile-2-title">
          <div className="st-tile-head">
            <span className="st-eyebrow">02 · Meet the team</span>
            <h2 id="tile-2-title" className="st-tile-title">
              {roster.activeWorkerCount > 0
                ? `${roster.activeWorkerCount} active helpers share the paperwork`
                : "Meet the helpers"}
            </h2>
            <p className="st-tile-lead">
              Each AI helper has one plain job, so nothing falls through the cracks during the dinner rush.
              {roster.splitGroups.length > 0
                ? " One busy buyer has already split into two specialists."
                : ""}
            </p>
          </div>

          {roster.totalRoleCount > 0 ? (
            <div className="st-roster">
              {roster.manager && (
                <div className="st-worker st-worker-manager">
                  <WorkerAvatar kind={roster.manager.avatar} size={48} />
                  <div className="st-worker-text">
                    <span className="st-worker-title">{roster.manager.title}</span>
                    <span className="st-worker-job">{roster.manager.job}</span>
                  </div>
                </div>
              )}

              {roster.standalone.length > 0 && (
                <ul className="st-team-grid">
                  {roster.standalone.map((member) => (
                    <li key={member.id} className="st-worker">
                      <WorkerAvatar kind={member.avatar} size={48} />
                      <div className="st-worker-text">
                        <span className="st-worker-title">{member.title}</span>
                        <span className="st-worker-job">{member.job}</span>
                      </div>
                    </li>
                  ))}
                </ul>
              )}

              {roster.splitGroups.map((group) => (
                <div key={group.head.id} className="st-split-group">
                  <div className="st-split-group-head">
                    <WorkerAvatar kind={group.head.avatar} size={44} />
                    <div className="st-worker-text">
                      <div className="st-split-group-title-row">
                        <span className="st-worker-title">{group.head.title}</span>
                        <span className="st-split-group-note">
                          {group.head.isPassiveHead ? "Now oversees two specialists" : "Two specialists"}
                          {group.splitDate ? ` · split in two on ${group.splitDate}, see below` : ", see below"}
                        </span>
                      </div>
                      <span className="st-worker-job">
                        {group.head.isPassiveHead
                          ? "No longer handles quotes directly — hands meat and staples quotes to its two buyers."
                          : group.head.job}
                      </span>
                    </div>
                  </div>
                  <ul className="st-specialist-grid">
                    {group.specialists.map((spec) => (
                      <li key={spec.id} className="st-worker st-worker-spec">
                        <WorkerAvatar kind={spec.avatar} size={44} />
                        <div className="st-worker-text">
                          <span className="st-worker-title">{spec.title}</span>
                          <span className="st-worker-job">{spec.job}</span>
                        </div>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          ) : (
            <p className="st-muted">Loading the shop roster…</p>
          )}
        </section>

        {/* ==================== TILE 3: SOMETHING'S OFF ==================== */}
        <section className="st-tile" data-tile="3" aria-labelledby="tile-3-title">
          <div className="st-tile-head">
            <span className="st-eyebrow">03 · Something&apos;s off</span>
            <h2 id="tile-3-title" className="st-tile-title">
              The delivery app paid too little
            </h2>
            <p className="st-tile-lead">
              The Payout Checker checked this week&apos;s payout against our kitchen slips and spotted an order that came up short.
            </p>
          </div>

          <div className="st-mismatch-layout">
            <div className="st-visual-box st-visual-compact">
              <ReceiptGapIllustration shouldRatio={shouldRatio} paidRatio={paidRatio} />
            </div>

            {mismatch ? (
              <div className="st-order-card">
                <div className="st-order-meta">
                  <span className="st-order-tag">
                    {mismatch.outlet}
                    {mismatch.dateLabel ? ` · ${mismatch.dateLabel}` : ""}
                  </span>
                  <span className="mono-sm dim">{mismatch.orderNumber}</span>
                </div>
                {mismatch.itemsSummary && (
                  <p className="st-order-items">{mismatch.itemsSummary}</p>
                )}

                <dl className="st-figures">
                  <div className="st-fig">
                    <dt>{mismatch.shouldLabel}</dt>
                    <dd className="num">{fmtInr(mismatch.shouldPaid)}</dd>
                  </div>
                  <div className="st-fig">
                    <dt>{mismatch.actuallyLabel}</dt>
                    <dd className="num">{fmtInr(mismatch.actuallyPaid)}</dd>
                  </div>
                  <div className="st-fig st-fig-gap">
                    <dt>
                      <Dot tone="wait" />
                      <span>Gap to claim</span>
                    </dt>
                    <dd className="num t-wait">{fmtInr(mismatch.gap)}</dd>
                  </div>
                </dl>

                <p className="st-order-why">{mismatch.whyText}</p>
              </div>
            ) : (
              <div className="st-order-card">
                <p className="st-muted">
                  {mismatchLoading
                    ? "Checking this week's orders against the delivery app statement…"
                    : "No short payout is waiting right now."}
                </p>
              </div>
            )}
          </div>
        </section>

        {/* ==================== TILE 4: SHARED NOTES ==================== */}
        <section className="st-tile" data-tile="4" aria-labelledby="tile-4-title">
          <div className="st-tile-head">
            <span className="st-eyebrow">04 · Shared notes</span>
            <h2 id="tile-4-title" className="st-tile-title">
              One helper remembered what another saw
            </h2>
            <p className="st-tile-lead">
              {sharedNote && sharedNote.claimInr > 0
                ? `${sharedNote.authorTitle} saved why a customer got a refund, and ${sharedNote.readerTitle} used that note to catch a ${fmtInr(sharedNote.claimInr)} mistake.`
                : "When one helper writes down what happened, the next helper sees it before making a call."}
            </p>
          </div>

          {sharedNote ? (
            <div className="st-memory-stage">
              <NotePassIllustration
                authorAvatar={sharedNote.authorAvatar}
                readerAvatar={sharedNote.readerAvatar}
                authorLabel={sharedNote.authorTitle}
                readerLabel={sharedNote.readerTitle}
              />

              <div className="st-note-slip">
                <div className="st-note-head">
                  <Dot tone="memory" />
                  <span className="st-eyebrow">
                    Note passed · {sharedNote.outlet}
                    {sharedNote.dateLabel ? ` · ${sharedNote.dateLabel}` : ""}
                  </span>
                </div>
                <p className="st-note-quote">&ldquo;{sharedNote.causePlain}&rdquo;</p>
                {sharedNote.claimInr > 0 && (
                  <p className="st-note-result">
                    {sharedNote.readerTitle} read this note for {sharedNote.orderNumber} and caught{" "}
                    <strong className="num">{fmtInr(sharedNote.claimInr)}</strong> that the delivery app wrongly took out of our payout.
                  </p>
                )}
                {sharedNote.pairReads != null && (
                  <p className="st-note-foot num">
                    {sharedNote.pairReads} complaint notes passed from {sharedNote.authorTitle} to{" "}
                    {sharedNote.readerTitle} this week.
                  </p>
                )}
              </div>
            </div>
          ) : (
            <p className="st-muted">No shared notes recorded yet.</p>
          )}
        </section>

        {/* ==================== TILE 5: YOU'RE THE BOSS ==================== */}
        <section className="st-tile st-tile-boss" data-tile="5" aria-labelledby="tile-5-title">
          <div className="st-tile-head">
            <span className="st-eyebrow">05 · You&apos;re the boss</span>
            <h2 id="tile-5-title" className="st-tile-title">
              Anything that costs or claims money waits for you
            </h2>
            <p className="st-tile-lead">
              Helpers check sheets and draft notes on their own, but sending a claim, reply, or offer waits for your yes.
            </p>
          </div>

          {activeBoss ? (
            <div className="st-boss-sheet">
              <div className="st-boss-top">
                <div className="st-boss-summary">
                  <div className="st-boss-status">
                    <span className="st-boss-status-main">
                      <Dot tone={activeBoss.isPending ? "wait" : "accent"} />
                      <span className={activeBoss.isPending ? "t-wait" : "t-accent"}>
                        {activeBoss.statusText}
                      </span>
                    </span>
                    {bossQueue.pending.length > 1 && activeBoss.isPending && (
                      <span className="st-boss-count num">
                        Item {queueIdx + 1} of {bossQueue.pending.length}
                      </span>
                    )}
                  </div>

                  {activeBoss.amountText && (
                    <div className="st-boss-amount num">{activeBoss.amountText}</div>
                  )}
                  {bossScaleLine && (
                    <p className="st-boss-scale num">{bossScaleLine}</p>
                  )}
                  {activeBoss.orderLine && (
                    <div className="st-boss-order">{activeBoss.orderLine}</div>
                  )}
                  <div className="st-boss-what">
                    {activeBoss.title} · {activeBoss.outlet}
                  </div>
                  <div className="st-boss-by">Prepared by {activeBoss.actorTitle}</div>
                </div>
                <BossStampIllustration approved={!activeBoss.isPending} />
              </div>

              <div className="st-boss-explain">
                <div className="st-explain-row">
                  <span className="st-eyebrow">Here&apos;s why</span>
                  <p>{activeBoss.whyText}</p>
                </div>
                <div className="st-explain-row">
                  <span className="st-eyebrow">What happens next</span>
                  <p>{activeBoss.nextText}</p>
                </div>
              </div>

              {activeBoss.isPending ? (
                <div className="st-boss-actions-wrap">
                  {!holdOpen ? (
                    <div className="st-boss-actions">
                      <button
                        type="button"
                        className="btn btn-primary st-btn-big"
                        disabled={bossBusy}
                        onClick={() => void onApprove(activeBoss.id)}
                      >
                        {bossBusy ? "Working…" : "Approve"}
                      </button>
                      <button
                        type="button"
                        className="btn st-btn-big"
                        disabled={bossBusy}
                        onClick={() => setHoldOpen(true)}
                      >
                        Not now
                      </button>
                      {bossQueue.pending.length > 1 && (
                        <button
                          type="button"
                          className="btn btn-ghost st-btn-next"
                          disabled={bossBusy}
                          onClick={() => {
                            setHoldOpen(false);
                            setQueueIdx((i) => (i + 1) % bossQueue.pending.length);
                          }}
                        >
                          See next ({bossQueue.pending.length - 1} more)
                        </button>
                      )}
                    </div>
                  ) : (
                    <div className="st-hold-box">
                      <label htmlFor="story-hold-note" className="st-hold-lbl">
                        Short note for the team (optional)
                      </label>
                      <input
                        id="story-hold-note"
                        type="text"
                        className="st-hold-input"
                        value={holdNote}
                        placeholder="Holding off for now"
                        onChange={(e) => setHoldNote(e.target.value)}
                      />
                      <div className="st-boss-actions">
                        <button
                          type="button"
                          className="btn btn-danger st-btn-big"
                          disabled={bossBusy}
                          onClick={() => void handleConfirmHold()}
                        >
                          {bossBusy ? "Working…" : "Hold off on this"}
                        </button>
                        <button
                          type="button"
                          className="btn btn-ghost st-btn-big"
                          disabled={bossBusy}
                          onClick={() => setHoldOpen(false)}
                        >
                          Cancel
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              ) : (
                <div className="st-boss-done">
                  <Dot tone="accent" />
                  <span>Nothing is waiting for your approval right now.</span>
                </div>
              )}
            </div>
          ) : (
            <p className="st-muted">No pending requests right now.</p>
          )}
        </section>

        {/* ==================== TILE 6: THE TEAM GROWS ==================== */}
        <section className="st-tile" data-tile="6" aria-labelledby="tile-6-title">
          <div className="st-tile-head">
            <span className="st-eyebrow">06 · The team grows</span>
            <h2 id="tile-6-title" className="st-tile-title">
              One busy buyer becomes two specialists
            </h2>
            <p className="st-tile-lead">
              {growth && growth.clusters.length >= 2
                ? `When ${growth.parentTitle} had to juggle ${growth.tasksPerWeek ?? "too many"} supplier quotes in one week, it split into ${growth.clusters[0].title} and ${growth.clusters[1].title}. One helper with one job makes fewer mistakes than one juggling two.`
                : "One helper with one job makes fewer mistakes than one juggling two."}
            </p>
          </div>

          {growth && growth.clusters.length >= 2 ? (
            <div className="st-growth-wrap">
              <TeamSplitIllustration
                parentTitle={growth.parentTitle}
                tasksPerWeek={growth.tasksPerWeek}
                leftTitle={growth.clusters[0].title}
                leftCount={growth.clusters[0].count}
                rightTitle={growth.clusters[1].title}
                rightCount={growth.clusters[1].count}
              />

              <div className="st-before-after">
                <div className="st-ba-col">
                  <span className="st-eyebrow">Before · one buyer</span>
                  <p className="st-ba-stat num">
                    {growth.tasksPerWeek ?? "—"} supplier quotes a week
                    {growth.taskThreshold != null && (
                      <span className="dim">
                        {" "}
                        (more than the {growth.taskThreshold} a week one helper is set to handle)
                      </span>
                    )}
                  </p>
                  {growth.worstFixBeforePct != null && (
                    <p className="st-ba-note t-wait num">
                      {growth.worstFixBeforePct}% of{" "}
                      {growth.worstClusterCount != null
                        ? `${growth.worstClusterCount} meat quotes`
                        : "meat quotes"}{" "}
                      had to be corrected by the owner
                    </p>
                  )}
                </div>

                <div className="st-ba-col">
                  <span className="st-eyebrow">
                    After · two specialists{growth.appliedDate ? ` · since ${growth.appliedDate}` : ""}
                  </span>
                  <p className="st-ba-stat num">
                    {growth.clusters[0].count} meat ({growth.clusters[0].sharePct}%) +{" "}
                    {growth.clusters[1].count} staples ({growth.clusters[1].sharePct}%)
                  </p>
                  {growth.clusters[0].afterFixesPct != null && (
                    <p className="st-ba-note t-accent num">
                      {growth.clusters[0].afterFixesPct}% owner fixes since the split
                      {growth.totalAfterTasks != null && (
                        <span className="dim">
                          {" "}
                          (across {growth.totalAfterTasks} quotes:{" "}
                          {growth.clusters[0].afterTasks ?? growth.clusters[0].count} meat,{" "}
                          {growth.clusters[1].afterTasks ?? growth.clusters[1].count} staples)
                        </span>
                      )}
                    </p>
                  )}
                </div>
              </div>
            </div>
          ) : (
            <p className="st-muted">No team split recorded yet.</p>
          )}
        </section>

        {/* ==================== TILE 7: WHAT IT CAN'T DO ==================== */}
        <section className="st-tile" data-tile="7" aria-labelledby="tile-7-title">
          <div className="st-tile-head">
            <span className="st-eyebrow">07 · What it can&apos;t do</span>
            <h2 id="tile-7-title" className="st-tile-title">
              Hard limits, and honest training
            </h2>
            <p className="st-tile-lead">
              Even if you later let helpers handle small routine jobs on their own, these fixed rules never give way — and any helper still learning only watches and suggests.
            </p>
          </div>

          <div className="st-limits-grid">
            {/* Part A: Owner-only rules */}
            <div className="st-limit-box">
              <div className="st-limit-head">
                <LockIllustration />
                <div>
                  <h3 className="st-limit-title">Owner money rules</h3>
                  <p className="st-limit-sub">Fixed rules. The helpers can&apos;t change them.</p>
                </div>
              </div>

              <ul className="st-rule-list">
                {boundaries.rules.map((rule) => (
                  <li key={rule.id} className="st-rule-item">
                    <div className="st-rule-top">
                      <Dot tone={rule.isLocked ? "redline" : "wait"} />
                      <span className="st-rule-name">{rule.title}</span>
                      <span className={rule.isLocked ? "st-rule-tag t-redline" : "st-rule-tag t-wait"}>
                        {rule.isLocked ? "Only you" : "Needs your yes"}
                      </span>
                    </div>
                    <p className="st-rule-desc">{rule.detail}</p>
                  </li>
                ))}
              </ul>
            </div>

            {/* Part B: Kitchen Planner still in training */}
            <div className="st-limit-box">
              <div className="st-limit-head">
                <WorkerAvatar kind="kitchen" size={44} />
                <div>
                  <h3 className="st-limit-title">The Kitchen Planner is still in training</h3>
                  <p className="st-limit-sub">
                    Watches and suggests — never decides daily cooking amounts on its own yet.
                  </p>
                </div>
              </div>

              <div className="st-train-body">
                <div className="st-train-numbers">
                  <div>
                    <span className="st-eyebrow">Score so far</span>
                    <div className="st-train-big num">
                      {boundaries.training.winRatePct != null
                        ? `${boundaries.training.winRatePct}%`
                        : "—"}
                    </div>
                  </div>
                  <div className="st-train-vs">
                    <span className="st-eyebrow">Pass mark</span>
                    <div className="st-train-target num">
                      {boundaries.training.targetPct != null
                        ? `${boundaries.training.targetPct}%`
                        : "—"}
                    </div>
                  </div>
                </div>

                {boundaries.training.winRatePct != null && (
                  <div className="st-meter" aria-label="Kitchen Planner training score meter">
                    <div className="st-meter-track">
                      <div
                        className="st-meter-fill"
                        style={{
                          width: `${Math.min(100, Math.max(0, boundaries.training.winRatePct))}%`,
                        }}
                      />
                      {boundaries.training.targetPct != null && (
                        <span
                          className="st-meter-bar"
                          style={{
                            left: `${Math.min(100, Math.max(0, boundaries.training.targetPct))}%`,
                          }}
                        />
                      )}
                    </div>
                    <div className="st-meter-labels">
                      <span className="num">0%</span>
                      {boundaries.training.targetPct != null && (
                        <span
                          className="st-meter-target-lbl num"
                          style={{
                            left: `${Math.min(100, Math.max(0, boundaries.training.targetPct))}%`,
                          }}
                        >
                          Pass mark {boundaries.training.targetPct}%
                        </span>
                      )}
                      <span className="num">100%</span>
                    </div>
                  </div>
                )}

                <p className="st-train-copy">
                  {boundaries.training.winRatePct != null && boundaries.training.targetPct != null
                    ? `Across ${boundaries.training.sampleCount ?? "—"} test days, it beat the shop's usual guess (the last 4 weeks' average for that day of the week) ${boundaries.training.winRatePct}% of the time — short of the ${boundaries.training.targetPct}% pass mark.`
                    : "Still measuring its track record against the last 4 weeks' average for each day of the week."}
                </p>
                <p className="st-train-why">
                  Why {boundaries.training.targetPct ?? 60}%? It has to beat the shop&apos;s usual guess more often than not, by a clear margin, before it is trusted to lead suggestions — and even then, you still approve each day&apos;s cooking plan.
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* ==================== CLOSING LINE & FOOTER ==================== */}
        <footer className="st-closing">
          <p className="st-endline">
            It starts small. It grows specialists when the work demands it.
          </p>
          <div className="st-closing-actions">
            <button type="button" className="btn btn-primary st-btn-hood-foot" onClick={onOpenHood}>
              <span>Look under the hood →</span>
              <span className="st-hood-foot-sub">the technical view</span>
            </button>
          </div>
          <div className="st-honesty-foot" role="note">
            <Dot tone={offline ? "redline" : "accent"} />
            <span>{HONESTY_COPY}</span>
          </div>
        </footer>
      </main>
    </div>
  );
}
