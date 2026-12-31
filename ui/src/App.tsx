import { helperName, plainText, placeName, ruleShown } from "./plain";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { cleanShopName } from "./story/storyData";
import { capName } from "./capNames";
import { Doing } from "./Doing";
import { api, ApiError, MOCK_FORECAST, setBusiness, setCustomCompany, type DashboardBundle } from "./api";
import { appendCustomAction, clearCustom, decodeSpecHash, encodeSpecHash, loadCustom, saveCustom, updateCustomMeta, type SeenCheckpoint } from "./customStore";
import type { BusEvent, Cell, CostSummary, DecisionRecord, DialName, EvolutionRecord, MemoryReads, OrgData, Partition, Scoreboard } from "./types";
import { usePoll } from "./usePoll";
import { Card, Dial, Dot, Empty, JudgeDetails, ReasonDialog, Tabs, Toasts, DIAL_WORD, type TabItem, type Toast } from "./ui";
import { KpiStrip } from "./KpiStrip";
import { OrgGraph } from "./OrgGraph";
import { MemoryTraces } from "./MemoryTraces";
import { Ledger, subjectOf, detailLine, type LedgerFilter } from "./Ledger";
import { fmtInr, fmtMoney } from "./format";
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
const CUSTOM_POLL_MS = 8000;
const USE_MOCK = new URLSearchParams(location.search).has("mock");

