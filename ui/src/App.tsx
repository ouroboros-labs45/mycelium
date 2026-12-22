import { useCallback, useEffect, useRef, useState } from "react";
import { api, MOCK_FORECAST } from "./api";
import type { BusEvent, Cell, CostSummary, DialName } from "./types";
import { usePoll } from "./usePoll";
import { fmtNum, fmtTime, fmtUsd } from "./format";
import { Chip, ReasonDialog, Toasts, type Toast } from "./ui";
import { OrgGraph } from "./OrgGraph";
import { Ledger } from "./Ledger";
import { DetailPanel } from "./DetailPanel";
import { ForecastCard } from "./ForecastCard";
import { Timeline } from "./Timeline";
import { EvolutionPanel } from "./EvolutionPanel";
import { ScoreboardCard } from "./Scoreboard";
import { WhatIfCard } from "./WhatIf";
import { CouncilCard } from "./Council";

const POLL_MS = 3000;
const USE_MOCK = new URLSearchParams(location.search).has("mock");

function CostMeter({ costs, cells }: { costs?: CostSummary; cells: Cell[] }) {
  const entries = Object.entries(costs ?? {});
  const tokens = entries.reduce((a, [, v]) => a + v.tokens, 0);
  const usd = entries.reduce((a, [, v]) => a + v.cost_usd, 0);
  return (
    <div className="meter" title="Token + dollar spend per cell, from /api/costs">
      <div className="meter-total"><span className="dim">Cost</span> <b>{fmtNum(tokens)}</b> tokens · <b>{fmtUsd(usd)}</b></div>
      <div className="meter-cells">
        {entries.length === 0 && <span className="dim">no spend yet</span>}
        {entries.map(([id, v]) => (
          <span key={id} className="meter-cell">
            {cells.find((c) => c.id === id)?.name ?? id}:{" "}
            {v.tokens === 0 ? <Chip tone="teal" title="No LLM calls: pure arithmetic">0 tokens · deterministic</Chip> : <b>{fmtNum(v.tokens)} tok · {fmtUsd(v.cost_usd)}</b>}
          </span>
        ))}
      </div>
    </div>
  );
}

