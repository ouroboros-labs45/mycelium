import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, ApiError, MOCK_FORECAST } from "./api";
import type { BusEvent, Cell, CostSummary, DialName, Partition } from "./types";
import { usePoll } from "./usePoll";
import { fmtNum, fmtUsd } from "./format";
import { Card, Chip, Dial, Dot, Empty, ReasonDialog, Tabs, Tag, Toasts, type TabItem, type Toast } from "./ui";
import { Mark } from "./Mark";
import { KpiStrip } from "./KpiStrip";
import { OrgGraph } from "./OrgGraph";
import { MemoryTraces } from "./MemoryTraces";
import { Ledger, type LedgerFilter } from "./Ledger";
import { AutonomyPanel, findLockLine } from "./AutonomyPanel";
import { DetailPanel } from "./DetailPanel";
import { ForecastCard } from "./ForecastCard";
import { Timeline } from "./Timeline";
import { EvolutionBody, EvolutionPanel, evoLabel } from "./EvolutionPanel";
import { FissionGate } from "./FissionPanel";
import { ScoreboardCard } from "./Scoreboard";
import { WhatIfCard } from "./WhatIf";
import { CouncilCard } from "./Council";
import { RouterCard } from "./RouterCard";
import { ReplayBar, StoryModal, type StoryState } from "./Replay";
import { cellsAt, evoRecord, isEvoEvent, proposedSeq } from "./replay";
import { StoryView } from "./story/StoryView";

const POLL_MS = 3000;
const USE_MOCK = new URLSearchParams(location.search).has("mock");

type ViewMode = "story" | "hood";
type TabId = "decisions" | "org" | "memory" | "forecast" | "council";
const TABS: readonly TabItem<TabId>[] = [
  { value: "decisions", label: <>Decisions <span className="tab-term">(ledger)</span></> },
  { value: "org", label: <>Team <span className="tab-term">(org)</span></> },
  { value: "memory", label: <>Shared notes <span className="tab-term">(memory)</span></> },
  { value: "forecast", label: <>Predictions <span className="tab-term">(forecast)</span></> },
  { value: "council", label: <>Group calls <span className="tab-term">(council)</span></> },
];
const TAB_SET = new Set<string>(TABS.map((t) => t.value));

const TAB_GUIDE: Record<TabId, { title: string; term: string; what: string }> = {
  decisions: {
    title: "Decisions",
    term: "ledger",
    what: "Every action the team took or drafted, who asked for it, and what is waiting for your yes.",
  },
  org: {
    title: "Team",
    term: "org",
    what: "Who is on the roster, how much freedom each role has, and when a busy role split into specialists.",
  },
  memory: {
    title: "Shared notes",
    term: "memory",
    what: "Which helpers read notes written by another helper, so nobody misses what a teammate already caught.",
  },
  forecast: {
    title: "Predictions",
    term: "forecast",
    what: "How many portions the kitchen planner expects tomorrow, and whether its score beats the baseline rule.",
  },
  council: {
    title: "Group calls",
    term: "council",
    what: "Big calls like menu price changes where several helpers weigh in before sending a draft to you.",
  },
};

function readInitialTab(): TabId {
  const raw = (new URLSearchParams(location.search).get("tab") ?? "").toLowerCase();
  return TAB_SET.has(raw) ? (raw as TabId) : "decisions";
}

function readInitialView(): ViewMode {
  const params = new URLSearchParams(location.search);
  const v = (params.get("view") ?? "").toLowerCase();
  if (v === "story") return "story";
  if (v === "hood") return "hood";
  const rawTab = (params.get("tab") ?? "").toLowerCase();
  if (TAB_SET.has(rawTab) || params.has("replay")) return "hood";
  return "story";
}

function fmtSimHeader(iso: string | undefined | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  const datePart = d.toLocaleDateString("en-GB", { day: "2-digit", month: "short" });
  const timePart = d.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", hour12: false });
  const tz = iso.endsWith("+05:30") ? " IST" : "";
  return `${datePart} ${timePart}${tz}`;
}

const CITY_NAME: Record<string, string> = { hyd: "Hyderabad", dubai: "Dubai", blr: "Bengaluru", bom: "Mumbai", del: "Delhi" };

