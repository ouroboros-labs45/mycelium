import type { CostSummary, DecisionRecord, Forecast, MemoryReads, PrepRoute, Scoreboard } from "./types";
import { fmtInr, fmtNum, fmtPct, fmtUsd } from "./format";
import { Dot } from "./ui";

interface KpiTile {
  key: string;
  eyebrow: string;
  value: React.ReactNode;
  caption: React.ReactNode;
  title?: string;
}

export function KpiStrip({
  decisions,
  memoryReads,
  costs,
  forecast,
  scoreboard,
}: {
  decisions?: DecisionRecord[];
  memoryReads?: MemoryReads;
  costs?: CostSummary;
  forecast?: Forecast | null;
  scoreboard?: Scoreboard;
}) {
  const tiles: KpiTile[] = [];

  // 1. Drafted disputes
  if (decisions && decisions.length > 0) {
    const disputes = decisions.filter(
      (d) =>
        d.capability === "payout.raise_dispute" &&
        d.approval_status !== "rejected" &&
        d.approval_status !== "denied",
    );
    if (disputes.length > 0) {
      const sum = disputes.reduce((acc, d) => acc + Number(d.proposed_action.amount?.amount ?? 0), 0);
      tiles.push({
        key: "disputes",
      title: "Drafted payout disputes",
        eyebrow: "Money-back requests drafted",
        value: fmtInr(sum),
        caption: `${disputes.length} draft${disputes.length === 1 ? "" : "s"} · each linked to its evidence`,
      });
    }
  }

  // 2. Memory read across cells
  if (memoryReads && memoryReads.totals.reads > 0) {
    const t = memoryReads.totals;
    const shareDigits = t.cross_cell_share > 0 && t.cross_cell_share < 0.1 ? 1 : 0;
    tiles.push({
      key: "memory",
      title: "Notes read between helpers",
      eyebrow: "Notes read by other helpers",
      value: (
        <>
          {fmtNum(t.cross_cell_reads)} <span className="kpi-denom">/ {fmtNum(t.reads)}</span>
        </>
      ),
      caption: `${fmtPct(t.cross_cell_share, shareDigits)} of reads · example data`,
    });
  }

  // 3. Spend this run
  const costEntries = Object.values(costs ?? {});
  if (costEntries.length > 0) {
    const tokens = costEntries.reduce((a, v) => a + v.tokens, 0);
    const usd = costEntries.reduce((a, v) => a + v.cost_usd, 0);
    tiles.push({
      key: "spend",
      eyebrow: "Cost this run",
      value: fmtUsd(usd),
      caption: `${fmtNum(tokens)} tokens · estimated`,
    });
  }

  // 4. World engine
  const route = forecast?.decision.proposed_action.params.route as PrepRoute | undefined;
  const scoreRows = Object.values(scoreboard?.scoreboard.rows ?? {});
  const prepRow = scoreRows.find((r) => r.decision_type === "prep.quantity") ?? scoreRows.find((r) => r.world_win_rate != null);
  const winRate = route?.world_win_rate ?? prepRow?.world_win_rate ?? null;
  if (winRate != null) {
    const bar = route?.needed_win_rate ?? 0.6;
    const promoted = route ? route.acted_by === "world" : winRate >= bar;
    tiles.push({
      key: "world",
      title: "Forecast check: win rate vs the bar it needs to earn trust",
      eyebrow: "Forecast check",
      value: (
        <>
          {fmtPct(winRate)} <span className="kpi-denom">/ {fmtPct(bar)}</span>
        </>
      ),
      caption: promoted ? (
        <>
          <Dot tone="accent" />
          <span>trusted to act</span>
        </>
      ) : (
        <>
          <Dot tone="idle" />
          <span title="shadow">below the bar, so it stays in practice mode (not acting yet)</span>
        </>
      ),
    });
  }

  if (tiles.length === 0) return null;

  return (
    <section className="card card-flush" aria-label="Key metrics">
      <div className="kpis">
        {tiles.map((t) => (
          <div key={t.key} className="kpi">
            <div className="eyebrow" title={t.title}>{t.eyebrow}</div>
            <div className="kpi-val">{t.value}</div>
            <div className="kpi-cap">{t.caption}</div>
          </div>
        ))}
      </div>
    </section>
  );
}
