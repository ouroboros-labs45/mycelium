"""SegmentDemandWorld: Monte Carlo segment-demand simulator for decision_types 'prep.quantity' and (see
pricing.py) 'price.change'.

Outcomes are PER-DAY AVERAGES over the horizon (horizon_days=1 is the usual prep case):
  portions_p10/p50/p90, waste_kg_if_prep_p50, stockout_prob, waste_cost_inr_if_prep_p50 (Hyderabad only),
  prep_portions (the prep level the waste/stockout numbers assume), capacity_portions.
No LLM here. `narrative` stays "" (text added later, never feeds numbers).
"""

from __future__ import annotations

import math
import random
import zlib
from dataclasses import dataclass, field
from datetime import date, timedelta

from mycelium.contracts import (DriverValue, Prediction, PredictionSource, SimDecision, SimulationResult,
                                StateSnapshot, new_id)
from mycelium.drivers.cache import location_of_outlet

from . import params as P

CALENDAR_FLAGS = ("calendar.feast", "calendar.party", "calendar.holiday", "calendar.public_holiday")
# drivers whose real/assumed status feeds confidence (calendar counts as one: all its flags must be real)
CONFIDENCE_DRIVERS = ("weather.tmax_c", "weather.rain_mm", "calendar", "ramadan.day", "cricket.ind_match",
                      "agmarknet.onion", "agmarknet.rice")


@dataclass
class DayCtx:
    day: date
    location: str
    tmax: float | None
    rain: float
    weekend: bool
    public_holiday: bool
    feast: bool
    party: bool
    ramadan: bool
    cricket_hour: float
    promo: bool
    supplier_delay: bool
    real: dict[str, bool] = field(default_factory=dict)
    why_assumed: dict[str, str] = field(default_factory=dict)


def _quantile(xs: list[float], q: float) -> float:
    s = sorted(xs)
    i = q * (len(s) - 1)
    lo, hi = int(math.floor(i)), int(math.ceil(i))
    return s[lo] + (s[hi] - s[lo]) * (i - lo)


def _temp_mult(t: float | None) -> float:
    if t is None:
        return 1.0
    m = 1 - P.HOT_LOSS_PER_C * max(t - P.HOT_ABOVE_C, 0) + P.COOL_GAIN_PER_C * max(P.COOL_BELOW_C - t, 0)
    return min(max(m, P.TEMP_MULT_BOUNDS[0]), P.TEMP_MULT_BOUNDS[1])


def seg_means(c: DayCtx, base: float, neutral: frozenset[str] = frozenset()) -> dict[str, tuple[float, float]]:
    """Expected (dine_in, delivery) portions per segment for one day. `neutral` switches drivers off (used
    for counterfactuals to find which drivers actually moved the number)."""
    on = lambda d: d not in neutral  # noqa: E731
    rain = c.rain if on("weather.rain_mm") else 0.0
    s = min(rain / P.RAIN_SATURATION_MM, 1.0)
    dine_f, del_f = 1 - P.RAIN_DINE_IN_LOSS * s, 1 + P.RAIN_DELIVERY_GAIN * s
    if on("platform.competitor_promo") and c.promo:
        del_f *= P.COMPETITOR_PROMO_DELIVERY_MULT
    tm = _temp_mult(c.tmax) if on("weather.tmax_c") else 1.0
    weekend = c.weekend and on("calendar.weekend")
    holiday = c.public_holiday and on("calendar.public_holiday") and not weekend
    feast = c.feast and on("calendar.feast")
    party = c.party and on("calendar.party")
    ram = c.ramadan and on("ramadan.day")
    expo = 0.0
    if on("cricket.ind_match") and c.cricket_hour > 0:
        expo = min(max((c.cricket_hour - P.CRICKET_EXPOSURE_FROM_HOUR) / P.CRICKET_EXPOSURE_SPAN, 0.0), 1.0)
    tilt = P.LOCATION_TILT.get(c.location, {})
    out = {}
    for sg in P.SEGMENTS:
        if sg.name in P.RAMADAN_ONLY and not ram:
            continue
        m = tm * tilt.get(sg.name, 1.0)
        if weekend:
            m *= sg.weekend
        elif holiday:
            m *= sg.holiday
        if feast:
            m *= sg.feast
        if party:
            m *= sg.party
        if ram and sg.name not in P.RAMADAN_ONLY:
            m *= sg.ramadan
        m *= 1 + (sg.cricket - 1) * expo
        vol = base * sg.share * m
        out[sg.name] = (vol * sg.dine_in * dine_f, vol * (1 - sg.dine_in) * del_f)
    return out