function deriveOutlets(partitions?: Partition[]): string | null {
  if (!partitions) return null;
  const branches = partitions.filter((p) => p.kind === "branch");
  if (branches.length === 0) return null;
  const counts = new Map<string, number>();
  for (const b of branches) {
    const slug = b.id.replace(/^branch:/, "");
    const prefix = slug.split("-")[0]?.toLowerCase() ?? slug;
    const city = CITY_NAME[prefix] ?? (prefix ? prefix[0].toUpperCase() + prefix.slice(1) : slug);
    counts.set(city, (counts.get(city) ?? 0) + 1);
  }
  const breakdown = [...counts.entries()].map(([city, n]) => `${city} ${n}`).join(", ");
  return `${branches.length} outlet${branches.length === 1 ? "" : "s"}${breakdown ? ` · ${breakdown}` : ""}`;
}

type Backends = Record<string, { calls: number; tokens: number; cost_usd: number }>;
const BACKEND_LABEL: Record<string, string> = {
  agy: "agy (Google AI Pro)",
  gemini: "Gemini free tier",
  cache: "cache",
  stub: "stub",
  "world-engine-v0": "World Engine",
};

function CostMeter({ costs, cells, backends }: { costs?: CostSummary; cells: Cell[]; backends?: Backends }) {
  const [open, setOpen] = useState(false);
  const wrapRef = useRef<HTMLDivElement>(null);
  const entries = Object.entries(costs ?? {});
  const tokens = entries.reduce((a, [, v]) => a + v.tokens, 0);
  const usd = entries.reduce((a, [, v]) => a + v.cost_usd, 0);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    window.addEventListener("mousedown", onDown);
    window.addEventListener("keydown", onKey);
    return () => { window.removeEventListener("mousedown", onDown); window.removeEventListener("keydown", onKey); };
  }, [open]);

  return (
    <div className="meter-wrap" ref={wrapRef}>
      <button
        type="button"
        className="meter-trigger"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        title="Token + dollar spend per cell, from /api/costs"
      >
        <span>{entries.length > 0 ? fmtUsd(usd) : "$—"}</span>
        <span className="faint" aria-hidden>▾</span>
      </button>
      {open && (
        <div className="meter-pop" role="dialog" aria-label="Cost breakdown">
          <div className="meter-total">
            <span className="dim">Cost</span> <b>{fmtNum(tokens)}</b> tokens · <b>{fmtUsd(usd)}</b>
          </div>
          {backends && Object.keys(backends).length > 0 && (
            <div className="meter-cells" title="Which backend served each call (from /api/costs/backends). agy and Gemini free tier log $0.">
              <div className="eyebrow">Served by</div>
              {Object.entries(backends).map(([b, v]) => (
                <div key={b} className="meter-cell">
                  <span>{BACKEND_LABEL[b] ?? b}</span>
                  <span><b>{v.calls}</b> calls · {fmtUsd(v.cost_usd)}</span>
                </div>
              ))}
            </div>
          )}
          {entries.length === 0 ? (
            <div className="sub">No spend recorded yet.</div>
          ) : (
            <details className="meter-more" open>
              <summary>per cell ({entries.length}) · {entries.filter(([, v]) => v.tokens === 0).length} deterministic</summary>
              <div className="meter-cells">
                {[...entries].sort((a, b) => b[1].tokens - a[1].tokens).map(([id, v]) => (
                  <div key={id} className="meter-cell">
                    <span>{cells.find((c) => c.id === id)?.name ?? id}</span>
                    {v.tokens === 0
                      ? <Chip tone="teal" title="No LLM calls: pure arithmetic">0 tok · deterministic</Chip>
                      : <b>{fmtNum(v.tokens)} tok · {fmtUsd(v.cost_usd)}</b>}
                  </div>
                ))}
              </div>
            </details>
          )}
        </div>
      )}
    </div>
  );
}

