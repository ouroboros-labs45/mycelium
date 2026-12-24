import { plainText } from "./plain";
import type { Calibration, Scoreboard as ScoreboardData, ScoreRow } from "./types";
import { fmtPct, humanize } from "./format";
import { Card, Chip, Dot, Empty, Skeleton } from "./ui";

const mae = (v: number | null) => (v == null ? "—" : v.toFixed(1));

function sentenceCase(s: string): string {
  const c = humanize(s);
  return c ? c[0].toUpperCase() + c.slice(1) : c;
}

function Row({ r, includeShocked }: { r: ScoreRow; includeShocked: boolean }) {
  const worldBetter = r.world_mae != null && r.llm_mae != null && r.world_mae < r.llm_mae;
  const llmBetter = r.world_mae != null && r.llm_mae != null && r.llm_mae < r.world_mae;
  const win = r.world_win_rate;
  const promoted = win != null && win >= 0.6;
  return (
    <tr>
      <td className="c-dt">
        <span className="cell-name">{sentenceCase(r.decision_type)}</span>
        {r.window_start && r.window_end && (
          <div className="sub mono-sm">{r.window_start.slice(0, 10)} → {r.window_end.slice(0, 10)}</div>
        )}
      </td>
      <td className="mono-sm num" data-l="Samples">{r.sample_count}</td>
      <td className={`mono-sm num ${llmBetter ? "good" : ""}`} data-l="Baseline MAE">
        <span className="score-good-wrap">
          {llmBetter && <Dot tone="accent" />}
          <span>{mae(r.llm_mae)}</span>
        </span>
      </td>
      <td className={`mono-sm num ${worldBetter ? "good" : ""}`} data-l="World MAE">
        <span className="score-good-wrap">
          {worldBetter && <Dot tone="accent" />}
          <span>{mae(r.world_mae)}</span>
        </span>
      </td>
      <td className="mono-sm num nowrap" data-l="World win rate">
        <span>{fmtPct(win)}</span>
        {win != null && (
          <div className="mini" aria-hidden>
            <div className={`mini-f ${promoted ? "is-accent" : ""}`} style={{ width: `${Math.max(0, Math.min(1, win)) * 100}%` }} />
            <i />
          </div>
        )}
      </td>
      <td className="mono-sm num" data-l={includeShocked ? "Shocked incl." : "Shocked excl."}>{r.shocked_count}</td>
    </tr>
  );
}

const pct = (v: number) => `${Math.round(v * 100)}%`;

function CalibrationStrip({ c }: { c: Calibration }) {
  if (c.n === 0) return null;
  const rows = [
    ...c.points.map((p) => ({
      label: `p${Math.round(p.stated * 100)}`,
      stated: p.stated,
      observed: p.observed,
      hint: `share of actual days at or below the forecast's p${Math.round(p.stated * 100)}`,
    })),
    { label: "p10–p90 band", stated: c.band.stated, observed: c.band.observed, hint: "share of actual days inside the band" },
  ];
  const off = (o: number | null, s: number) => (o == null ? false : Math.abs(o - s) > 0.15);
  return (
    <div className="calib" title="A calibrated forecaster lands on the tick. Small samples: ±10 pts is noise.">
      <div className="calib-h">
        Calibration <span className="sub">· forecast range vs what happened · n={c.n}</span>
      </div>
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

export function ScoreboardCard({
  data,
  error,
  running,
  onRun,
}: {
  data?: ScoreboardData;
  error: string | null;
  running: boolean;
  onRun: () => void;
}) {
  const rows = Object.values(data?.scoreboard.rows ?? {});
  return (
    <Card
      title="Referee scoreboard"
      sub="Forecast check vs a simple rule"
      className="referee"
      flush
      right={
        <button
          type="button"
          className="btn btn-sm"
          disabled={running}
          onClick={onRun}
          title="Replays the last 14 days: each day, what the forecast check and the simple rule would have predicted vs what happened"
        >
          {running ? "Working…" : "Run forecast check"}
        </button>
      }
      foot={
        rows.length > 0 ? (
          <span>
            Lower MAE is better. The <Chip tone="amber">Baseline</Chip> column is a seasonal-naive stub, not a real LLM.
          </span>
        ) : undefined
      }
    >
      {!data ? (
        error ? <Empty>Can't load the scoreboard: {error}</Empty> : <Skeleton lines={3} />
      ) : rows.length === 0 ? (
        <Empty>Nothing scored yet. Press <b>Run forecast check</b>.</Empty>
      ) : (
        <div className="table-wrap">
          <table className="tbl tbl-sm tbl-score">
            <thead>
              <tr>
                <th>Decision type</th>
                <th className="num">Samples</th>
                <th className="num" title="Mean absolute error of the seasonal-naive STUB, not a real LLM yet">
                  Baseline (stub) MAE
                </th>
                <th className="num">World MAE</th>
                <th className="num" title="Share of samples where the forecast check was closer to the truth than the simple rule">
                  World win rate
                </th>
                <th className="num">{data.include_shocked ? "Shocked incl." : "Shocked excl."}</th>
              </tr>
            </thead>
            <tbody>{rows.map((r) => <Row key={r.decision_type} r={r} includeShocked={data.include_shocked} />)}</tbody>
          </table>
        </div>
      )}
      {(data?.calibration || (data && data.limits.length > 0)) && (
        <div style={{ padding: "0 16px 16px" }}>
          {data?.calibration && <CalibrationStrip c={data.calibration} />}
          {data && data.limits.length > 0 && (
            <ul className="limits">{data.limits.map((l, i) => <li key={i}>{plainText(l)}</li>)}</ul>
          )}
        </div>
      )}
    </Card>
  );
}