export default function App() {
  const org = usePoll(api.org, POLL_MS);
  const costs = usePoll(api.costs, POLL_MS);
  const decisions = usePoll(api.decisions, POLL_MS);
  const forecast = usePoll(api.forecast, POLL_MS * 2);
  const evolution = usePoll(api.evolution, POLL_MS);
  const council = usePoll(api.council, POLL_MS);
  const [convening, setConvening] = useState(false);
  const scoreboard = usePoll(api.scoreboard, POLL_MS * 4);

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
        return [...add, ...(prev ?? [])].slice(0, 600);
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
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), kind === "err" ? 7000 : 3500);
  }, []);
  const dismiss = (id: number) => setToasts((t) => t.filter((x) => x.id !== id));

  const [selected, setSelected] = useState<string | null>(null);
  const [detailKey, setDetailKey] = useState(0);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [busyAction, setBusyAction] = useState<"seed" | "reconcile" | null>(null);
  const [dialAsk, setDialAsk] = useState<{ cell: Cell; cap: string; level: DialName } | null>(null);
  const [rejectAsk, setRejectAsk] = useState<string | null>(null);
  const [evoSel, setEvoSel] = useState<string | null>(null);
  const [revertAsk, setRevertAsk] = useState<string | null>(null);
  const [evoBusy, setEvoBusy] = useState(false);
  const [backtesting, setBacktesting] = useState(false);

  const refreshAll = useCallback(() => {
    org.reload(); costs.reload(); decisions.reload(); evolution.reload(); scoreboard.reload(); council.reload(); void pullEvents(); setDetailKey((k) => k + 1);
  }, [org, costs, decisions, evolution, scoreboard, council, pullEvents]);

  const run = async (label: string, fn: () => Promise<string | void>) => {
    try { const msg = await fn(); toast(msg || label); } catch (e) { toast(`${label} failed: ${e instanceof Error ? e.message : e}`, "err"); }
    refreshAll();
  };

  const onApprove = async (id: string) => { setBusyId(id); await run("Approved", async () => { await api.approve(id); }); setBusyId(null); };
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
  const lines = org.data?.human_touch_lines ?? [];
  const live = forecast.data ?? (USE_MOCK ? MOCK_FORECAST : null);
  const offline = org.error && !org.data;

  return (
    <div className="app">
      <header className="top">
        <div className="brand">
          <span className="logo" aria-hidden>◉</span>
          <div>
            <h1>{org.data?.company.name ?? "Mycelium"}</h1>
            <div className="sub">glass box · everything the organism did, and why</div>
          </div>
          <Chip tone="synthetic" title="All data in this demo is generated">SYNTHETIC</Chip>
        </div>
        <div className="top-mid">
          <div className="simtime" title="Simulated company clock"><span className="dim">Sim time</span> <b>{org.data ? fmtTime(org.data.sim_time) : "—"}</b></div>
          <CostMeter costs={costs.data} cells={cells} />
        </div>
        <div className="top-actions">
          <button className="btn" disabled={busyAction !== null} onClick={() => void seed()}>{busyAction === "seed" ? "Loading…" : "Load synthetic week"}</button>
          <button className="btn btn-primary" disabled={busyAction !== null} onClick={() => void reconcile()}>{busyAction === "reconcile" ? "Running…" : "Run weekly reconciliation"}</button>
        </div>
      </header>

      {offline && <div className="banner">Can't reach the API ({org.error}). Is it running on 127.0.0.1:8765? Retrying…</div>}

      <main className="grid">
        <div className="col-main">
          <Ledger decisions={decisions.data} error={decisions.error} cells={cells} lines={lines} selected={selected} busyId={busyId}
            onSelect={setSelected} onApprove={(id) => void onApprove(id)} onReject={setRejectAsk} />
          <ScoreboardCard data={scoreboard.data} error={scoreboard.error} running={backtesting} onRun={() => void backtest()} />
          <WhatIfCard org={org.data} />
          <CouncilCard sessions={council.data} error={council.error} cells={cells} busy={convening} onConvene={(o, i, p) => void convene(o, i, p)} onOpenDecision={setSelected}
            partitions={(org.data?.partitions ?? []).filter((p) => p.kind === "branch" && p.id.startsWith("branch:hyd-")).map((p) => p.id.slice(7))} />
          <Timeline events={events} cells={cells} error={evError} onOpenDecision={setSelected} onOpenEvolution={setEvoSel} />
        </div>
        <div className="col-side">
          <OrgGraph org={org.data} error={org.error} onDial={(cell, cap, level) => setDialAsk({ cell, cap, level })} evolution={evolution.data} onOpenEvolution={setEvoSel} />
          {live && <ForecastCard forecast={live} mock={!forecast.data} onOpen={setSelected} />}
        </div>
      </main>

      {evoSel && (
        <EvolutionPanel rec={evolution.data?.find((r) => r.id === evoSel)} cells={cells} decisions={decisions.data} busy={evoBusy} blocked={!!selected || !!revertAsk}
          onClose={() => setEvoSel(null)} onApprove={(id) => void onApproveEvo(id)} onRevert={setRevertAsk} onOpenDecision={setSelected} />
      )}
      {selected && (
        <DetailPanel id={selected} lines={lines} refreshKey={detailKey} busy={busyId === selected}
          onClose={() => setSelected(null)} onApprove={(id) => void onApprove(id)} onReject={setRejectAsk} />
      )}
      {dialAsk && (
        <ReasonDialog title={`Set ${dialAsk.cap} to ${dialAsk.level.toLowerCase()}`} confirmLabel="Set dial" onCancel={() => setDialAsk(null)} onConfirm={doDial}
          body={<p><b>{dialAsk.cell.name}</b> goes from <b>{["suggest", "approve", "auto"][dialAsk.cell.autonomy[dialAsk.cap] ?? 0]}</b> to <b>{dialAsk.level.toLowerCase()}</b>.</p>} />
      )}
      {revertAsk && (
        <ReasonDialog title="Revert this split" tone="danger" confirmLabel="Revert" onCancel={() => setRevertAsk(null)} onConfirm={doRevertEvo}
          body={<p>The specialists merge back into their parent. This is logged as its own record. <code>{revertAsk}</code></p>} />
      )}
      {rejectAsk && (
        <ReasonDialog title="Reject this decision" tone="danger" confirmLabel="Reject" onCancel={() => setRejectAsk(null)} onConfirm={doReject}
          body={<p><code>{rejectAsk}</code></p>} />
      )}
      <Toasts toasts={toasts} dismiss={dismiss} />
    </div>
  );
}
