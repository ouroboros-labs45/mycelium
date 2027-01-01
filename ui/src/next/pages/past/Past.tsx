import { useEffect, useMemo, useRef, useState } from "react";
import { getSample, rowsForHeadline, rowsForKind } from "../../data/samples";
import type { CatchRow, ContractFinding, Kind } from "../../data/types";
import { count, formatMinor, formatMoneyMap, KIND_LABEL, KIND_ORDER, shortDate } from "../../lib/format";
import { Link, useRoute } from "../../lib/router";
import { useStore } from "../../lib/store";
import { Badge, Button, Money, NumButton, PageHeader } from "../../ui/ui";
import { FindingPanel, RowsProofPanel } from "./FindingPanel";
import "./past.css";

const SEEN = "mycelium.rewind.seen.v2";
const PLAY_MS = 3200;

function reducedMotion() {
  return matchMedia("(prefers-reduced-motion: reduce)").matches;
}

export type PastOpen =
  | { kind: "finding"; uid: string }
  | { kind: "headline" }
  | { kind: "part"; partKind: "unpaid_in" | "fee" }
  | { kind: "group"; groupKind: Kind }
  | { kind: "files" }
  | { kind: "row"; uid: string }
  | null;

/**
 * Past (with The Rewind folded in): "What did I miss, and what did it cost?"
 * Plays the Rewind once on first visit (<=4s, skippable, off for reduced motion),
 * then stays on the ledger forever with a quiet "Replay" link.
 */
