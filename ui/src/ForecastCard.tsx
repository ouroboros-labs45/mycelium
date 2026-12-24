import { plainText, placeName } from "./plain";
import type { Driver, Forecast, PrepRoute } from "./types";
import { fmtInr, fmtNum, humanize } from "./format";
import { Card, Chip, JudgeDetails, StatusChip, Tag } from "./ui";

const driverTip = (x: Driver) =>
  `${x.driver} = ${fmtNum(x.value)} ${x.unit}\n${x.real ? "REAL" : "ASSUMED"} · ${x.location} · ${x.day}\n${x.source_ref}`;

/** One REAL / ASSUMED driver badge (shared by Prediction and What-if). */
export const DriverChip = ({ x }: { x: Driver }) => (
  <Chip tone={x.real ? "green" : "amber"} title={driverTip(x)}>
    <span className="mono-sm dim">{x.real ? "real" : "assumed"}</span> {plainText(x.label)}
  </Chip>
);

/** Used drivers first, unused faded below. */
export function DriverChips({ drivers }: { drivers: Driver[] }) {
  const used = drivers.filter((x) => x.used);
  const unused = drivers.filter((x) => !x.used);
  return (
    <>
      <h3>Drivers · {used.length} used of {drivers.length}</h3>
      <div className="chips">{used.map((x) => <DriverChip key={x.driver} x={x} />)}</div>
      {unused.length > 0 && <div className="chips faded">{unused.map((x) => <DriverChip key={x.driver} x={x} />)}</div>}
    </>
  );
}

const earned = (r: PrepRoute) =>
  r.world_win_rate == null || r.samples < r.needed_samples
    ? `${r.samples} scored pairs, needs ${r.needed_samples}`
    : `${Math.round(r.world_win_rate * 100)}% of ${r.samples}, needs ${Math.round(r.needed_win_rate * 100)}%`;

const dayWords = (iso: string) => {
  const t = new Date(`${iso}T00:00:00`);
  return Number.isNaN(t.getTime()) ? iso : t.toLocaleDateString("en-IN", { weekday: "long", day: "numeric", month: "long" });
};

/** One honest line. A "win" = the new forecast's error was smaller than the simple rule's on a test day (a tie counts half; days with unusual events are left out). */
export function honestLine(r: PrepRoute): string {
  if (r.world_win_rate == null) return "The new forecast has not been tested against the simple rule yet, so the simple rule decides.";
  const have = Math.round(r.world_win_rate * 100);
  const need = Math.round(r.needed_win_rate * 100);
  const head = `The new forecast was closer than the simple rule on ${have}% of ${r.samples} test days (a tie counts as half).`;
  if (r.samples < r.needed_samples) return `${head} It needs at least ${r.needed_samples} test days before it may act, so the simple rule still decides.`;
  return have >= need
    ? `${head} That is above the ${need}% it needed, so it may act.`
    : `${head} It needs ${need}% before it may act, so the simple rule still decides.`;
}