type ViewMode = "story" | "hood";
type TabId = "decisions" | "org" | "memory" | "forecast" | "council";
const TABS: readonly TabItem<TabId>[] = [
  { value: "decisions", label: <span title="ledger">Decisions</span> },
  { value: "org", label: <span title="org structure">Team</span> },
  { value: "memory", label: <span title="memory">Shared notes</span> },
  { value: "forecast", label: <span title="forecast / World Engine">Forecast check</span> },
  { value: "council", label: <span title="council">Team reviews</span> },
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
    what: "Who is on the team, how much each helper may do alone, and when a busy helper split into two.",
  },
  memory: {
    title: "Shared notes",
    term: "memory",
    what: "Which helpers read notes written by another helper, so nobody misses what a teammate already caught.",
  },
  forecast: {
    title: "Forecast check",
    term: "forecast / World Engine",
    what: "How many portions the kitchen planner expects tomorrow, and whether its forecasts beat a simple rule of thumb.",
  },
  council: {
    title: "Team reviews",
    term: "council",
    what: "Big calls like menu price changes, where several helpers weigh in before a draft reaches you.",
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
  if (v === "hood" || v === "details") return "hood";
  return "hood";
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

const INITIAL_PARAMS = new URLSearchParams(location.search);
const CUSTOM_ID = INITIAL_PARAMS.get("c") ?? "";
const BIZ_ID = !CUSTOM_ID ? (INITIAL_PARAMS.get("b") ?? "") : "";
if (CUSTOM_ID) {
  setCustomCompany(CUSTOM_ID);
  if (!loadCustom(CUSTOM_ID)) {
    const fromHash = decodeSpecHash(location.hash);
    if (fromHash) saveCustom({ id: CUSTOM_ID, blueprint: fromHash, actions: [], savedAt: new Date().toISOString() });
  }
} else if (BIZ_ID) {
  setBusiness(BIZ_ID);
}

export default function App() {
  const [view, setViewState] = useState<ViewMode>(readInitialView);
  const [tab, setTabState] = useState<TabId>(readInitialTab);

  const setView = useCallback((next: ViewMode) => {
    setViewState(next);
    const params = new URLSearchParams(location.search);
    params.set("view", next === "hood" ? "details" : next);
    if (next === "story") params.delete("tab");
    const qs = params.toString();
    history.replaceState(null, "", qs ? `?${qs}` : location.pathname);
    window.scrollTo({ top: 0 });
  }, []);

  const setTab = useCallback((next: TabId) => {
    setTabState(next);
    setViewState("hood");
    const params = new URLSearchParams(location.search);
    params.set("view", "details");
    if (next === "decisions") params.delete("tab");
    else params.set("tab", next);
    const qs = params.toString();
    history.replaceState(null, "", qs ? `?${qs}` : location.pathname);
  }, []);

  const [showAllNeeds, setShowAllNeeds] = useState(false);
  const [replayOpen, setReplayOpen] = useState(false);
  const [ledgerFilter, setLedgerFilter] = useState<LedgerFilter>("all");

  const noForecast = useCallback(async () => null, []);
  const noScoreboard = useCallback(async (): Promise<Scoreboard | undefined> => undefined, []);
  const noList = useCallback(async () => [], []);
  const noUndef = useCallback(async () => undefined, []);

  // Custom companies poll ONE combined /api/dashboard endpoint every 8s (paused when tab is hidden),
  // instead of 6 separate 3s pollers that fan out across Vercel serverless instances.
  const [bundle, setBundle] = useState<DashboardBundle | null>(null);
  const [bundleErr, setBundleErr] = useState<string | null>(null);
  const bundleInflight = useRef(false);
  const pullBundle = useCallback(async () => {
    if (!CUSTOM_ID || bundleInflight.current) return;
    bundleInflight.current = true;
    try {
      const b = await api.dashboard(0);
      setBundle(b);
      setBundleErr(null);
    } catch (e) {
      setBundleErr(e instanceof Error ? e.message : String(e));
    } finally {
      bundleInflight.current = false;
    }
  }, []);

  useEffect(() => {
    if (!CUSTOM_ID) return;
    void pullBundle();
    const t = setInterval(() => { if (!document.hidden) void pullBundle(); }, CUSTOM_POLL_MS);
    const onVis = () => { if (!document.hidden) void pullBundle(); };
    document.addEventListener("visibilitychange", onVis);
    return () => { clearInterval(t); document.removeEventListener("visibilitychange", onVis); };
  }, [pullBundle]);

  const pollOrg = usePoll(CUSTOM_ID ? (noUndef as () => Promise<OrgData | undefined>) : api.org, POLL_MS);
  const pollCosts = usePoll(CUSTOM_ID ? (noUndef as () => Promise<CostSummary | undefined>) : api.costs, POLL_MS);
  const pollDecisions = usePoll(CUSTOM_ID ? (noUndef as () => Promise<DecisionRecord[] | undefined>) : api.decisions, POLL_MS);
  const forecast = usePoll(CUSTOM_ID ? noForecast : api.forecast, POLL_MS * 2);
  const pollEvolution = usePoll(CUSTOM_ID ? (noUndef as () => Promise<EvolutionRecord[] | undefined>) : api.evolution, POLL_MS);
  const council = usePoll(CUSTOM_ID ? noList : api.council, POLL_MS);
  const [convening, setConvening] = useState(false);
  const scoreboard = usePoll(CUSTOM_ID ? noScoreboard : api.scoreboard, POLL_MS * 4);
  const pollMemoryReads = usePoll(CUSTOM_ID ? (noUndef as () => Promise<MemoryReads | undefined>) : api.memoryReads, 5000);

  const org = CUSTOM_ID ? { data: bundle?.org, error: bundleErr, reload: pullBundle } : pollOrg;
  const costs = CUSTOM_ID ? { data: bundle?.costs, error: bundleErr, reload: pullBundle } : pollCosts;
  const decisions = CUSTOM_ID ? { data: bundle?.decisions, error: bundleErr, reload: pullBundle } : pollDecisions;
  const evolution = CUSTOM_ID ? { data: bundle?.evolution, error: bundleErr, reload: pullBundle } : pollEvolution;
  const memoryReads = CUSTOM_ID ? { data: bundle?.memory_reads, error: bundleErr, reload: pullBundle } : pollMemoryReads;

  // events: incremental fetch by seq (default demo) or directly from the combined dashboard bundle (custom company)
  const [rawEvents, setEvents] = useState<BusEvent[]>();
  const [rawEvError, setEvError] = useState<string | null>(null);
  const lastSeq = useRef(0);
  const inflight = useRef(false);
  const pullEvents = useCallback(async () => {
    if (CUSTOM_ID || inflight.current) return;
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
    if (CUSTOM_ID) return;
    void pullEvents();
    const t = setInterval(() => { if (!document.hidden) void pullEvents(); }, POLL_MS);
    return () => clearInterval(t);
  }, [pullEvents]);
  const events = useMemo(
    () => (CUSTOM_ID ? (bundle ? [...bundle.events].sort((a, b) => b.seq - a.seq) : undefined) : rawEvents),
    [bundle, rawEvents],
  );
  const evError = CUSTOM_ID ? bundleErr : rawEvError;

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
  const [simulatingWeek, setSimulatingWeek] = useState(false);
  const [pauseAsk, setPauseAsk] = useState<Cell | null>(null);
  const [cellBusy, setCellBusy] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [brief] = useState(() => CUSTOM_ID ? loadCustom(CUSTOM_ID)?.blueprint : undefined);
  const [seenBase, setSeenBase] = useState<SeenCheckpoint | null>(() => (CUSTOM_ID ? loadCustom(CUSTOM_ID)?.lastSeen ?? null : null));

  const refreshAll = useCallback(() => {
    if (CUSTOM_ID) {
      void pullBundle();
      setDetailKey((k) => k + 1);
      return;
    }
    pollOrg.reload();
    pollCosts.reload();
    pollDecisions.reload();
    pollEvolution.reload();
    scoreboard.reload();
    council.reload();
    pollMemoryReads.reload();
    void pullEvents();
    setDetailKey((k) => k + 1);
  }, [pullBundle, pollOrg, pollCosts, pollDecisions, pollEvolution, scoreboard, council, pollMemoryReads, pullEvents]);

  const run = async (label: string, fn: () => Promise<string | void>) => {
    try { const msg = await fn(); toast(msg || label); } catch (e) { toast(`${label} failed: ${e instanceof Error ? e.message : e}`, "err"); }
    refreshAll();
  };

  const onApprove = async (id: string) => {
    setBusyId(id);
    const rec = (decisions.data ?? []).find((d) => d.id === id);
    await run("Approved", async () => {
      await api.approve(id);
      if (CUSTOM_ID) appendCustomAction(CUSTOM_ID, { kind: "approve", target_id: id, cell_id: rec?.cell_id, decision_type: rec?.decision_type, capability: rec?.capability });
    });
    setBusyId(null);
  };
  const onRejectWithReason = async (id: string, reason: string) => {
    setBusyId(id);
    const rec = (decisions.data ?? []).find((d) => d.id === id);
    await run("Held off", async () => {
      await api.reject(id, reason);
      if (CUSTOM_ID) appendCustomAction(CUSTOM_ID, { kind: "reject", target_id: id, cell_id: rec?.cell_id, decision_type: rec?.decision_type, capability: rec?.capability, reason });
    });
    setBusyId(null);
  };
  const doReject = async (reason: string) => {
    const id = rejectAsk!;
    const rec = (decisions.data ?? []).find((d) => d.id === id);
    setRejectAsk(null); setBusyId(id);
    await run("Rejected", async () => {
      await api.reject(id, reason);
      if (CUSTOM_ID) appendCustomAction(CUSTOM_ID, { kind: "reject", target_id: id, cell_id: rec?.cell_id, decision_type: rec?.decision_type, capability: rec?.capability, reason });
    });
    setBusyId(null);
  };
  const doDial = async (reason: string) => {
    const a = dialAsk!;
    setDialAsk(null);
    await run(`${capName(a.cap)} → ${DIAL_WORD[a.level].toLowerCase()}`, async () => {
      await api.dial(a.cell.id, a.cap, a.level, reason);
      if (CUSTOM_ID) appendCustomAction(CUSTOM_ID, { kind: "dial", target_id: a.cell.id, cell_id: a.cell.id, capability: a.cap, level: a.level, reason });
    });
  };
  const onApproveEvo = async (id: string) => {
    setEvoBusy(true);
    await run("Approved", async () => {
      await api.approveEvolution(id);
      if (CUSTOM_ID) appendCustomAction(CUSTOM_ID, { kind: "approve_evo", target_id: id });
      return "Team change approved and applied";
    });
    setEvoBusy(false);
  };
  const doRejectEvo = async (reason: string) => {
    const id = evoRejectAsk!;
    setEvoRejectAsk(null); setEvoBusy(true);
    await run("Rejected", async () => {
      await api.rejectEvolution(id, reason);
      if (CUSTOM_ID) appendCustomAction(CUSTOM_ID, { kind: "reject_evo", target_id: id, reason });
      return "Team change rejected";
    });
    setEvoBusy(false);
  };
  const doRevertEvo = async (reason: string) => {
    const id = revertAsk!;
    const rec = (evolution.data ?? []).find((r) => r.id === id);
    setRevertAsk(null); setEvoBusy(true);
    await run("Reverted", async () => {
      await api.revertEvolution(id, reason);
      if (CUSTOM_ID) appendCustomAction(CUSTOM_ID, { kind: "revert", target_id: id, reason });
      return rec?.kind === "cell.hibernated" ? "Pause undone: helper is active again" : "Split undone: the two helpers joined back";
    });
    setEvoBusy(false);
  };
  const doPauseCell = async (reason: string) => {
    const cell = pauseAsk!;
    setPauseAsk(null); setCellBusy(cell.id);
    await run("Paused helper", async () => {
      await api.pauseCell(cell.id, reason);
      if (CUSTOM_ID) appendCustomAction(CUSTOM_ID, { kind: "pause", target_id: cell.id, cell_id: cell.id, reason });
      return `${helperName(cell.name)} paused (memories & settings kept)`;
    });
    setCellBusy(null);
  };
  const onResumeCell = async (cell: Cell) => {
    setCellBusy(cell.id);
    await run("Resumed helper", async () => {
      await api.resumeCell(cell.id);
      if (CUSTOM_ID) appendCustomAction(CUSTOM_ID, { kind: "resume", target_id: cell.id, cell_id: cell.id });
      return `${helperName(cell.name)} is active again`;
    });
    setCellBusy(null);
  };
  const runCustomSplitWeek = async () => {
    if (!CUSTOM_ID || simulatingWeek) return;
    setSimulatingWeek(true);
    await run("Simulated week", async () => {
      const r = await api.custom.simulateWeek(CUSTOM_ID);
      appendCustomAction(CUSTOM_ID, { kind: "simulate_week" });
      if (r.changed) setTab("org");
      return r.headline;
    });
    setSimulatingWeek(false);
  };
  const copyCustomLink = async () => {
    if (!CUSTOM_ID) return;
    const saved = loadCustom(CUSTOM_ID);
    const u = new URL(location.href);
    if (!saved) return;
    if (!window.confirm("Copy a template with your company name, cities, regions, helper choices and rules? The recipient will get a separate demo without documents or history.")) return;
    u.search = "?view=details&c=" + crypto.randomUUID().replaceAll("-", "");
    u.hash = encodeSpecHash(saved.blueprint);
    try {
      await navigator.clipboard.writeText(u.toString());
      toast("Template copied without documents or history");
    } catch {
      toast("Copy failed. Check clipboard permissions and try again.");
    }
  };
  const resetCustom = () => {
    if (!CUSTOM_ID) return;
    void api.custom.remove(CUSTOM_ID).catch(() => {});
    clearCustom(CUSTOM_ID);
    location.href = "?view=onboard";
  };
  const convene = async (outlet: string, item: string, pct: number) => {
    setConvening(true);
    await run("Team review", async () => {
      const r = await api.convene({ outlet_id: outlet, item, price_delta_pct: pct });
      return r.session ? "Team review done: the decision is waiting for your yes" : "Team review started";
    });
    setConvening(false);
  };
  const backtest = async () => {
    setBacktesting(true);
    await run("Forecast check", async () => {
      const r = await api.backtest(14);
      const n = r.run?.n_scored, fresh = r.run?.n_new;
      return `Forecast check done${typeof n === "number" ? `: ${n} days scored${typeof fresh === "number" ? `, ${fresh} new` : ""}` : ""}`;
    });
    setBacktesting(false);
  };
  const seed = async () => { setBusyAction("seed"); await run("Example week", async () => { const r = await api.seedWeek(); return `Loaded an example week (${r.ingested} items)`; }); setBusyAction(null); };
  const reconcile = async () => {
    setBusyAction("reconcile");
    await run("Weekly check", async () => { const r = await api.reconcile(); return `Weekly check done: ${r.length} decisions`; });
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
  const nameOf = useCallback((id: string | null) => (id ? helperName(liveCells.find((c) => c.id === id)?.name) || id : "—"), [liveCells]);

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
  const isFood = !CUSTOM_ID && (!org.data || org.data.company.id === "co_dum_pukht_demo");
  const canSimSplit = Boolean(CUSTOM_ID && cells.some((c) => c.kind === "procurement_haggler" || c.kind === "hotels_desk"));

  // Monitoring metrics + localStorage sync for custom companies
  const mon = useMemo(() => {
    const decs = decisions.data ?? [];
    const evos = evolution.data ?? [];
    const workers = cells.filter((c) => c.role !== "orchestrator");
    const activeW = workers.filter((c) => c.status === "active");
    const pausedW = workers.filter((c) => c.status === "hibernating");
    const waiting = decs.filter((d) => d.approval_status === "pending").length;
    const approved = decs.filter((d) => ["approved", "executed", "auto"].includes(d.approval_status)).length;
    const rejected = decs.filter((d) => d.approval_status === "rejected").length;
    const denied = decs.filter((d) => d.approval_status === "denied").length;
    const moneyInr = decs.reduce((acc, d) => {
      if (d.approval_status === "rejected" || d.approval_status === "denied") return acc;
      const amt = d.proposed_action.amount;
      if (!amt) return acc;
      const n = Number(amt.amount);
      if (!Number.isFinite(n)) return acc;
      const fx = amt.currency === "AED" ? 23 : amt.currency === "SAR" ? 22.5 : 1;
      return acc + n * fx;
    }, 0);
    const maxSeq = eventsAsc.length ? eventsAsc[eventsAsc.length - 1].seq : 0;
    const lastAt = eventsAsc.length ? eventsAsc[eventsAsc.length - 1].sim_time : new Date().toISOString();
    return {
      activeW, pausedW, waiting, approved, rejected, denied,
      decisionsTotal: decs.length, evosTotal: evos.length, moneyInr, maxSeq, lastAt,
    };
  }, [cells, decisions.data, evolution.data, eventsAsc]);

  useEffect(() => {
    if (!CUSTOM_ID || !org.data || !decisions.data) return;
    updateCustomMeta(CUSTOM_ID, {
      stats: {
        helpers_active: mon.activeW.length,
        helpers_paused: mon.pausedW.length,
        helper_names: mon.activeW.map((c) => c.name),
        paused_names: mon.pausedW.map((c) => c.name),
        pending: mon.waiting,
        approved: mon.approved,
        rejected: mon.rejected,
        denied: mon.denied,
        decisions_total: mon.decisionsTotal,
        money_at_stake_inr: Math.round(mon.moneyInr * 100) / 100,
        last_event_seq: mon.maxSeq,
        last_activity_at: mon.lastAt,
      },
    });
  }, [mon, org.data, decisions.data]);

  const markSeenNow = useCallback(() => {
    if (!CUSTOM_ID) return;
    const next: SeenCheckpoint = { seq: mon.maxSeq, decisions: mon.decisionsTotal, evos: mon.evosTotal, at: new Date().toISOString() };
    updateCustomMeta(CUSTOM_ID, { lastSeen: next });
    setSeenBase(next);
  }, [mon.maxSeq, mon.decisionsTotal, mon.evosTotal]);

  // Save a checkpoint when the owner leaves this company page so the next visit reports what changed since then
  const monRef = useRef(mon);
  monRef.current = mon;
  useEffect(() => {
    if (!CUSTOM_ID) return;
    const onBye = () => {
      const m = monRef.current;
      if (m.maxSeq > 0) {
        updateCustomMeta(CUSTOM_ID, {
          lastSeen: { seq: m.maxSeq, decisions: m.decisionsTotal, evos: m.evosTotal, at: new Date().toISOString() },
        });
      }
    };
    addEventListener("pagehide", onBye);
    return () => removeEventListener("pagehide", onBye);
  }, []);

  const sinceText = useMemo(() => {
    if (!CUSTOM_ID) return "";
    if (!seenBase) return "First visit to this company — everything below is from its initial run.";
    const dEv = Math.max(0, mon.maxSeq - seenBase.seq);
    const dDec = Math.max(0, mon.decisionsTotal - seenBase.decisions);
    const dEvo = Math.max(0, mon.evosTotal - seenBase.evos);
    const mins = Math.max(0, Math.floor((Date.now() - new Date(seenBase.at).getTime()) / 60_000));
    const ago = mins < 1 ? "just now" : mins < 60 ? `${mins}m ago` : `${Math.floor(mins / 60)}h ago`;
    if (dEv === 0 && dDec === 0 && dEvo === 0) return `Nothing new since you last looked (${ago}).`;
    const parts: string[] = [];
    if (dDec > 0) parts.push(`${dDec} new decision${dDec === 1 ? "" : "s"}`);
    if (dEvo > 0) parts.push(`${dEvo} team change${dEvo === 1 ? "" : "s"}`);
    if (dEv > 0 && parts.length === 0) parts.push(`${dEv} new event${dEv === 1 ? "" : "s"}`);
    return `Since you last looked (${ago}): ${parts.join(", ")}.`;
  }, [seenBase, mon.maxSeq, mon.decisionsTotal, mon.evosTotal]);
  const outletSummary = useMemo(() => deriveOutlets(org.data?.partitions), [org.data?.partitions]);

  const demoRef = useRef<HTMLDetailsElement>(null);
  const closeDemo = () => { if (demoRef.current) demoRef.current.open = false; };
  // Group by currency before comparing amounts. A proposal amount is not a saving.
  // The API lists newest first. An owner's own jobs stay in the order they were set up.
  const pendingList = (CUSTOM_ID ? [...(decisions.data ?? [])].reverse() : decisions.data ?? []).filter((d) => d.approval_status === "pending")
    .sort((a, b) => {
      const left = a.proposed_action.amount, right = b.proposed_action.amount;
      const byDeadline = String(a.proposed_action.params?.due || "9999-99-99")
        .localeCompare(String(b.proposed_action.params?.due || "9999-99-99"));
      return byDeadline || Number(b.decision_type === "payout.dispute") - Number(a.decision_type === "payout.dispute")
        || Number(!!right) - Number(!!left)
        || (left?.currency ?? "").localeCompare(right?.currency ?? "")
        || Number(right?.amount ?? 0) - Number(left?.amount ?? 0)
        || a.created_at.localeCompare(b.created_at);
    });
  // A company made only of the owner's own jobs has no dials to set and nothing done alone yet.
  const ownJobsOnly = !!CUSTOM_ID && cells.every((c) => c.role === "orchestrator" || c.kind === "work_queue");
  const nothingDecided = !(decisions.data ?? []).some((d) => d.approval_status !== "pending");
  const reviewWaiting = () => {
    const first = pendingList[0];
    if (first) setSelected(first.id);
  };

  const ledger = (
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
          <a className="brand" href="./" title="Back to the front page">
            <svg width="30" height="30" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 21L6 21A3 3 0 0 0 9 18A3 3 0 0 0 6 15A3 3 0 0 1 3 12L3 6A3 3 0 0 1 6 3A3 3 0 0 1 9 6A3 3 0 0 0 12 9A3 3 0 0 0 15 6A3 3 0 0 1 18 3A3 3 0 0 1 21 6L21 12A3 3 0 0 1 18 15A3 3 0 0 0 15 18A3 3 0 0 0 18 21L21 21" fill="none" stroke="currentColor" strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round" /><circle cx="3" cy="21" r="3" fill="#D9290F" /></svg>
            <span className="wordmark">mycelium</span>
          </a>
          <Tabs items={CUSTOM_ID ? TABS.slice(0, 3) : TABS} value={tab} onChange={setTab} label="Dashboard views" className="top-tabs" />
          <span className="top-spacer" />
          <div className="top-right">
            <details className="demo-menu" ref={demoRef}>
              <summary className="btn btn-ghost btn-sm" title="Buttons for showing the demo">Demo controls</summary>
              <div className="demo-pop" role="group" aria-label="Demo controls">
                <button type="button" className="btn btn-ghost" onClick={() => { setReplayOpen((o) => !o); closeDemo(); }}>
                  Replay what happened
                </button>
                {!CUSTOM_ID && (
                  <>
                    <button type="button" className="btn btn-ghost" disabled={busyAction !== null} onClick={() => { void seed(); closeDemo(); }}>
                      {busyAction === "seed" ? "Loading…" : "Load an example week"}
                    </button>
                    <button
                      type="button"
                      className="btn btn-ghost"
                      disabled={!!story}
                      onClick={() => { void runStory(); closeDemo(); }}
                      title="Load an example week, run the weekly check, split a helper, hold a team review, then replay it"
                    >
                      Run the story
                    </button>
                    <button type="button" className="btn btn-ghost" disabled={busyAction !== null} onClick={() => { void reconcile(); closeDemo(); }} title="weekly reconciliation">
                      {busyAction === "reconcile" ? "Running…" : "Run weekly check"}
                    </button>
                  </>
                )}
                {CUSTOM_ID && canSimSplit && (
                  <button type="button" className="btn btn-ghost" disabled={simulatingWeek} onClick={() => { void runCustomSplitWeek(); closeDemo(); }}>
                    {simulatingWeek ? "Simulating…" : "Run a week (test split & undo)"}
                  </button>
                )}
                {CUSTOM_ID && (
                  <>
                    <a className="btn btn-ghost" href={`?view=onboard&edit=${encodeURIComponent(CUSTOM_ID)}`} onClick={closeDemo}>
                      Edit company &amp; add paperwork
                    </a>
                    <a className="btn btn-ghost" href="?view=onboard" onClick={closeDemo}>
                      My companies
                    </a>
                    <button type="button" className="btn btn-ghost" onClick={() => { setConfirmDelete(true); closeDemo(); }}>
                      Delete this company
                    </button>
                  </>
                )}
              </div>
            </details>
            <button type="button" className="btn btn-primary" disabled={pendingList.length === 0} onClick={reviewWaiting}>
              {pendingList.length > 0 ? <>Review {pendingList.length}<span className="hide-narrow"> waiting for you</span></> : <>Nothing<span className="hide-narrow"> waiting for you</span></>}
            </button>
          </div>
        </div>
      </header>

      <div className="subbar" role="region" aria-label="Company">
        <div className="subbar-in">
          <span className="company-name">{org.data ? cleanShopName(org.data.company.name) : "Loading…"}</span>
          {outletSummary && <span className="company-outlets">{outletSummary}</span>}
          {CUSTOM_ID ? (
            <>
              <span className="example-note">Your demo company · temporary sandbox (not saved on server, ₹0)</span>
              <span style={{ marginLeft: "auto", display: "inline-flex", gap: 8, flexWrap: "wrap" }}>
                <a className="btn btn-ghost btn-sm" href="?view=onboard">My companies</a>
                <a className="btn btn-ghost btn-sm" href={`?view=onboard&edit=${encodeURIComponent(CUSTOM_ID)}`}>Edit &amp; add paperwork</a>
                {canSimSplit && (
                  <button type="button" className="btn btn-ghost btn-sm" disabled={simulatingWeek} onClick={() => void runCustomSplitWeek()}>
                    {simulatingWeek ? "Running week…" : "Run a week (test split)"}
                  </button>
                )}
                <button type="button" className="btn btn-ghost btn-sm" onClick={() => void copyCustomLink()}>
                  Copy template
                </button>
                <button type="button" className="btn btn-danger btn-sm" onClick={() => setConfirmDelete((v) => !v)}>
                  Delete
                </button>
              </span>
            </>
          ) : (
            <span className="example-note">Example shop, made-up orders</span>
          )}
        </div>
      </div>

      {CUSTOM_ID && confirmDelete && (
        <div className="mon-confirm" role="alert">
          <span>
            Delete <b>{org.data ? cleanShopName(org.data.company.name) : "this company"}</b> and remove its sandbox data from this server and your browser?
          </span>
          <span style={{ display: "inline-flex", gap: 8 }}>
            <button type="button" className="btn btn-danger btn-sm" onClick={resetCustom}>Yes, delete company</button>
            <button type="button" className="btn btn-ghost btn-sm" onClick={() => setConfirmDelete(false)}>Cancel</button>
          </span>
        </div>
      )}

      {offline && (
        <div className="banner" role="alert">
          <div className="banner-in">
            <span className="banner-msg">
              <Dot tone="redline" />
              <span>Can't reach the API ({org.error}). Is it running? Retrying…</span>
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
        {!!brief?.initial_requests?.length && <details style={{padding:16, border:"2px solid var(--beet)", marginBottom:16, overflowWrap:"anywhere"}}>
          <summary style={{cursor:"pointer", fontWeight:700}}>What you told us and how to tell it is getting better</summary>
          <p>{brief.business_description}</p>
          {brief.initial_requests.map((r,i) => <div key={i} style={{borderTop:"1px solid currentColor",paddingBlock:10}}>
            <strong>{r.queue}</strong> · {r.action}
            <p>Getting better when: {r.metric}</p>
            {r.context && <p>Your note: {r.context}</p>}
          </div>)}
        </details>}
        {CUSTOM_ID && org.data && !(ownJobsOnly && nothingDecided) && (
          <section className="mon-bar" aria-label="Company monitoring summary">
            <div className="mon-grid">
              <div className="mon-tile">
                <div className="mon-k">Helpers</div>
                <div className="mon-v">{mon.activeW.length} active{mon.pausedW.length > 0 ? ` · ${mon.pausedW.length} paused` : ""}</div>
                <div className="mon-sub">
                  {mon.activeW.length ? mon.activeW.map((c) => helperName(c.name)).join(", ") : "Coordinator only"}
                </div>
              </div>
              <div className="mon-tile">
                <div className="mon-k">Decisions</div>
                <div className="mon-v">{mon.waiting} waiting</div>
                <div className="mon-sub">{mon.approved} approved · {mon.rejected} rejected · {mon.denied} blocked</div>
              </div>
              {mon.moneyInr > 0 && (
                <div className="mon-tile">
                  <div className="mon-k">Money found or at stake</div>
                  <div className="mon-v">{fmtInr(mon.moneyInr)}</div>
                  <div className="mon-sub">Computed by helpers (example/pasted records)</div>
                </div>
              )}
            </div>
            <div className="mon-since">
              <span><b>What changed:</b> {sinceText}</span>
              <button type="button" className="btn btn-ghost btn-sm" onClick={markSeenNow}>Mark seen</button>
            </div>
          </section>
        )}
        {!(tab === "decisions" && ownJobsOnly) && <div className="hood-intro">
          <h1 className="hood-intro-title">
            <span title={tabGuide.term}>{tabGuide.title}</span>
          </h1>
          <p className="hood-intro-sub">{tabGuide.what}</p>
        </div>}
        {tab === "decisions" && (
          <>
            <div className="grid">
              <div className="col-main">
                <section className={`card needs ${pendingList.length ? "needs-on" : ""}`} aria-label="What needs you now">
                  <header className="card-h">
                    <div className="card-h-l">
                      <h2>{pendingList.length ? `Needs you now (${pendingList.length})` : "Needs you now"}</h2>
                      <span className="card-sub">{ownJobsOnly ? "Approve the jobs you want done. Reject the rest and say why." : "Requests with deadlines come first. Review the evidence before approval."}</span>
                    </div>
                  </header>
                  {!decisions.data ? (
                    <Empty>{decisions.error ? `Can't load decisions: ${decisions.error}` : "Loading…"}</Empty>
                  ) : pendingList.length === 0 ? (
                    <Empty>{ownJobsOnly ? "You have decided on every job." : "Nothing needs you right now. The team is working on its own within the limits you set."}</Empty>
                  ) : (
                    <ul className="needs-list">
                      {(showAllNeeds ? pendingList : pendingList.slice(0, 3)).map((d) => {
                        const cell = cells.find((c) => c.id === d.cell_id);
                        return (
                          <li key={d.id} className="needs-row">
                            <button type="button" className="needs-main" onClick={() => setSelected(d.id)} title={d.capability}>
                              {d.capability === "work.review" ? <>
                                <span className="needs-cap">{(cell ? helperName(cell.name) : d.cell_id).replace(/ desk$/, "")}</span>
                                <span className="needs-meta">{plainText(subjectOf(d))}</span>
                              </> : <>
                                <span className="needs-cap">{capName(d.capability)}</span>
                                <span className="needs-meta">
                                  <span title={cell?.name}>{cell ? helperName(cell.name) : d.cell_id}</span> · {plainText(subjectOf(d))}
                                </span>
                              </>}
                              {detailLine(d) && <span className="needs-sub">{detailLine(d)}</span>}
                            </button>
                            {d.proposed_action.amount && <span className="num needs-amt">{fmtMoney(d.proposed_action.amount)}</span>}
                            <span className="actions">
                              <button type="button" className="btn btn-primary" disabled={busyId === d.id} onClick={() => void onApprove(d.id)}>Approve</button>
                              <button type="button" className="btn" disabled={busyId === d.id} onClick={() => setRejectAsk(d.id)}>Reject</button>
                            </span>
                          </li>
                        );
                      })}
                    </ul>
                  )}
                  {pendingList.length > 3 && (
                    <div className="needs-more">
                      <button type="button" className="btn btn-ghost" onClick={() => setShowAllNeeds((v) => !v)}>
                        {showAllNeeds ? "Show fewer" : `Show all ${pendingList.length}`}
                      </button>
                    </div>
                  )}
                </section>
                {CUSTOM_ID && decisions.data && <Doing companyId={CUSTOM_ID} decisions={decisions.data} />}
                {!ownJobsOnly && ledger}
              </div>
              {!ownJobsOnly && <div className="col-side">
                <AutonomyPanel
                  org={viewOrg}
                  error={org.error}
                  pendingCount={pendingList.length}
                  onDial={(cell, cap, level) => setDialAsk({ cell, cap, level })}
                  onReviewWaiting={() => {
                    if (pendingList[0]) setSelected(pendingList[0].id);
                    else setLedgerFilter("pending");
                  }}
                  onHistory={() => setLedgerFilter("all")}
                />
              </div>}
            </div>
            <details className={ownJobsOnly ? "log-fold" : undefined} open={!ownJobsOnly || undefined}>
            {ownJobsOnly && <><summary>Full history and running cost</summary>{ledger}</>}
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
            </details>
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
                  replayLabel={replaying ? `Replay #${replaySeq}` : undefined}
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
                  <Card title={<span title="evolution">Team changes</span>} sub={`${evoList.length} record${evoList.length === 1 ? "" : "s"}`} flush>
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
                              <span className="mono-sm dim" title={r.rule_id}>{ruleShown(r.rule_id)}</span>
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
                {CUSTOM_ID && viewCells.some((c) => c.role !== "orchestrator") && (
                  <Card title="Manage helpers" sub="pause or resume any worker helper (keeps its memories and settings)" flush>
                    <ul className="helper-mgr-list">
                      {viewCells.filter((c) => c.role !== "orchestrator" && c.status !== "retired").map((c) => {
                        const paused = c.status === "hibernating";
                        return (
                          <li key={c.id} className="helper-mgr-row">
                            <span className="helper-mgr-l">
                              <Dot tone={paused ? "idle" : "memory"} />
                              <button type="button" className="btn btn-ghost btn-sm" onClick={() => setOrgCellId(c.id)}>
                                <b>{helperName(c.name)}</b>
                              </button>
                              <span className="mono-sm dim">{paused ? "paused" : "active"}</span>
                            </span>
                            {paused ? (
                              <button type="button" className="btn btn-primary btn-sm" disabled={cellBusy === c.id} onClick={() => void onResumeCell(c)}>
                                {cellBusy === c.id ? "Resuming…" : "Resume"}
                              </button>
                            ) : (
                              <button type="button" className="btn btn-sm" disabled={cellBusy === c.id} onClick={() => setPauseAsk(c)}>
                                {cellBusy === c.id ? "Pausing…" : "Pause"}
                              </button>
                            )}
                          </li>
                        );
                      })}
                    </ul>
                  </Card>
                )}
              </div>
              <div className="col-side">
                {selCell ? (
                  <Card
                    title={<span title={selCell.name}>{helperName(selCell.name)}</span>}
                    sub={<span title={selCell.partition_id}>{placeName(selCell.partition_id)} · {selCell.status === "hibernating" ? "paused" : selCell.status}</span>}
                    flush
                    right={
                      <span style={{ display: "inline-flex", gap: 6 }}>
                        {selCell.role !== "orchestrator" && selCell.status === "active" && (
                          <button type="button" className="btn btn-sm" disabled={cellBusy === selCell.id} onClick={() => setPauseAsk(selCell)}>
                            Pause
                          </button>
                        )}
                        {selCell.role !== "orchestrator" && selCell.status === "hibernating" && (
                          <button type="button" className="btn btn-primary btn-sm" disabled={cellBusy === selCell.id} onClick={() => void onResumeCell(selCell)}>
                            Resume
                          </button>
                        )}
                        <button type="button" className="btn btn-ghost btn-sm" onClick={() => setOrgCellId(null)}>
                          Back
                        </button>
                      </span>
                    }
                  >
                    <ul className="auto-list">
                      {selCell.capabilities.map((cap) => {
                        const lock = findLockLine(cap, lines);
                        return (
                          <li key={cap} className="auto-row">
                            <div className="auto-info">
                              <span className="auto-cap" title={cap}>{capName(cap)}</span>
                              <span className="auto-meta">
                                {selCell.role.replace("_", " ")}
                                {lock && <> · <span className="t-redline" title="human only">only you</span></>}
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
                  <Card title="Team" sub="pick a helper to see what it may do alone">
                    <Empty>No team changes yet. Click any helper in the chart to see its jobs.</Empty>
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
            <FissionGate hasSplitRecords={(evolution.data ?? []).some((r) => String(r.kind).includes("fission"))} />
          </div>
        )}

        {tab === "forecast" && (
          isFood ? (
            <div className="stack">
              {live && <ForecastCard forecast={live} mock={!forecast.data} onOpen={setSelected} />}
              <JudgeDetails label="Show how the forecast is checked">
                <div className="stack">
                  <p className="sub">
                    The suggestion above is for the service day {String(live?.decision.proposed_action.params.day ?? "")}, forecast on {String(live?.decision.created_at ?? "").slice(0, 10)}. The comparison below starts on that same day.
                  </p>
                  <RouterCard org={org.data} day={String(live?.decision.proposed_action.params.day ?? "") || undefined} />
                  <ScoreboardCard
                    data={scoreboard.data}
                    error={scoreboard.error}
                    running={backtesting}
                    onRun={() => void backtest()}
                  />
                  <WhatIfCard org={org.data} />
                </div>
              </JudgeDetails>
            </div>
          ) : (
            <Card title="Forecast check">
              <Empty>Kitchen forecast checks are only calibrated for the built-in food-shop example.</Empty>
            </Card>
          )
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
            <Card title={<span title="council">Team reviews</span>}>
              <Empty>Team reviews are only active for the food-shop example.</Empty>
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
          title={`How much may it do alone for "${capName(dialAsk.cap)}"?`}
          confirmLabel="Save"
          onCancel={() => setDialAsk(null)}
          onConfirm={doDial}
          body={
            <p>
              <b>{helperName(dialAsk.cell.name)}</b> goes from{" "}
              <b>{DIAL_WORD[(["SUGGEST", "APPROVE", "AUTO"] as DialName[])[dialAsk.cell.autonomy[dialAsk.cap] ?? 0]].toLowerCase()}</b> to{" "}
              <b>{DIAL_WORD[dialAsk.level].toLowerCase()}</b>.
            </p>
          }
        />
      )}
      {pauseAsk && (
        <ReasonDialog
          title={`Pause ${helperName(pauseAsk.name)}?`}
          confirmLabel="Pause helper"
          optional
          onCancel={() => setPauseAsk(null)}
          onConfirm={doPauseCell}
          body={<p><b>{helperName(pauseAsk.name)}</b> stops taking new work while paused. Nothing is deleted; you can resume or undo this anytime.</p>}
        />
      )}
      {revertAsk && (() => {
        const target = (evolution.data ?? []).find((r) => r.id === revertAsk);
        const isPause = target?.kind === "cell.hibernated";
        return (
          <ReasonDialog
            title={isPause ? "Undo this pause" : "Undo this split"}
            tone="danger"
            confirmLabel={isPause ? "Wake helper" : "Undo split"}
            optional={isPause}
            onCancel={() => setRevertAsk(null)}
            onConfirm={doRevertEvo}
            body={<p>{isPause ? "The paused helper wakes back up and resumes taking work." : "The two helpers join back into one."} This is logged as its own record. <code>{revertAsk}</code></p>}
          />
        );
      })()}
      {evoRejectAsk && (
        <ReasonDialog
          title="Reject this team change"
          tone="danger"
          confirmLabel="Reject"
          optional
          onCancel={() => setEvoRejectAsk(null)}
          onConfirm={doRejectEvo}
          body={<p>Nothing changes in the team. <code>{evoRejectAsk}</code></p>}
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
