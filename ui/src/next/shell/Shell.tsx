import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link, useRoute } from "../lib/router";
import { getSample, SAMPLE_ORDER, type DataSource } from "../data/samples";
import { decisionKey, store, useStore } from "../lib/store";
import type { SampleId } from "../data/types";
import { Badge } from "../ui/ui";
import { Search } from "./Search";

type Place = { to: string; label: string; hint: string; meta?: string; icon: ReactNode };

export function Shell({ children, source }: { children: ReactNode; source: DataSource }) {
  const { path, go } = useRoute();
  const sampleId = useStore((s) => s.sample);
  const splitActive = useStore((s) => s.splitActive[s.sample]);
  const decisionsState = useStore((s) => s.decisions);

  const [searchOpen, setSearchOpen] = useState(false);
  const mainRef = useRef<HTMLElement>(null);

  const idx = getSample(sampleId);
  const { bundle } = idx;
  const work = splitActive ? bundle.work_after_split : bundle.work_before_split;
  const grow = splitActive ? bundle.grow_after_split : bundle.grow_before_split;

  const waiting = work.drafts.filter((d) => {
    const ov = decisionsState[decisionKey(sampleId, d.uid)];
    return !ov || ov.state === "waiting";
  }).length;

  const ps: Place[] = [
    { to: "/past", label: "Past", hint: "What you missed", meta: bundle.rewind.headline.money_text, icon: <IconPast /> },
    { to: "/today", label: "Today", hint: "What needs your yes", meta: waiting ? String(waiting) : "0", icon: <IconToday /> },
    { to: "/ahead", label: "Ahead", hint: "What could happen", meta: `${bundle.dream_meta.runs} runs`, icon: <IconAhead /> },
    { to: "/team", label: "Team", hint: "Who does the work", meta: String(grow.helpers.length), icon: <IconTeam /> },
  ];

  const here = ps.find((p) => path === p.to || path.startsWith(p.to + "/"))?.to ?? "/past";

  const onSwitchSample = (next: SampleId) => {
    if (next === sampleId) return;
    store.setSample(next);
    // Keep the user on the same top-level tab when switching businesses, clearing item uids from the old business.
    go(`${here}?sample=${next}`, { replace: true });
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement;
      const typing = t.closest("input, textarea, [contenteditable=true], select");
      if ((e.key === "k" && (e.metaKey || e.ctrlKey)) || (e.key === "/" && !typing)) {
        e.preventDefault();
        setSearchOpen(true);
      }
    };
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  }, []);

  const first = useRef(true);
  useEffect(() => {
    if (first.current) { first.current = false; return; }
    const h = document.getElementById("page-title");
    h?.focus({ preventScroll: true });
  }, [here]);

  return (
    <div className="shell">
      <a className="skip" href="#main">Skip to content</a>

      <nav className="rail" aria-label="Main">
        <div className="rail-biz">
          <span className="rail-biz-name">{bundle.meta.name}</span>
          <span className="rail-biz-size">{bundle.meta.size}, {bundle.meta.currency}</span>
          <span className="rail-biz-source" role="status" title={source.kind === "frozen" ? source.reason : undefined}>
            <Badge kind="REAL" title="Real engine running on a made-up contract sample." />
            {source.kind === "live" && "Live from the engine"}
            {source.kind === "loading" && "Asking the engine…"}
            {source.kind === "frozen" && "Saved engine run"}
          </span>
        </div>

        <button className="rail-search" type="button" onClick={() => setSearchOpen(true)} aria-keyshortcuts="Control+K Meta+K /">
          <IconSearch /><span>Search</span><kbd aria-hidden="true">/</kbd>
        </button>

        <ol className="rail-places">
          {ps.map((p) => (
            <li key={p.to} className={p.to === "/team" ? "rail-team" : ""}>
              <Link to={p.to} className="rail-link" aria-current={here === p.to ? "page" : undefined}>
                <span className="rail-node" aria-hidden="true" />
                <span className="rail-label">
                  <span className="rail-top">
                    <span>{p.label}</span>
                    {p.meta && <span className="rail-meta">{p.meta}{p.to === "/today" && <span className="sr-only"> waiting</span>}</span>}
                  </span>
                  <span className="rail-hint">{p.hint}</span>
                </span>
              </Link>
            </li>
          ))}
        </ol>

        <div className="rail-foot">
          <Link to="/settings" className="rail-link rail-settings" aria-current={path.startsWith("/settings") ? "page" : undefined}>
            <span className="rail-label">
              Settings
              <span className="rail-hint">Rules and links, CONCEPT</span>
            </span>
          </Link>
          <a href="/?view=onboard" className="rail-link rail-old">
            <span className="rail-label">Earlier version</span>
          </a>
        </div>
      </nav>

      <div className="stage">
        <div className="topstrip" role="region" aria-label="Mycelium positioning and business sample">
          <p className="topstrip-headline">
            Mycelium fits into a business and grows with it. Street vendor to big company.
          </p>
          <div className="sample-pick">
          <span className="sample-pick-label" id="sample-pick-label">Made-up sample</span>
          <div className="sample-switch" role="group" aria-labelledby="sample-pick-label">
            {SAMPLE_ORDER.map((s) => (
              <button
                key={s.id}
                type="button"
                className="sample-btn"
                aria-pressed={sampleId === s.id}
                onClick={() => onSwitchSample(s.id)}
              >
                <span className="sample-btn-name">{s.short}</span>
                <span className="sample-btn-cur">{s.currency}</span>
              </button>
            ))}
          </div>
          </div>
        </div>

        <main id="main" ref={mainRef} className="main" tabIndex={-1}>{children}</main>
      </div>

      <nav className="bottombar" aria-label="Main">
        {ps.map((p) => (
          <Link key={p.to} to={p.to} className="bottombar-link" aria-current={here === p.to ? "page" : undefined}>
            {p.icon}<span>{p.label}</span>
            {p.to === "/today" && waiting > 0 && (
              <span className="bottombar-count" aria-label={`${waiting} waiting`}>{waiting}</span>
            )}
          </Link>
        ))}
      </nav>

      <Search open={searchOpen} onClose={() => setSearchOpen(false)} />
    </div>
  );
}

const S = { width: 20, height: 20, viewBox: "0 0 20 20", fill: "none", stroke: "currentColor", strokeWidth: 1.6, "aria-hidden": true } as const;
function IconPast() { return <svg {...S}><path d="M3 10a7 7 0 1 0 2-4.9" /><path d="M3 3v3.5h3.5" /><path d="M10 6.5V10l2.5 1.5" /></svg>; }
function IconToday() { return <svg {...S}><rect x="3" y="4" width="14" height="13" rx="2" /><path d="M3 8h14M7 2.5v3M13 2.5v3" /><path d="M7.5 12.5l2 2 3.5-4" /></svg>; }
function IconAhead() { return <svg {...S}><path d="M2 10h6" /><path d="M8 10c3 0 4-5 10-5M8 10h10M8 10c3 0 4 5 10 5" strokeDasharray="2.2 2.2" /></svg>; }
function IconTeam() { return <svg {...S}><path d="M5 3v14M5 9c0 3 10 2 10 6v2" /><rect x="3" y="2" width="4" height="3" rx="1" /><rect x="13" y="15" width="4" height="3" rx="1" /><rect x="3" y="15" width="4" height="3" rx="1" /></svg>; }
function IconSearch() { return <svg {...S} width={16} height={16}><circle cx="9" cy="9" r="5.5" /><path d="M13 13l4 4" /></svg>; }