export function ForecastCard({ forecast, mock, onOpen }: { forecast: Forecast; mock: boolean; onOpen: (id: string) => void }) {
  const { prediction: p, decision: d, drivers } = forecast;
  const o = p.outcomes;
  const pct = Math.round(Math.max(0, Math.min(1, p.confidence)) * 100);
  const prep = Number(d.proposed_action.params.biryani_portions ?? o.prep_portions);
  const cap = o.capacity_portions;
  const scaleMax = Math.max(cap ?? 0, o.portions_p90 ?? 0, prep || 0) * 1.05 || 1;
  const at = (v: number) => `${Math.max(0, Math.min(100, (v / scaleMax) * 100))}%`;
  const params = d.proposed_action.params as Record<string, unknown>;
  const route = params.route as PrepRoute | undefined;
  const shadow = route?.acted_by === "baseline_stub";

  return (
    <Card
      title="Suggested portions"
      sub={!mock ? placeName(String(params.outlet_id ?? "")) : undefined}
      right={mock ? <Tag>MOCK DATA</Tag> : undefined}
      foot={<span>Forecast made {new Date(d.created_at).toLocaleDateString("en-GB", { day: "numeric", month: "long" })}. It only suggests: your kitchen decides how much to cook.</span>}
    >
      <div className="prep-head">
        <div>
          <div className="eyebrow">Suggested for {dayWords(String(params.day ?? ""))}</div>
          <div className="prep-n">{fmtNum(prep)} <span className="dim">portions</span></div>
        </div>
        <button type="button" className="link" onClick={() => onOpen(d.id)} title="Open the decision">
          <StatusChip status={d.approval_status} />
        </button>
      </div>
      <p className="fc-range">
        Most likely between <b>{fmtNum(Math.round(o.portions_p10))}</b> and <b>{fmtNum(Math.round(o.portions_p90))}</b> portions.
      </p>
      {route && <p className="sub fc-honest">{honestLine(route)}</p>}
      <JudgeDetails>
      {route && (
        <div className="chips" title={d.route_rationale}>
          <Chip tone={shadow ? "amber" : "green"}>
            {shadow ? "Simple rule" : "Forecast check"} {d.approval_status === "denied" ? "picked, then blocked" : "acted"}
            {shadow && ""}
          </Chip>
          {shadow && (
            <span className="sub">
              The forecast check has not earned your trust yet: {earned(route)}. In practice mode it would prep {fmtNum(route.world_portions)}.
            </span>
          )}
        </div>
      )}

      <div className="range" role="img" aria-label={`p10 ${o.portions_p10}, p50 ${o.portions_p50}, p90 ${o.portions_p90}, prep ${prep}`}>
        <div className="range-track">
          <div className="range-rail" />
          <div className="range-band" style={{ left: at(o.portions_p10), width: `calc(${at(o.portions_p90)} - ${at(o.portions_p10)})` }} />
          <div className="range-p50" style={{ left: at(o.portions_p50) }} />
          <div className="range-prep" style={{ left: at(prep) }} />
          {cap != null && <div className="range-cap" style={{ left: at(cap) }} />}
        </div>
        <div className="range-key">
          <span><i className="k-band" />p10–p90 {Math.round(o.portions_p10)}–{Math.round(o.portions_p90)}</span>
          <span><i className="k-p50" />p50 {Math.round(o.portions_p50)}</span>
          <span><i className="k-prep" />prep {fmtNum(prep)}</span>
          {cap != null && <span><i className="k-cap" />capacity {fmtNum(cap)}</span>}
        </div>
      </div>

      <dl className="kv">
        {o.stockout_prob != null && <div><dt>Stock-out risk</dt><dd>{Math.round(o.stockout_prob * 100)}%</dd></div>}
        {o.waste_kg_if_prep_p50 != null && <div><dt>Waste if p50</dt><dd>{fmtNum(o.waste_kg_if_prep_p50)} kg</dd></div>}
        {o.waste_cost_inr_if_prep_p50 != null && <div><dt>Waste cost</dt><dd>{fmtInr(o.waste_cost_inr_if_prep_p50)}</dd></div>}
      </dl>

      <div className="conf" aria-label={`confidence ${pct}%`}>
        <div className="conf-l">
          <span>{shadow ? "Forecast check confidence (practice mode)" : "Confidence"}</span>
          <b>{pct}%</b>
        </div>
        <div className="bar"><div className="bar-f" style={{ width: `${pct}%` }} /></div>
      </div>

      <DriverChips drivers={drivers} />

      {p.assumptions.length > 0 && (
        <>
          <h3>Assumptions</h3>
          <ul className="reasons small">{p.assumptions.map((a, i) => <li key={i}>{plainText(a)}</li>)}</ul>
        </>
      )}
      {p.rationale && <p className="sub" style={{ marginTop: 8 }}>{humanize(p.source)} model · {plainText(p.rationale)}</p>}
      </JudgeDetails>
    </Card>
  );
}