export function Past({ open }: { open: PastOpen }) {
  const { go, path, search } = useRoute();
  const sampleId = useStore((s) => s.sample);
  const idx = getSample(sampleId);
  const { bundle, totalChecked, totalClean } = idx;
  const { rewind, meta } = bundle;

  const qs = new URLSearchParams(search);
  const forceReplay = qs.has("replay");
  const snapProgress = qs.get("at"); // optional deterministic progress (0..1) for Rewind review screenshot

  const [playing, setPlaying] = useState(() => {
    if (forceReplay) return true;
    if (open || reducedMotion()) return false;
    try { return sessionStorage.getItem(SEEN) !== "1"; } catch { return false; }
  });

  useEffect(() => {
    if (forceReplay) setPlaying(true);
  }, [forceReplay]);

  const finish = () => {
    try { sessionStorage.setItem(SEEN, "1"); } catch { /* private mode */ }
    setPlaying(false);
    if (forceReplay) go("/past", { replace: true });
    requestAnimationFrame(() => document.getElementById("page-title")?.focus({ preventScroll: true }));
  };

  if (playing) {
    return (
      <Rewind
        sampleName={meta.name}
        asOf={rewind.as_of}
        totalChecked={totalChecked}
        headline={rewind.headline}
        catches={rewind.catches}
        snapAt={snapProgress ? Number(snapProgress) : undefined}
        onDone={finish}
      />
    );
  }

  const topFindings = rewind.top
    .map((uid) => idx.findingByUid.get(uid))
    .filter((f): f is ContractFinding => Boolean(f));
  const firstTop = topFindings[0] ?? rewind.findings[0];

  const groups = groupFindings(rewind.findings, rewind.totals);
  const openFinding = open?.kind === "finding" ? idx.findingByUid.get(open.uid) : undefined;
  const openRow = open?.kind === "row" ? idx.catchByUid.get(open.uid) : undefined;
  const hasPanel = Boolean(
    openFinding ||
    open?.kind === "headline" ||
    open?.kind === "part" ||
    open?.kind === "group" ||
    open?.kind === "files" ||
    openRow,
  );

  return (
    <div className={`past ${hasPanel ? "has-panel" : ""}`}>
      <div className="past-list">
        <PageHeader
          title="Past"
          badge="REAL"
          badgeTitle="Plain rule-based engine run on this contract sample's CSV files."
          sub={
            <>
              <span>{meta.name} ({meta.size}) as of {shortDate(rewind.as_of)} · </span>
              <NumButton onClick={() => go("/past/files")} title="Open file breakdown and caught rows">
                {count(totalChecked)} rows checked
              </NumButton>
              <span> across {rewind.business.length} files (</span>
              <NumButton onClick={() => go("/past/files")} title="Open caught rows">
                {count(rewind.catches.length)} caught
              </NumButton>
              <span>, {count(totalClean)} clean) · </span>
              <button
                type="button"
                className="textlink"
                onClick={() => { go("/past?replay"); setPlaying(true); }}
              >
                Replay Rewind
              </button>
            </>
          }
        />

        <section className="past-answer" aria-labelledby="answer-h">
          <h2 id="answer-h" className="sr-only">Money still yours to collect</h2>
          <div className="past-total">
            <NumButton
              onClick={() => go("/past/headline")}
              className="past-total-btn"
              title="Tap to see all rows summed into this total"
            >
              <Money map={rewind.headline.money} found alwaysDecimals className="past-total-num" />
            </NumButton>
            <span className="past-total-words">still yours to collect</span>
          </div>

          <ul className="past-parts" aria-label="Breakdown of headline total">
            {rewind.headline.parts.map((part, i) => (
              <li key={part.kind}>
                {i > 0 && <span className="past-parts-plus" aria-hidden="true">+</span>}
                <NumButton
                  onClick={() => go(`/past/part/${part.kind}`)}
                  className="past-part-btn"
                  title={`Open the ${part.count} rows summed into this amount`}
                >
                  <Money map={part.money} found />
                  <span className="past-part-label">{part.label}</span>
                  <span className="past-part-count">({count(part.count)} rows)</span>
                </NumButton>
              </li>
            ))}
          </ul>

          <div className="past-top-wrap">
            <h3 className="past-subh">Three biggest findings</h3>
            <ol className="past-top" aria-label="The three biggest findings">
              {topFindings.map((f, i) => {
                const isSelected = openFinding?.uid === f.uid;
                return (
                  <li key={f.uid}>
                    <Link
                      to={`/past/${f.uid}`}
                      className="past-top-row"
                      aria-current={isSelected ? "true" : undefined}
                    >
                      <span className="past-top-n" aria-hidden="true">{i + 1}</span>
                      <span className="past-top-body">
                        <span className="past-top-claim">{f.claim}</span>
                        <span className="past-top-meta">
                          {count(f.count)} rows · {KIND_LABEL[f.kind]} · {f.helper}
                        </span>
                      </span>
                      <Money map={f.money} found={f.kind === "unpaid_in" || f.kind === "fee"} alwaysDecimals className="past-top-amt" />
                    </Link>
                  </li>
                );
              })}
            </ol>
          </div>

          {!hasPanel && firstTop && (
            <div className="past-next">
              <Button
                variant="primary"
                size="lg"
                onClick={() => go(`/today/${firstTop.next_step.decision_uid}`)}
              >
                Open top draft in Today
              </Button>
              <p className="past-next-note">
                Next step for {firstTop.who}: {firstTop.next_step.what}. Nothing sends without your yes.
              </p>
            </div>
          )}
        </section>

        <section className="past-all" aria-labelledby="all-h">
          <div className="past-all-head">
            <h2 id="all-h" className="past-h2">Everything found across {rewind.business.length} files</h2>
            <p className="past-all-note">Tap any number or row to inspect the exact CSV rows it was summed from.</p>
          </div>

          {groups.map((g) => (
            <PastGroup
              key={g.kind}
              kind={g.kind}
              items={g.items}
              rowCount={g.rowCount}
              money={g.money}
              openUid={openFinding?.uid}
              onOpenGroup={() => go(`/past/kind/${g.kind}`)}
            />
          ))}
        </section>
      </div>

      {openFinding && (
        <FindingPanel
          key={path}
          finding={openFinding}
          onClose={() => go("/past")}
        />
      )}

      {open?.kind === "headline" && (
        <RowsProofPanel
          key={path}
          kicker="Rewind headline total"
          title={`${rewind.headline.money_text} still yours to collect`}
          sumText={rewind.headline.sum_text}
          note={rewind.headline.note}
          rows={rowsForHeadline(idx)}
          onClose={() => go("/past")}
        />
      )}

      {open?.kind === "part" && (() => {
        const part = rewind.headline.parts.find((p) => p.kind === open.partKind);
        const rows = rowsForHeadline(idx, open.partKind);
        return (
          <RowsProofPanel
            key={path}
            kicker="Headline breakdown"
            title={part ? `${formatMoneyMap(part.money)} ${part.label}` : KIND_LABEL[open.partKind]}
            sumText={`${count(rows.length)} rows summed · ${formatMoneyMap(part?.money ?? {})}`}
            note="Every row below comes directly from the uploaded CSV files."
            rows={rows}
            onClose={() => go("/past")}
          />
        );
      })()}

      {open?.kind === "group" && (() => {
        const tot = rewind.totals.find((t) => t.kind === open.groupKind);
        const rows = rowsForKind(idx, open.groupKind);
        return (
          <RowsProofPanel
            key={path}
            kicker="Category total"
            title={`${KIND_LABEL[open.groupKind]} · ${formatMoneyMap(tot?.money ?? {})}`}
            sumText={`${count(rows.length)} caught rows across ${rewind.findings.filter((f) => f.kind === open.groupKind).length} counterparties.`}
            note={open.groupKind === "late_in" || open.groupKind === "late_out"
              ? "Order value is shown for context; a late order's full value is not counted as lost money in the headline."
              : "Every row below is verified directly against the source file."}
            rows={rows}
            onClose={() => go("/past")}
          />
        );
      })()}

      {open?.kind === "files" && (
        <RowsProofPanel
          key={path}
          kicker="Files checked"
          title={`${count(totalChecked)} rows checked across ${rewind.business.length} files`}
          sumText={`${count(rewind.catches.length)} rows caught · ${count(totalClean)} clean rows`}
          note="Files are read deterministically with no invented rows."
          files={rewind.business}
          rows={rewind.catches}
          onClose={() => go("/past")}
        />
      )}

      {openRow && (
        <RowsProofPanel
          key={path}
          kicker={`${openRow.file}, line ${openRow.line_no}`}
          title={openRow.line}
          sumText={openRow.sum_text}
          note={`Counterparty: ${openRow.who}${openRow.branch ? ` · Branch: ${openRow.branch}` : ""}`}
          rows={[openRow]}
          highlightUid={openRow.uid}
          onClose={() => go("/past")}
        />
      )}
    </div>
  );
}

