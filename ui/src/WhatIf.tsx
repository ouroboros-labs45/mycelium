import { plainText, placeName } from "./plain";
import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "./api";
import type { OrgData, WhatIfResult } from "./types";
import { fmtDelta, fmtInr, fmtNum, fmtPct, humanize } from "./format";
import { Card, Empty, Tag } from "./ui";
import { DriverChips } from "./ForecastCard";

export const WHATIF_DAY = "2026-12-23";
const ITEMS = ["chicken_dum", "mutton_dum", "veg_biryani", "double_ka_meetha", "mirchi_ka_salan"] as const;
type DecisionType = "price.change" | "prep.quantity";

function Segmented<T extends string>({
  options,
  value,
  onChange,
  label,
}: {
  options: readonly { value: T; label: string }[];
  value: T;
  onChange: (v: T) => void;
  label: string;
}) {
  return (
    <div className="seg" role="radiogroup" aria-label={label}>
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={value === o.value}
          className={`seg-opt ${value === o.value ? "on" : ""}`}
          onClick={() => onChange(o.value)}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

function Delta({
  label,
  delta,
  unit = "",
  money = false,
  sub,
}: {
  label: string;
  delta: number | undefined;
  unit?: string;
  money?: boolean;
  sub?: string;
}) {
  const tone = delta == null || Math.abs(delta) < 0.005 ? "" : delta > 0 ? "good" : "bad";
  return (
    <div className="delta">
      <dt>{label}</dt>
      <dd className={tone}>
        {money
          ? `${delta != null && delta < 0 ? "−" : delta != null && delta > 0 ? "+" : ""}${fmtInr(delta == null ? null : Math.abs(delta))}`
          : `${fmtDelta(delta, 1)}${unit}`}
      </dd>
      {sub && <div className="sub">{sub}</div>}
    </div>
  );
}

function PriceResult({ o }: { o: Record<string, number> }) {
  return (
    <>
      <div className="whatif-prices">
        <span>{fmtInr(o.baseline_price_inr)}</span>
        <i className="arrow">→</i>
        <b>{fmtInr(o.price_inr)}</b>
        <span className="dim mono-sm">{fmtDelta(o.price_delta_pct, 0)}%</span>
      </div>
      <dl className="deltas">
        <Delta
          label="Portions (p50)"
          delta={o.portions_delta_p50}
          sub={`${fmtNum(o.baseline_portions_p50)} → ${fmtNum(o.portions_p50)} · p10–p90 ${Math.round(o.portions_p10)}–${Math.round(o.portions_p90)}`}
        />
        <Delta
          label="Revenue"
          delta={o.revenue_delta_inr_p50}
          money
          sub={`${fmtInr(o.baseline_revenue_inr_p50)} → ${fmtInr(o.revenue_inr_p50)}`}
        />
        <Delta
          label="Margin, this item"
          delta={o.gross_margin_delta_inr_p50}
          money
          sub={`${fmtInr(o.baseline_margin_per_portion_inr)} → ${fmtInr(o.margin_per_portion_inr)} per portion`}
        />
        <Delta
          label="Margin, other biryanis"
          delta={o.other_items_margin_delta_inr_p50}
          money
          sub={`${fmtDelta(o.other_items_portions_delta_p50, 1)} portions (cannibalisation)`}
        />
        <Delta
          label="Net gross margin"
          delta={o.net_gross_margin_delta_inr_p50}
          money
          sub="this item + others, per day"
        />
      </dl>
    </>
  );
}

function PrepResult({ o }: { o: Record<string, number> }) {
  const prep = o.prep_portions, cap = o.capacity_portions;
  const scaleMax = Math.max(cap ?? 0, o.portions_p90 ?? 0, prep || 0) * 1.05 || 1;
  const at = (v: number) => `${Math.max(0, Math.min(100, (v / scaleMax) * 100))}%`;
  return (
    <>
      <div className="range">
        <div className="range-track">
          <div className="range-rail" />
          <div className="range-band" style={{ left: at(o.portions_p10), width: `calc(${at(o.portions_p90)} - ${at(o.portions_p10)})` }} />
          <div className="range-p50" style={{ left: at(o.portions_p50) }} />
          {prep != null && <div className="range-prep" style={{ left: at(prep) }} />}
          {cap != null && <div className="range-cap" style={{ left: at(cap) }} />}
        </div>
        <div className="range-key">
          <span><i className="k-band" />p10–p90 {Math.round(o.portions_p10)}–{Math.round(o.portions_p90)}</span>
          <span><i className="k-p50" />p50 {Math.round(o.portions_p50)}</span>
          {prep != null && <span><i className="k-prep" />prep {fmtNum(prep)}</span>}
          {cap != null && <span><i className="k-cap" />capacity {fmtNum(cap)}</span>}
        </div>
      </div>
      <dl className="kv">
        {o.stockout_prob != null && <div><dt>Stock-out risk</dt><dd>{fmtPct(o.stockout_prob)}</dd></div>}
        {o.waste_kg_if_prep_p50 != null && <div><dt>Waste if p50</dt><dd>{fmtNum(o.waste_kg_if_prep_p50)} kg</dd></div>}
        {o.waste_cost_inr_if_prep_p50 != null && <div><dt>Waste cost</dt><dd>{fmtInr(o.waste_cost_inr_if_prep_p50)}</dd></div>}
      </dl>
    </>
  );
}

export function WhatIfCard({ org }: { org?: OrgData }) {
  const outlets = useMemo(
    () => (org?.partitions ?? []).filter((p) => p.kind === "branch" && p.id.startsWith("branch:hyd-")).map((p) => p.id.slice("branch:".length)),
    [org],
  );
  const [outlet, setOutlet] = useState("");
  const [dtype, setDtype] = useState<DecisionType>("price.change");
  const [item, setItem] = useState<(typeof ITEMS)[number]>("chicken_dum");
  const [delta, setDelta] = useState(10);
  const [promo, setPromo] = useState(false);
  const [prepPortions, setPrepPortions] = useState("");
  const [res, setRes] = useState<WhatIfResult | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const seq = useRef(0);
  const used = outlet || outlets[0] || "";

  const run = useMemo(() => async () => {
    if (!used) return;
    const knobs: Record<string, number | boolean | string> = { competitor_promo: promo };
    if (dtype === "price.change") { knobs.item = item; knobs.price_delta_pct = delta; }
    else if (prepPortions.trim() !== "" && Number.isFinite(Number(prepPortions))) knobs.prep_portions = Number(prepPortions);
    const my = ++seq.current;
    setBusy(true);
    try {
      const r = await api.whatif({ decision_type: dtype, outlet_id: used, day: WHATIF_DAY, horizon_days: 1, knobs });
      if (my === seq.current) { setRes(r); setErr(null); }
    } catch (e) { if (my === seq.current) setErr(e instanceof Error ? e.message : String(e)); }
    finally { if (my === seq.current) setBusy(false); }
  }, [used, dtype, item, delta, promo, prepPortions]);

  useEffect(() => {
    if (!used) return;
    const t = setTimeout(() => void run(), 250);
    return () => clearTimeout(t);
  }, [run, used]);

  const o = res?.prediction.outcomes;
  const pct = res ? Math.round(Math.max(0, Math.min(1, res.prediction.confidence)) * 100) : 0;
  const stale = res && (res.prediction.outcomes.price_delta_pct != null) !== (dtype === "price.change");

  return (
    <Card
      title="What-if"
      sub={`Forecast check for ${WHATIF_DAY}`}
      className="whatif"
      right={<Tag title="POST /api/whatif runs the World Engine (forecast check) only. No ledger row, memory, event or cost is written.">Try-out only: saves nothing</Tag>}
    >
      <p className="sub whatif-lead">Try a change on the forecast check and see the modelled result. Nothing is saved, proposed or sent.</p>

      <div className="form">
        <label className="field">
          <span className="lbl">Outlet</span>
          <select value={used} onChange={(e) => setOutlet(e.target.value)} disabled={outlets.length === 0}>
            {outlets.length === 0 && <option value="">loading…</option>}
            {outlets.map((id) => <option key={id} value={id}>{placeName(id)}</option>)}
          </select>
        </label>
        <div className="field">
          <span className="lbl">Decision</span>
          <Segmented
            label="Decision type"
            value={dtype}
            onChange={setDtype}
            options={[
              { value: "price.change", label: "Price change" },
              { value: "prep.quantity", label: "Prep quantity" },
            ]}
          />
        </div>
        {dtype === "price.change" ? (
          <label className="field">
            <span className="lbl">Item</span>
            <select value={item} onChange={(e) => setItem(e.target.value as (typeof ITEMS)[number])}>
              {ITEMS.map((i) => <option key={i} value={i}>{humanize(i)}</option>)}
            </select>
          </label>
        ) : (
          <label className="field">
            <span className="lbl">Prep portions <span className="dim">(optional)</span></span>
            <input type="number" inputMode="numeric" min={0} placeholder="engine's choice" value={prepPortions} onChange={(e) => setPrepPortions(e.target.value)} />
          </label>
        )}
        <div className="field">
          <span className="lbl">Competitor promo</span>
          <Segmented
            label="Competitor promo running"
            value={promo ? "on" : "off"}
            onChange={(v) => setPromo(v === "on")}
            options={[
              { value: "off", label: "Off" },
              { value: "on", label: "On" },
            ]}
          />
        </div>
        {dtype === "price.change" && (
          <label className="field wide">
            <span className="lbl">
              Price change <span className="slider-v">{delta > 0 ? "+" : delta < 0 ? "−" : ""}{Math.abs(delta)}%</span>
            </span>
            <input type="range" min={-30} max={30} step={1} value={delta} onChange={(e) => setDelta(Number(e.target.value))} aria-label="Price change percent" />
            <span className="slider-ticks"><span>−30%</span><span>0</span><span>+30%</span></span>
          </label>
        )}
      </div>

      <div className={`whatif-out ${busy ? "busy" : ""}`} aria-live="polite">
        {err ? <p className="err">{err}</p> : !res || !o || stale ? <Empty>Simulating…</Empty> : (
          <>
            {dtype === "price.change" ? <PriceResult o={o} /> : <PrepResult o={o} />}
            <div className="conf" aria-label={`confidence ${pct}%`}>
              <div className="conf-l"><span>Confidence</span><b>{pct}%</b></div>
              <div className="bar"><div className="bar-f" style={{ width: `${pct}%` }} /></div>
            </div>
            <DriverChips drivers={res.drivers} />
            {res.prediction.assumptions.length > 0 && (
              <>
                <h3>Assumptions · {res.prediction.assumptions.length}</h3>
                <ul className="reasons small">{res.prediction.assumptions.slice(0, 4).map((a, i) => <li key={i}>{plainText(a)}</li>)}</ul>
                {res.prediction.assumptions.length > 4 && (
                  <details className="more">
                    <summary>{res.prediction.assumptions.length - 4} more assumptions</summary>
                    <ul className="reasons small">{res.prediction.assumptions.slice(4).map((a, i) => <li key={i}>{plainText(a)}</li>)}</ul>
                  </details>
                )}
              </>
            )}
            {res.prediction.rationale && <p className="sub" style={{ marginTop: 8 }}>{plainText(res.prediction.rationale)}</p>}
          </>
        )}
      </div>
    </Card>
  );
}