export default function App() {
  const [view, setViewState] = useState<ViewMode>(readInitialView);
  const [tab, setTabState] = useState<TabId>(readInitialTab);

  const setView = useCallback((next: ViewMode) => {
    setViewState(next);
    const params = new URLSearchParams(location.search);
    params.set("view", next);
    if (next === "story") params.delete("tab");
    const qs = params.toString();
    history.replaceState(null, "", qs ? `?${qs}` : location.pathname);
    window.scrollTo({ top: 0 });
  }, []);

  const setTab = useCallback((next: TabId) => {
    setTabState(next);
    setViewState("hood");
    const params = new URLSearchParams(location.search);
    params.set("view", "hood");
    if (next === "decisions") params.delete("tab");
    else params.set("tab", next);
    const qs = params.toString();
    history.replaceState(null, "", qs ? `?${qs}` : location.pathname);
  }, []);

  const [replayOpen, setReplayOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [ledgerFilter, setLedgerFilter] = useState<LedgerFilter>("all");

  const org = usePoll(api.org, POLL_MS);
  const costs = usePoll(api.costs, POLL_MS);
  const backends = usePoll(api.costBackends, POLL_MS);
  const decisions = usePoll(api.decisions, POLL_MS);
  const forecast = usePoll(api.forecast, POLL_MS * 2);
  const evolution = usePoll(api.evolution, POLL_MS);
  const council = usePoll(api.council, POLL_MS);
  const [convening, setConvening] = useState(false);
  const scoreboard = usePoll(api.scoreboard, POLL_MS * 4);
  const memoryReads = usePoll(api.memoryReads, 5000);

  // events: incremental fetch by seq, newest first
  const [events, setEvents] = useState<BusEvent[]>();
  const [evError, setEvError] = useState<string | null>(null);
  const lastSeq = useRef(0);
  const inflight = useRef(false);
  const pullEvents = useCallback(async () => {
    if (inflight.current) return;
    inflight.current = true;
    try {
      const fresh: BusEvent[] = [];
      for (let i = 0; i < 20; i++) {
        const batch = await api.events(lastSeq.current);
        if (batch.length) lastSeq.current = Math.max(lastSeq.current, ...batch.map((e) => e.seq));
        fresh.push(...batch);
        if (batch.length < 500) break;
      }
      setEvError(null);
      setEvents((prev) => {
        if (prev && fresh.length === 0) return prev;
        const seen = new Set((prev ?? []).map((e) => e.seq));
        const add = fresh.filter((e) => !seen.has(e.seq)).sort((a, b) => b.seq - a.seq);
        return [...add, ...(prev ?? [])].slice(0, 20000);
      });
    } catch (e) { setEvError(e instanceof Error ? e.message : String(e)); }
    finally { inflight.current = false; }
  }, []);
  useEffect(() => {
    void pullEvents();
    const t = setInterval(() => { if (!document.hidden) void pullEvents(); }, POLL_MS);
    return () => clearInterval(t);
  }, [pullEvents]);

  const [toasts, setToasts] = useState<Toast[]>([]);
  const toastId = useRef(0);
  const toast = useCallback((msg: string, kind: Toast["kind"] = "ok") => {
    const id = ++toastId.current;
    setToasts((t) => [...t, { id, msg, kind }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), kind === "err" ? 7000 : 5000);
  }, []);
  const dismiss = (id: number) => setToasts((t) => t.filter((x) => x.id !== id));

  // ---- timeline replay (null seq = live, follow newest)
  const [replaySeq, setReplaySeq] = useState<number | null>(() => {
    const v = Number(new URLSearchParams(location.search).get("replay"));
    return v > 0 ? v : null;
  });
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState<1 | 4>(1);
  const [story, setStory] = useState<StoryState | null>(null);
  const eventsAsc = useMemo(() => [...(events ?? [])].sort((a, b) => a.seq - b.seq), [events]);
  const eventsRef = useRef<BusEvent[]>([]);
  eventsRef.current = eventsAsc;

  const [selected, setSelected] = useState<string | null>(null);
  const [detailKey, setDetailKey] = useState(0);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [busyAction, setBusyAction] = useState<"seed" | "reconcile" | null>(null);
  const [dialAsk, setDialAsk] = useState<{ cell: Cell; cap: string; level: DialName } | null>(null);
  const [rejectAsk, setRejectAsk] = useState<string | null>(null);
  const [evoSel, setEvoSel] = useState<string | null>(null);
  const [orgEvoId, setOrgEvoId] = useState<string | null>(null);
  const [orgCellId, setOrgCellId] = useState<string | null>(null);
  const [revertAsk, setRevertAsk] = useState<string | null>(null);
  const [evoBusy, setEvoBusy] = useState(false);
  const [evoRejectAsk, setEvoRejectAsk] = useState<string | null>(null);
  const [backtesting, setBacktesting] = useState(false);

  const refreshAll = useCallback(() => {
    org.reload();
    costs.reload();
    decisions.reload();
    evolution.reload();
    scoreboard.reload();
    council.reload();
    memoryReads.reload();
    void pullEvents();
    setDetailKey((k) => k + 1);
  }, [org, costs, decisions, evolution, scoreboard, council, memoryReads, pullEvents]);

  const run = async (label: string, fn: () => Promise<string | void>) => {
    try { const msg = await fn(); toast(msg || label); } catch (e) { toast(`${label} failed: ${e instanceof Error ? e.message : e}`, "err"); }
    refreshAll();
  };

  const onApprove = async (id: string) => { setBusyId(id); await run("Approved", async () => { await api.approve(id); }); setBusyId(null); };
  const onRejectWithReason = async (id: string, reason: string) => {
    setBusyId(id);
    await run("Held off", async () => { await api.reject(id, reason); });
    setBusyId(null);
  };
  const doReject = async (reason: string) => {
    const id = rejectAsk!;
    setRejectAsk(null); setBusyId(id);
    await run("Rejected", async () => { await api.reject(id, reason); });
    setBusyId(null);
  };
  const doDial = async (reason: string) => {
    const a = dialAsk!;
    setDialAsk(null);
    await run(`${a.cap} → ${a.level.toLowerCase()}`, async () => { await api.dial(a.cell.id, a.cap, a.level, reason); });
  };
  const onApproveEvo = async (id: string) => { setEvoBusy(true); await run("Approved", async () => { await api.approveEvolution(id); return "Restructure approved and applied"; }); setEvoBusy(false); };
  const doRejectEvo = async (reason: string) => {
    const id = evoRejectAsk!;
    setEvoRejectAsk(null); setEvoBusy(true);
    await run("Rejected", async () => { await api.rejectEvolution(id, reason); return "Restructure rejected"; });
    setEvoBusy(false);
  };
  const doRevertEvo = async (reason: string) => {
    const id = revertAsk!;
    setRevertAsk(null); setEvoBusy(true);
    await run("Reverted", async () => { await api.revertEvolution(id, reason); return "Split reverted: the specialists merged back"; });
    setEvoBusy(false);
  };
  const convene = async (outlet: string, item: string, pct: number) => {
    setConvening(true);
    await run("Council", async () => {
      const r = await api.convene({ outlet_id: outlet, item, price_delta_pct: pct });
      return r.session ? "Council resolved: decision is pending your approval" : "Council convened";
    });
    setConvening(false);
  };
  const backtest = async () => {
    setBacktesting(true);
    await run("Backtest", async () => {
      const r = await api.backtest(14);
      const n = r.run?.n_scored, fresh = r.run?.n_new;
      return `Backtest done${typeof n === "number" ? `: ${n} days scored${typeof fresh === "number" ? `, ${fresh} new` : ""}` : ""}`;
    });
    setBacktesting(false);
  };
  const seed = async () => { setBusyAction("seed"); await run("Seeded", async () => { const r = await api.seedWeek(); return `Loaded synthetic week (${r.ingested} items)`; }); setBusyAction(null); };
  const reconcile = async () => {
    setBusyAction("reconcile");
    await run("Reconciled", async () => { const r = await api.reconcile(); return `Weekly reconciliation done: ${r.length} decisions`; });
    setBusyAction(null);
  };

  const cells = org.data?.cells ?? [];
  const liveCells = cells;
  const replaying = replaySeq !== null;
  const viewCells = useMemo(() => (replaying ? cellsAt(liveCells, eventsAsc, replaySeq) : liveCells), [replaying, liveCells, eventsAsc, replaySeq]);
  const viewOrg = useMemo(() => (org.data && replaying ? { ...org.data, cells: viewCells } : org.data), [org.data, replaying, viewCells]);
  const propSeq = useMemo(() => proposedSeq(eventsAsc), [eventsAsc]);
  const dimIds = useMemo(() => {
    if (!replaying) return undefined;
    const s = new Set<string>();
    for (const d of decisions.data ?? []) { const q = propSeq.get(d.id); if (q !== undefined && q > replaySeq) s.add(d.id); }
    return s;
  }, [replaying, decisions.data, propSeq, replaySeq]);
  const curEvent = replaying ? eventsAsc.filter((e) => e.seq <= replaySeq).pop() : undefined;
  const hl = useMemo(() => {
    const s = new Set<string>();
    if (curEvent && (isEvoEvent(curEvent) || curEvent.type === "control.changed")) {
      const p = evoRecord(curEvent) as { result_cell_ids?: string[]; subject_cell_ids?: string[] };
      [...(p.result_cell_ids ?? []), ...(p.subject_cell_ids ?? [])].forEach((id) => s.add(id));
      if (curEvent.type === "control.changed" && curEvent.source_cell_id) s.add(curEvent.source_cell_id);
    }
    return s;
  }, [curEvent]);
  const timelineEvents = replaying && events ? events.filter((e) => e.seq <= replaySeq) : events;
  const nameOf = useCallback((id: string | null) => (id ? liveCells.find((c) => c.id === id)?.name ?? id : "—"), [liveCells]);

  const runStory = async () => {
    if (story) return;
    setStory({ phase: "running" }); setPlaying(false);
    try {
      const r = await api.story();
      refreshAll(); await pullEvents();
      setStory({ phase: "done", steps: r.steps, shown: 0 });
    } catch (e) {
      const notYet = e instanceof ApiError && (e.status === 404 || e.status === 405);
      setStory(null);
      toast(notYet ? "The story endpoint isn't available on this backend yet (404). Try again once it ships." : `Story failed: ${e instanceof Error ? e.message : e}`, "err");
    }
  };
  const startReplay = useCallback(() => {
    const first = eventsRef.current[0];
    setStory(null);
    if (first) { setReplaySeq(first.seq); setReplayOpen(true); setPlaying(true); }
  }, []);
  useEffect(() => {
    if (!story || story.phase !== "done") return;
    if (story.shown >= story.steps.length) { const t = setTimeout(startReplay, 900); return () => clearTimeout(t); }
    const t = setTimeout(() => setStory({ ...story, shown: story.shown + 1 }), 320);
    return () => clearTimeout(t);
  }, [story, startReplay]);

  const lines = org.data?.human_touch_lines ?? [];
  const live = forecast.data ?? (USE_MOCK ? MOCK_FORECAST : null);
  const offline = Boolean(org.error && !org.data);
  const isFood = !org.data || org.data.company.id === "co_dum_pukht_demo";
  const outletSummary = useMemo(() => deriveOutlets(org.data?.partitions), [org.data?.partitions]);

  const actionButtons = (onDone?: () => void) => (
    <>
      <button
        type="button"
        className="btn btn-ghost"
        onClick={() => { setReplayOpen((o) => !o); onDone?.(); }}
      >
        Replay
      </button>
      <button
        type="button"
        className="btn btn-ghost"
        disabled={busyAction !== null}
        onClick={() => { void seed(); onDone?.(); }}
      >
        {busyAction === "seed" ? "Loading…" : "Load synthetic week"}
      </button>
      <button
        type="button"
        className="btn"
        disabled={!!story}
        onClick={() => { void runStory(); onDone?.(); }}
        title="Seed the synthetic week, reconcile, split, council… then replay it"
      >
        Run the story
      </button>
      <button
        type="button"
        className="btn btn-primary"
        disabled={busyAction !== null}
        onClick={() => { void reconcile(); onDone?.(); }}
      >
        {busyAction === "reconcile" ? "Running…" : "Run weekly reconciliation"}
      </button>
    </>
  );

  if (view === "story") {
    return (
      <>
        <StoryView
          org={org.data}
          orgError={org.error}
          decisions={decisions.data}
          evolution={evolution.data}
          memoryReads={memoryReads.data}
          scoreboard={scoreboard.data}
          busyId={busyId}
          onApprove={onApprove}
          onReject={onRejectWithReason}
          onOpenHood={() => setView("hood")}
          onRetry={refreshAll}
        />
        <Toasts toasts={toasts} dismiss={dismiss} />
      </>
    );
  }

  const tabGuide = TAB_GUIDE[tab];

  return (
    <div className="app">
      <header className="top">
        <div className="top-in">
          <div className="brand">
            <Mark size={20} />
            <span className="wordmark">mycelium</span>
            <span className="top-sep" aria-hidden />
            <span className="company-name">{org.data?.company.name ?? "Loading…"}</span>
            {outletSummary && <span className="company-outlets">{outletSummary}</span>}
          </div>
          <span className="top-spacer" />
          <div className="top-right">
            <button
              type="button"
              className="btn btn-ghost btn-sm back-story-btn"
              onClick={() => setView("story")}
            >
              ← Story
            </button>
            <span className="simtime" title="Simulated company clock">
              sim {fmtSimHeader(org.data?.sim_time)}
            </span>
            <span className="live-ind">
              <Dot tone={offline ? "redline" : replaying ? "memory" : "accent"} />
              <span>{offline ? "offline" : replaying ? "replay" : "running"}</span>
            </span>
            <CostMeter costs={costs.data} cells={cells} backends={backends.data} />
            {(!org.data || org.data.company.synthetic) && (
              <Tag title="All data in this demo is generated">SYNTHETIC DATA</Tag>
            )}
          </div>
        </div>
      </header>

      <nav className="tabbar" aria-label="Primary">
        <div className="tabbar-in">
          <Tabs items={TABS} value={tab} onChange={setTab} label="Dashboard views" />
          <div className="tabbar-actions">{actionButtons()}</div>
          <div className="tabbar-menu-wrap">
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              aria-expanded={menuOpen}
              aria-label="Actions"
              onClick={() => setMenuOpen((o) => !o)}
            >
              ⋯
            </button>
            {menuOpen && (
              <div className="tabbar-menu-pop">
                {actionButtons(() => setMenuOpen(false))}
              </div>
            )}
          </div>
        </div>
      </nav>

      {offline && (
        <div className="banner" role="alert">
          <div className="banner-in">
            <span className="banner-msg">
              <Dot tone="redline" />
              <span>Can't reach the API ({org.error}). Is it running on 127.0.0.1:8765? Retrying…</span>
            </span>
            <button type="button" className="btn btn-ghost btn-sm" onClick={refreshAll}>Retry</button>
          </div>
        </div>
      )}

      {(replaying || replayOpen) && (
        <ReplayBar
          events={eventsAsc}
          seq={replaySeq}
          setSeq={setReplaySeq}
          playing={playing}
          setPlaying={setPlaying}
          speed={speed}
          setSpeed={setSpeed}
          name={nameOf}
          open={replayOpen}
          onClose={() => setReplayOpen(false)}
        />
      )}

      <main className="page">
        <div className="hood-intro">
          <h1 className="hood-intro-title">
            {tabGuide.title} <span className="hood-intro-term">({tabGuide.term})</span>
          </h1>
          <p className="hood-intro-sub">{tabGuide.what}</p>
        </div>
        {tab === "decisions" && (
          <>
            <KpiStrip
              decisions={decisions.data}
              memoryReads={memoryReads.data}
              costs={costs.data}
              forecast={live}
              scoreboard={scoreboard.data}
            />
            <Timeline
              replaySeq={replaySeq}
              events={timelineEvents}
              cells={cells}
              error={evError}
              onOpenDecision={setSelected}
              onOpenEvolution={setEvoSel}
            />
            <div className="grid">
              <div className="col-main">
                <Ledger
                  decisions={decisions.data}
                  error={decisions.error}
                  org={viewOrg}
                  cells={cells}
                  lines={lines}
                  selected={selected}
                  busyId={busyId}
                  dimIds={dimIds}
                  filter={ledgerFilter}
                  onFilterChange={setLedgerFilter}
                  onSelect={setSelected}
                  onApprove={(id) => void onApprove(id)}
                  onReject={setRejectAsk}
                />
              </div>
              <div className="col-side">
                <AutonomyPanel
                  org={viewOrg}
                  error={org.error}
                  pendingCount={(decisions.data ?? []).filter((d) => d.approval_status === "pending").length}
                  onDial={(cell, cap, level) => setDialAsk({ cell, cap, level })}
                  onReviewWaiting={() => {
                    const first = (decisions.data ?? []).find((d) => d.approval_status === "pending");
                    if (first) setSelected(first.id);
                    else setLedgerFilter("pending");
                  }}
                  onHistory={() => setLedgerFilter("all")}
                />
              </div>
            </div>
          </>
        )}

        {tab === "org" && (() => {
          const evoList = evolution.data ?? [];
          const activeEvo = evoList.find((r) => r.id === orgEvoId) ?? evoList[0];
          const selCell = orgCellId ? viewCells.find((c) => c.id === orgCellId) : undefined;
          return (
            <div className="grid">
              <div className="col-main">
                <OrgGraph
                  hl={hl}
                  replayLabel={replaying ? `REPLAY #${replaySeq}` : undefined}
                  org={viewOrg}
                  error={org.error}
                  decisions={decisions.data}
                  evolution={evolution.data}
                  memoryReads={memoryReads.data}
                  selectedEvo={activeEvo}
                  selectedCellId={orgCellId}
                  onSelectCell={(cid) => setOrgCellId((cur) => (cur === cid ? null : cid))}
                  onOpenEvolution={(id) => { setOrgCellId(null); setOrgEvoId(id); }}
                />
                {evoList.length > 0 && (
                  <Card title="Evolution" sub={`${evoList.length} record${evoList.length === 1 ? "" : "s"}`} flush>
                    <ul className="evo-list">
                      {evoList.map((r) => (
                        <li key={r.id}>
                          <button
                            type="button"
                            className={`evo-list-row ${activeEvo?.id === r.id && !selCell ? "sel" : ""}`}
                            onClick={() => { setOrgCellId(null); setOrgEvoId(r.id); }}
                          >
                            <span className="evo-list-l">
                              <Dot tone={r.status === "proposed" ? "wait" : r.status === "applied" ? "memory" : "idle"} />
                              <span className="cell-name">{evoLabel(r.kind)}</span>
                              <span className="mono-sm dim">{r.rule_id}</span>
                              <span className="sub">
                                {r.subject_cell_ids.map(nameOf).join(", ")} → {r.result_cell_ids.map(nameOf).join(", ") || "—"}
                              </span>
                            </span>
                            <span className="mono-sm dim">{r.status}</span>
                          </button>
                        </li>
                      ))}
                    </ul>
                  </Card>
                )}
              </div>
              <div className="col-side">
                {selCell ? (
                  <Card
                    title={selCell.name}
                    sub={<span className="mono-sm">{selCell.partition_id}</span>}
                    flush
                    right={
                      <button type="button" className="btn btn-ghost btn-sm" onClick={() => setOrgCellId(null)}>
                        Back
                      </button>
                    }
                  >
                    <ul className="auto-list">
                      {selCell.capabilities.map((cap) => {
                        const lock = findLockLine(cap, lines);
                        return (
                          <li key={cap} className="auto-row">
                            <div className="auto-info">
                              <span className="auto-cap">{cap}</span>
                              <span className="auto-meta">
                                {selCell.role.replace("_", " ")}
                                {lock && <> · <span className="t-redline">human only</span></>}
                              </span>
                            </div>
                            <Dial
                              level={selCell.autonomy[cap] ?? 0}
                              locked={Boolean(lock)}
                              lockReason={lock?.description}
                              onPick={(l) => setDialAsk({ cell: selCell, cap, level: l })}
                            />
                          </li>
                        );
                      })}
                    </ul>
                  </Card>
                ) : activeEvo ? (
                  <EvolutionBody
                    inline
                    rec={activeEvo}
                    cells={cells}
                    decisions={decisions.data}
                    busy={evoBusy}
                    onApprove={(id) => void onApproveEvo(id)}
                    onReject={setEvoRejectAsk}
                    onRevert={setRevertAsk}
                    onOpenDecision={setSelected}
                  />
                ) : (
                  <Card title="Org structure" sub="select a cell to adjust its dials">
                    <Empty>No evolution records yet. Click any cell in the graph to inspect its dials.</Empty>
                  </Card>
                )}
              </div>
            </div>
          );
        })()}

        {tab === "memory" && (
          <div className="stack">
            <MemoryTraces
              data={memoryReads.data}
              error={memoryReads.error}
              cells={cells}
              decisions={decisions.data}
              onOpenDecision={setSelected}
            />
            <FissionGate />
          </div>
        )}

        {tab === "forecast" && (
          <div className="stack">
            {isFood && (
              <div className="grid-6-6">
                {live && <ForecastCard forecast={live} mock={!forecast.data} onOpen={setSelected} />}
                <RouterCard org={org.data} />
              </div>
            )}
            <ScoreboardCard
              data={scoreboard.data}
              error={scoreboard.error}
              running={backtesting}
              onRun={() => void backtest()}
            />
            {isFood && <WhatIfCard org={org.data} />}
          </div>
        )}

        {tab === "council" && (
          isFood ? (
            <CouncilCard
              sessions={council.data}
              error={council.error}
              cells={cells}
              busy={convening}
              onConvene={(o, i, p) => void convene(o, i, p)}
              onOpenDecision={setSelected}
              partitions={(org.data?.partitions ?? [])
                .filter((p) => p.kind === "branch" && p.id.startsWith("branch:hyd-"))
                .map((p) => p.id.slice(7))}
            />
          ) : (
            <Card title="Council">
              <Empty>Council is only active for food-business demo seeds.</Empty>
            </Card>
          )
        )}
      </main>

      {evoSel && (
        <EvolutionPanel
          rec={evolution.data?.find((r) => r.id === evoSel)}
          cells={cells}
          decisions={decisions.data}
          busy={evoBusy}
          blocked={!!selected || !!revertAsk || !!evoRejectAsk}
          onClose={() => setEvoSel(null)}
          onApprove={(id) => void onApproveEvo(id)}
          onReject={setEvoRejectAsk}
          onRevert={setRevertAsk}
          onOpenDecision={setSelected}
        />
      )}
      {selected && (
        <DetailPanel
          id={selected}
          org={viewOrg}
          cells={cells}
          lines={lines}
          nameOf={nameOf}
          refreshKey={detailKey}
          busy={busyId === selected}
          onClose={() => setSelected(null)}
          onApprove={(id) => void onApprove(id)}
          onReject={setRejectAsk}
        />
      )}
      {dialAsk && (
        <ReasonDialog
          title={`Set ${dialAsk.cap} to ${dialAsk.level.toLowerCase()}`}
          confirmLabel="Set dial"
          onCancel={() => setDialAsk(null)}
          onConfirm={doDial}
          body={
            <p>
              <b>{dialAsk.cell.name}</b> goes from{" "}
              <b>{["suggest", "approve", "auto"][dialAsk.cell.autonomy[dialAsk.cap] ?? 0]}</b> to{" "}
              <b>{dialAsk.level.toLowerCase()}</b>.
            </p>
          }
        />
      )}
      {revertAsk && (
        <ReasonDialog
          title="Revert this split"
          tone="danger"
          confirmLabel="Revert"
          onCancel={() => setRevertAsk(null)}
          onConfirm={doRevertEvo}
          body={<p>The specialists merge back into their parent. This is logged as its own record. <code>{revertAsk}</code></p>}
        />
      )}
      {evoRejectAsk && (
        <ReasonDialog
          title="Reject this restructure"
          tone="danger"
          confirmLabel="Reject"
          optional
          onCancel={() => setEvoRejectAsk(null)}
          onConfirm={doRejectEvo}
          body={<p>Nothing changes in the org. <code>{evoRejectAsk}</code></p>}
        />
      )}
      {rejectAsk && (
        <ReasonDialog
          title="Reject this decision"
          tone="danger"
          confirmLabel="Reject"
          onCancel={() => setRejectAsk(null)}
          onConfirm={doReject}
          body={<p><code>{rejectAsk}</code></p>}
        />
      )}
      {story && <StoryModal state={story} onClose={startReplay} />}
      <Toasts toasts={toasts} dismiss={dismiss} />
    </div>
  );
}
