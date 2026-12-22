import type { Calibration, Scoreboard as ScoreboardData, ScoreRow } from "./types";
import { fmtPct, humanize } from "./format";
import { Card, Chip, Empty, Skeleton } from "./ui";

const mae = (v: number | null) => (v == null ? "—" : v.toFixed(1));

function Row({ r, includeShocked }: { r: ScoreRow; includeShocked: boolean }) {
  const worldBetter = r.world_mae != null && r.llm_mae != null && r.world_mae < r.llm_mae;
  const llmBetter = r.world_mae != null && r.llm_mae != null && r.llm_mae < r.world_mae;
  const win = r.world_win_rate;
  return (
    <tr>
      <td className="c-dt"><b>{humanize(r.decision_type)}</b>
        {r.window_start && r.window_end && <div className="sub">{r.window_start.slice(0, 10)} → {r.window_end.slice(0, 10)}</div>}</td>
      <td className="num" data-l="samples">{r.sample_count}</td>
      <td className={`num ${llmBetter ? "good" : ""}`} data-l="LLM MAE">{mae(r.llm_mae)}</td>
      <td className={`num ${worldBetter ? "good" : ""}`} data-l="World MAE">{mae(r.world_mae)}</td>
      <td className="num nowrap" data-l="world wins">
        <b>{fmtPct(win)}</b>
        {win != null && <div className="mini" aria-hidden><div className="mini-f" style={{ width: `${Math.max(0, Math.min(1, win)) * 100}%` }} /><i /></div>}
      </td>
      <td className="num" data-l={includeShocked ? "shocked incl." : "shocked excl."}>{r.shocked_count}</td>
    </tr>
  );
}

const pct = (v: number) => `${Math.round(v * 100)}%`;

/** Quantile reliability: where each stated quantile should sit (tick) vs where the actuals landed (bar). */
function CalibrationStrip({ c }: { c: Calibration }) {
  if (c.n === 0) return null;
  const rows = [...c.points.map((p) => ({ label: `p${Math.round(p.stated * 100)}`, stated: p.stated, observed: p.observed,
    hint: `share of actual days at or below the forecast's p${Math.round(p.stated * 100)}` })),
    { label: "p10–p90 band", stated: c.band.stated, observed: c.band.observed, hint: "share of actual days inside the band" }];
  const off = (o: number | null, s: number) => (o == null ? false : Math.abs(o - s) > 0.15);
  return (
    <div className="calib" title="A calibrated forecaster lands on the tick. Small samples: ±10 pts is noise.">
      <div className="calib-h"><b>Calibration</b> <span className="sub">World Engine quantiles vs actuals · n={c.n}</span></div>
      {rows.map((r) => (
        <div key={r.label} className="calib-row" title={r.hint}>
          <span className="calib-l">{r.label}</span>
          <div className="calib-track">
            {r.observed != null && <div className={`calib-f ${off(r.observed, r.stated) ? "warn" : ""}`} style={{ width: pct(r.observed) }} />}
            <i style={{ left: pct(r.stated) }} />
          </div>
          <span className="calib-v">{r.observed == null ? "—" : pct(r.observed)} <span className="dim">/ {pct(r.stated)}</span></span>
        </div>
      ))}
    </div>
  );
}

export function ScoreboardCard({ data, error, running, onRun }: {
  data?: ScoreboardData; error: string | null; running: boolean; onRun: () => void;
}) {
  const rows = Object.values(data?.scoreboard.rows ?? {});
  return (
    <Card title="Referee scoreboard" className="referee"
      right={<button className="btn btn-sm" disabled={running} onClick={onRun} title="Replays the last 14 days: each day, what the World Engine and the LLM baseline would have predicted vs what happened">
        {running ? "Running…" : "Run backtest (14 days)"}</button>}>
      {!data ? (error ? <Empty>Can't load the scoreboard: {error}</Empty> : <Skeleton lines={3} />) :
        rows.length === 0 ? <Empty>Nothing scored yet. Hit <b>Run backtest (14 days)</b>.</Empty> : (
        <div className="table-wrap">
          <table className="tbl tbl-sm tbl-score">
            <thead>
              <tr>
                <th>Decision type</th>
                <th className="num">Samples</th>
                <th className="num" title="Mean absolute error of the seasonal-naive STUB, not a real LLM yet">LLM (stub baseline)<div className="sub">MAE</div></th>
                <th className="num">World<div className="sub">MAE</div></th>
                <th className="num" title="Share of samples where the World Engine was closer to the truth than the baseline">World win rate</th>
                <th className="num">{data.include_shocked ? "Shocked incl." : "Shocked excluded"}</th>
              </tr>
            </thead>
            <tbody>{rows.map((r) => <Row key={r.decision_type} r={r} includeShocked={data.include_shocked} />)}</tbody>
          </table>
        </div>
      )}
      {rows.length > 0 && <p className="sub score-note">Lower MAE is better (green). The <Chip tone="amber">LLM</Chip> column is a <b>stub baseline</b> (seasonal-naive), not a real model.</p>}
      {data?.calibration && <CalibrationStrip c={data.calibration} />}
      {data && data.limits.length > 0 && (
        <ul className="limits">{data.limits.map((l, i) => <li key={i}>{l}</li>)}</ul>
      )}
    </Card>
  );
}