DRIVER_NAMES = ("weather.tmax_c", "weather.rain_mm", "calendar.weekend", "calendar.public_holiday", "calendar.feast",
                "calendar.party", "ramadan.day", "cricket.ind_match", "platform.competitor_promo")


def moved_drivers(ctxs: list[DayCtx], base: float) -> list[str]:
    """Counterfactual check: a driver is 'used' if switching it off moves total demand by >= MIN_EFFECT."""
    total = sum(sum(d + v for d, v in seg_means(c, base).values()) for c in ctxs)
    used = []
    for n in DRIVER_NAMES:
        alt = sum(sum(d + v for d, v in seg_means(c, base, frozenset({n})).values()) for c in ctxs)
        if total > 0 and abs(total - alt) / total >= P.MIN_EFFECT:
            used.append(n)
    return used


class SegmentDemandWorld:
    """WorldEngine implementation. Deterministic: same (seed, decision, state, horizon) -> same result."""

    def __init__(self, n_samples: int = 500, seed: int = 7, local_weekend: bool = False):
        # local_weekend (v0.3, opt-in): the weekend follows the location's country (UAE Fri/Sat, India Sat/Sun)
        self.n_samples, self.seed, self.local_weekend = n_samples, seed, local_weekend

    # ---- context from the state snapshot -------------------------------------------------------------
    def _contexts(self, decision: SimDecision, horizon: int, state: StateSnapshot):
        loc_state = state.outlets.get(decision.outlet_id, {})
        loc = loc_state.get("location") or location_of_outlet(decision.outlet_id)
        start = state.sim_time.date()
        idx: dict[tuple[str, date], DriverValue] = {}
        for v in state.drivers:
            if v.location in (loc, decision.outlet_id):
                prev = idx.get((v.driver, v.day))
                if prev is None or v.location == decision.outlet_id:  # outlet-specific beats city-wide
                    idx[(v.driver, v.day)] = v
        ctxs = []
        for k in range(horizon):
            d = start + timedelta(days=k)
            real, why = {}, {}

            def val(name, default, d=d, real=real, why=why):
                v = idx.get((name, d))
                if v is None:
                    why[name] = f"{name} missing from state for {d}: assumed {default}"
                    return default, False
                if not v.real:
                    why[name] = f"{name} on {d} = {v.value} {v.unit} is assumed ({v.source_ref})"
                return v.value, v.real

            tmax, r1 = val("weather.tmax_c", None)
            rain, r2 = val("weather.rain_mm", 0.0)
            flags, cal_real = {}, True
            for n in CALENDAR_FLAGS:
                flags[n], r = val(n, 0.0)
                cal_real &= r
            ram, r3 = val("ramadan.day", 0.0)
            cric, r4 = val("cricket.ind_match", 0.0)
            _, r5 = val("agmarknet.onion", 0.0)
            _, r6 = val("agmarknet.rice", 0.0)
            real = {"weather.tmax_c": r1, "weather.rain_mm": r2, "calendar": cal_real, "ramadan.day": r3,
                    "cricket.ind_match": r4, "agmarknet.onion": r5, "agmarknet.rice": r6}
            ctxs.append(DayCtx(day=d, location=loc, tmax=tmax, rain=rain, weekend=(d.weekday() in P.weekend_days(loc)) if self.local_weekend else d.weekday() >= 5,
                               public_holiday=bool(flags["calendar.public_holiday"] or flags["calendar.holiday"]),
                               feast=bool(flags["calendar.feast"]), party=bool(flags["calendar.party"]),
                               ramadan=bool(ram), cricket_hour=cric, promo=bool(loc_state.get("competitor_promo")),
                               supplier_delay=bool(loc_state.get("supplier_delay")), real=real, why_assumed=why))
        return ctxs, idx, loc_state

    def _seed_for(self, decision: SimDecision, horizon: int, start: date) -> int:
        key = f"{self.seed}|{decision.decision_type}|{decision.outlet_id}|{start}|{horizon}|{sorted(decision.knobs.items())}"
        return zlib.crc32(key.encode())

    # ---- main entry ----------------------------------------------------------------------------------
    def simulate(self, decision: SimDecision, horizon_days: int, state: StateSnapshot) -> SimulationResult:
        if decision.decision_type == "price.change":
            from .pricing import simulate_price_change  # late import: pricing builds on this module

            return simulate_price_change(self, decision, horizon_days, state)
        if decision.decision_type != "prep.quantity":
            raise ValueError(f"SegmentDemandWorld v0 models 'prep.quantity' and 'price.change', "
                             f"got {decision.decision_type!r}")
        horizon = max(int(horizon_days), 1)
        ctxs, idx, loc_state = self._contexts(decision, horizon, state)
        base = P.BASE_PORTIONS.get(decision.outlet_id, P.DEFAULT_BASE)
        assumptions = [
            f"Base volume {base:g} portions/day for {decision.outlet_id} is an assumed figure for a SYNTHETIC company"
            + ("" if decision.outlet_id in P.BASE_PORTIONS else " (outlet unknown: default used)"),
            "Segment shares and driver multipliers (weekend, holiday, feast, party, cricket, rain, heat, Ramadan) are "
            "modelled estimates, not fitted to real sales",
            f"Rain: dine-in -{P.RAIN_DINE_IN_LOSS:.0%} and delivery +{P.RAIN_DELIVERY_GAIN:.0%} at >= {P.RAIN_SATURATION_MM:g} mm (linear below)",
            "Cricket evening exposure = clamp((start hour IST - 12) / 7, 0, 1); matches starting before noon have none",
            f"A portion = {P.PORTION_KG} kg cooked; kitchen capacity = {P.CAPACITY_FACTOR} x base volume per day",
        ]
        n_real = {k: sum(c.real[k] for c in ctxs) / horizon for k in CONFIDENCE_DRIVERS}
        real_share = sum(n_real.values()) / len(CONFIDENCE_DRIVERS)
        for c in ctxs:
            assumptions += [w for w in c.why_assumed.values() if w not in assumptions]
        if loc_state.get("competitor_promo"):
            assumptions.append(f"Competitor promo flag set (rule agent, no data feed): delivery x{P.COMPETITOR_PROMO_DELIVERY_MULT}")
        if loc_state.get("supplier_delay"):
            assumptions.append(f"Supplier delay flag set (rule agent, no data feed): kitchen capacity x{P.SUPPLIER_DELAY_CAPACITY_MULT}")

        # deterministic means + which drivers moved the number
        means = [seg_means(c, base) for c in ctxs]
        used = moved_drivers(ctxs, base)

        sigma_c = P.SIGMA_COMMON + P.SIGMA_PER_ASSUMED * (1 - real_share)
        cap = base * P.CAPACITY_FACTOR * (P.SUPPLIER_DELAY_CAPACITY_MULT if loc_state.get("supplier_delay") else 1.0)
        prep_knob = decision.knobs.get("prep_portions")
        rng = random.Random(self._seed_for(decision, horizon, ctxs[0].day))
        seg_names = [s.name for s in P.SEGMENTS]
        # per sample: per-day demand
        demand_days: list[list[float]] = []
        seg_acc = {n: [[], []] for n in seg_names}  # per-sample mean dine, delivery
        for _ in range(self.n_samples):
            days, seg_s = [], {n: [0.0, 0.0] for n in seg_names}
            for m in means:
                zc = rng.gauss(0, sigma_c) - sigma_c**2 / 2
                tot = 0.0
                for n, (dine, deliv) in m.items():
                    z = math.exp(zc + rng.gauss(0, P.SIGMA_SEGMENT) - P.SIGMA_SEGMENT**2 / 2)
                    seg_s[n][0] += dine * z
                    seg_s[n][1] += deliv * z
                    tot += (dine + deliv) * z
                days.append(max(tot + rng.gauss(0, math.sqrt(max(tot, 1.0))), 0.0))  # Poisson-ish count noise
            demand_days.append(days)
            for n in seg_names:
                seg_acc[n][0].append(seg_s[n][0] / horizon)
                seg_acc[n][1].append(seg_s[n][1] / horizon)
        mean_per_sample = [sum(d) / horizon for d in demand_days]
        p10, p50, p90 = (_quantile(mean_per_sample, q) for q in (0.1, 0.5, 0.9))
        if prep_knob is None:
            prep = float(round(p50))
            assumptions.append(f"No prep_portions knob: waste/stockout computed for prep = round(p50 demand) = {prep:g}")
        else:
            prep = float(prep_knob)
        eff_prep = min(prep, cap)
        if prep > cap:
            assumptions.append(f"Prep {prep:g} exceeds kitchen capacity {cap:g}: capped (supplier delay)" if loc_state.get("supplier_delay")
                               else f"Prep {prep:g} exceeds assumed kitchen capacity {cap:g}: capped")
        waste_portions = [sum(max(eff_prep - x, 0.0) for x in d) / horizon for d in demand_days]
        stockout = sum(sum(x > eff_prep for x in d) / horizon for d in demand_days) / self.n_samples
        outcomes = {
            "portions_p10": round(p10, 1), "portions_p50": round(p50, 1), "portions_p90": round(p90, 1),
            "waste_kg_if_prep_p50": round(_quantile(waste_portions, 0.5) * P.PORTION_KG, 2),
            "stockout_prob": round(stockout, 3), "prep_portions": round(prep, 1), "capacity_portions": round(cap, 1),
        }
        if ctxs[0].location == "hyderabad":
            onion = idx.get(("agmarknet.onion", ctxs[0].day))
            rice = idx.get(("agmarknet.rice", ctxs[0].day))
            if onion and rice:
                per_portion = P.ONION_KG_PER_PORTION * onion.value + P.RICE_KG_PER_PORTION * rice.value + P.OTHER_INR_PER_PORTION
                outcomes["waste_cost_inr_if_prep_p50"] = round(_quantile(waste_portions, 0.5) * per_portion, 1)
                used += ["agmarknet.onion", "agmarknet.rice"]
                assumptions.append(f"Input cost/portion = {P.ONION_KG_PER_PORTION} kg onion + {P.RICE_KG_PER_PORTION} kg rice + INR {P.OTHER_INR_PER_PORTION:g} other (assumed recipe)")
        if loc_state.get("supplier_delay"):
            used.append("platform.supplier_delay")
        rel_width = (p90 - p10) / max(p50, 1.0)
        confidence = min(max(1 - rel_width, 0.0), 1.0) * (0.4 + 0.6 * real_share)
        segments = {n: {"portions_p50": round(_quantile([a + b for a, b in zip(*seg_acc[n])], 0.5), 1),
                        "dine_in_p50": round(_quantile(seg_acc[n][0], 0.5), 1),
                        "delivery_p50": round(_quantile(seg_acc[n][1], 0.5), 1)}
                    for n in seg_names if any(n in m for m in means)}
        seed = self._seed_for(decision, horizon, ctxs[0].day)
        pred = Prediction(source=PredictionSource.WORLD, outcomes=outcomes, confidence=round(confidence, 3),
                          horizon_days=horizon, drivers_used=used, assumptions=assumptions,
                          rationale=f"{self.n_samples} Monte Carlo runs of 5-segment demand; outcomes are per-day averages over the horizon; "
                                    f"{real_share:.0%} of tracked drivers are real")
        return SimulationResult(id=new_id("sim"), prediction=pred, segments=segments, n_samples=self.n_samples,
                                seed=seed, narrative="")