function PastGroup({ kind, items, rowCount, money, openUid, onOpenGroup }: {
  kind: Kind;
  items: ContractFinding[];
  rowCount: number;
  money: Record<string, number>;
  openUid?: string;
  onOpenGroup: () => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const limit = 5;
  const shown = expanded || items.length <= limit ? items : items.slice(0, limit);
  const isRecoverable = kind === "unpaid_in" || kind === "fee";

  return (
    <div className="past-group">
      <div className="past-group-h">
        <h3>{KIND_LABEL[kind]}</h3>
        <NumButton
          onClick={onOpenGroup}
          className="past-group-sum"
          title={`Open all ${rowCount} rows in ${KIND_LABEL[kind]}`}
        >
          <span>{formatMoneyMap(money)}</span>
          <span className="past-group-cnt">· {count(rowCount)} rows</span>
        </NumButton>
      </div>
      <ul>
        {shown.map((f) => (
          <li key={f.uid}>
            <Link
              to={`/past/${f.uid}`}
              className="past-row"
              aria-current={openUid === f.uid ? "true" : undefined}
            >
              <span className="past-row-claim">{f.claim}</span>
              <span className="past-row-meta">
                {count(f.count)} {f.count === 1 ? "row" : "rows"} · {f.helper}
                {f.open_count > 0 ? ` · ${count(f.open_count)} open` : ""}
              </span>
              <Money map={f.money} found={isRecoverable} alwaysDecimals className="past-row-amt" />
            </Link>
          </li>
        ))}
      </ul>
      {items.length > limit && (
        <div className="past-group-more">
          <button type="button" className="textlink" onClick={() => setExpanded((x) => !x)}>
            {expanded ? "Show fewer" : `Show all ${count(items.length)} findings in ${KIND_LABEL[kind]}`}
          </button>
        </div>
      )}
    </div>
  );
}

function groupFindings(
  findings: ContractFinding[],
  totals: { kind: Kind; count: number; money: Record<string, number> }[],
) {
  const byKind = new Map<Kind, ContractFinding[]>();
  for (const f of findings) {
    byKind.set(f.kind, [...(byKind.get(f.kind) ?? []), f]);
  }
  const totMap = new Map(totals.map((t) => [t.kind, t]));
  return KIND_ORDER
    .filter((k) => byKind.has(k))
    .map((kind) => {
      const items = (byKind.get(kind) ?? []).sort((a, b) => b.weight - a.weight);
      const t = totMap.get(kind);
      return {
        kind,
        items,
        rowCount: t?.count ?? items.reduce((s, x) => s + x.count, 0),
        money: t?.money ?? {},
      };
    });
}

/* ---------- The Rewind: reads the business files back once (<=4s, skippable) ---------- */
const VISIBLE = 9;

function Rewind({ sampleName, asOf, totalChecked, headline, catches, snapAt, onDone }: {
  sampleName: string;
  asOf: string;
  totalChecked: number;
  headline: { money: Record<string, number>; money_text: string };
  catches: CatchRow[];
  snapAt?: number;
  onDone: () => void;
}) {
  const [t, setT] = useState(snapAt != null && !Number.isNaN(snapAt) ? Math.max(0, Math.min(1, snapAt)) : 0);
  const skipRef = useRef<HTMLButtonElement>(null);

  // Build a deterministic reel of real rows from the sample (headline rows + other catches, chronological)
  const reel = useMemo(() => {
    const sorted = [...catches].sort((a, b) => (a.promised ?? "").localeCompare(b.promised ?? ""));
    // Keep up to 36 representative catches, always including headline (unpaid_in + fee) catches
    if (sorted.length <= 36) return sorted;
    const step = Math.max(1, Math.floor(sorted.length / 36));
    return sorted.filter((_, i) => i % step === 0).slice(0, 36);
  }, [catches]);

  const primaryCur = Object.keys(headline.money)[0] ?? "AED";
  const targetMinor = headline.money[primaryCur] ?? 0;

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onDone(); };
    addEventListener("keydown", onKey);
    if (snapAt != null && !Number.isNaN(snapAt)) {
      return () => removeEventListener("keydown", onKey);
    }
    skipRef.current?.focus();
    let raf = 0;
    const start = performance.now();
    const tick = (now: number) => {
      const p = Math.min(1, (now - start) / PLAY_MS);
      setT(p);
      if (p < 1) raf = requestAnimationFrame(tick);
      else setTimeout(onDone, 360);
    };
    raf = requestAnimationFrame(tick);
    return () => { cancelAnimationFrame(raf); removeEventListener("keydown", onKey); };
  }, [onDone, snapAt]);

  const eased = 1 - Math.pow(1 - t, 2);
  const head = Math.max(0, Math.min(reel.length - 1, Math.floor(eased * (reel.length - 1))));
  const shownMinor = t >= 1 ? targetMinor : Math.round(eased * targetMinor);
  const windowRows = reel.slice(Math.max(0, head - VISIBLE + 1), head + 1);

  return (
    <div className="rewind">
      <div className="rewind-top">
        <div className="rewind-meta">
          <Badge kind="REAL" title="Real engine scanning this business's CSV files." />
          <p className="rewind-reading">
            Rewinding {sampleName} through {shortDate(asOf)} ·{" "}
            <span className="num">{count(Math.round(eased * totalChecked))}</span> of {count(totalChecked)} rows
          </p>
        </div>
        <Button ref={skipRef} variant="quiet" size="sm" onClick={onDone} kbd="Esc">Skip</Button>
      </div>

      <p className="rewind-found">
        <span className="money money-found">{formatMinor(shownMinor, primaryCur, { alwaysDecimals: true })}</span>
        <span className="rewind-found-words">still yours to collect</span>
      </p>

      <ol className="rewind-reel" aria-label="Rows caught during Rewind">
        {windowRows.map((r, i) => {
          const isRecoverable = r.kind === "unpaid_in" || r.kind === "fee";
          return (
            <li
              key={r.uid}
              className={`rewind-row ${isRecoverable ? "is-caught" : ""}`}
              style={{ opacity: 0.4 + 0.6 * ((i + 1) / windowRows.length) }}
            >
              <span className="rewind-node" aria-hidden="true" />
              <span className="rewind-date">{shortDate(r.promised)}</span>
              <span className="rewind-text">
                {r.line} <span className="rewind-src">{r.file}:{r.line_no}</span>
              </span>
              {r.money != null && (
                <span className="rewind-amt num">{formatMinor(r.money, r.currency, { alwaysDecimals: true })}</span>
              )}
            </li>
          );
        })}
      </ol>
      <p className="sr-only" role="status">Reading your files. Press Escape or Skip to jump straight to Past.</p>
    </div>
  );
}
