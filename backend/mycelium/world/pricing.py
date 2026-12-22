"""World Engine, decision_type 'price.change': what happens to ONE menu item when its price moves.

knobs (SimDecision.knobs is dict[str, float], so the item is passed as an index):
  item_index          index into params.ITEMS (use `item_index_of("chicken_dum")`)
  price_delta_pct     -30 .. +30
  competitor_promo    optional, 1.0/0.0: forces the competitor-promo rule agent on/off (default: outlet state)

Per segment, channel (dine-in / delivery) and day: q1 = q0 * (1 + delta)^eps, a constant-elasticity response with
ASSUMED eps per segment (params.SEGMENT_ELASTICITY). Baseline and new price are run on the SAME random draws, so the
deltas are not Monte Carlo noise. Outcomes are PER-DAY AVERAGES over the horizon, same as prep.quantity:
  portions_p10/p50/p90 (at the new price), baseline_portions_p50, portions_delta_p50,
  revenue_inr_p50, baseline_revenue_inr_p50, revenue_delta_inr_p50,
  gross_margin_inr_p50, baseline_gross_margin_inr_p50, gross_margin_delta_inr_p50,
  price_inr, baseline_price_inr, unit_cost_inr, margin_per_portion_inr, baseline_margin_per_portion_inr,
  other_items_portions_delta_p50, other_items_margin_delta_inr_p50, net_gross_margin_delta_inr_p50 (cannibalisation).
Revenue = menu price x portions (before GST and platform commission); gross margin = revenue - input cost, where
input cost = rice and onion at the day's mandi price (real if the feed is real, else assumed) + an assumed 'other'.
Sales are demand-driven (assumes the kitchen prepped enough). No LLM here; `narrative` stays "".
"""

from __future__ import annotations

import math
import random
import zlib

from mycelium.contracts import Prediction, PredictionSource, SimDecision, SimulationResult, StateSnapshot, new_id

from . import params as P
from .engine import CONFIDENCE_DRIVERS, DayCtx, _quantile, moved_drivers, seg_means

ITEM_BY_ID = {i.id: i for i in P.ITEMS}


def _slug(s: str) -> str:
    return "_".join("".join(ch if ch.isalnum() else " " for ch in s.lower()).split())


def item_index_of(item: str) -> int:
    """'chicken_dum' (or the menu name, 'Chicken Dum Biryani') -> index into params.ITEMS. ValueError if unknown."""
    key = _slug(item)
    for n, it in enumerate(P.ITEMS):
        if key in (it.id, _slug(it.label)):
            return n
    raise ValueError(f"unknown menu item {item!r}; choose one of {', '.join(P.ITEM_IDS)}")


def _unit_cost(item: P.MenuItem, onion_kg_price: float, rice_kg_price: float) -> float:
    return item.rice_kg * rice_kg_price + item.onion_kg * onion_kg_price + item.other_inr


def _elasticity(seg: str, item: P.MenuItem, c: DayCtx, delivery: bool, promo: bool) -> float:
    e = P.SEGMENT_ELASTICITY[seg] * item.elasticity_mult
    if c.feast or c.ramadan:
        e *= P.FESTIVAL_ELASTICITY_MULT.get(seg, 1.0)
    if delivery:
        e *= P.DELIVERY_ELASTICITY_MULT * (P.PROMO_DELIVERY_ELASTICITY_MULT if promo else 1.0)
    return e


def simulate_price_change(world, decision: SimDecision, horizon_days: int, state: StateSnapshot) -> SimulationResult:
    knobs = decision.knobs
    if "item_index" not in knobs or "price_delta_pct" not in knobs:
        raise ValueError("price.change needs knobs item_index (see item_index_of) and price_delta_pct")
    n_item = knobs["item_index"]
    if n_item != int(n_item) or not 0 <= int(n_item) < len(P.ITEMS):
        raise ValueError(f"item_index {n_item!r} out of range 0..{len(P.ITEMS) - 1}")
    item = P.ITEMS[int(n_item)]
    delta = float(knobs["price_delta_pct"])
    if not math.isfinite(delta) or abs(delta) > P.MAX_ABS_PRICE_DELTA_PCT:
        raise ValueError(f"price_delta_pct must be within +/-{P.MAX_ABS_PRICE_DELTA_PCT:g}, got {delta!r}")
    horizon = max(int(horizon_days), 1)
    ctxs, idx, loc_state = world._contexts(decision, horizon, state)
    if ctxs[0].location != "hyderabad":
        raise ValueError("price.change v0 is modelled for Hyderabad outlets only (menu prices and costs are INR)")
    promo_knob = knobs.get("competitor_promo")
    if promo_knob is not None:
        for c in ctxs:
            c.promo = bool(promo_knob)
    promo = ctxs[0].promo

    base = P.BASE_PORTIONS.get(decision.outlet_id, P.DEFAULT_BASE)
    menu_price = (loc_state.get("menu_prices") or {}).get(item.id)
    base_price = float(menu_price) if menu_price is not None else item.price_inr
    new_price = base_price * (1 + delta / 100)
    mult = 1 + delta / 100

    # input costs: mandi rice/onion per day (real if the feed says so), averaged over the horizon
    onion = [idx.get(("agmarknet.onion", c.day)) for c in ctxs]
    rice = [idx.get(("agmarknet.rice", c.day)) for c in ctxs]
    have_mandi = all(onion) and all(rice)
    onion_kg = sum(v.value for v in onion) / horizon if have_mandi else 25.0
    rice_kg = sum(v.value for v in rice) / horizon if have_mandi else 48.0
    unit_cost = _unit_cost(item, onion_kg, rice_kg)
    others = [i for i in P.ITEMS if i.group == "biryani" and i.id != item.id] if item.group == "biryani" else []
    other_share = sum(i.share for i in others)
    other_margin = (sum(i.share * (i.price_inr - _unit_cost(i, onion_kg, rice_kg)) for i in others) / other_share
                    if others else 0.0)
    other_price = (sum(i.share * i.price_inr for i in others) / other_share) if others else 0.0

    # ---- assumptions: everything not grounded in data ----------------------------------------------
    real_share = sum(sum(c.real[k] for c in ctxs) / horizon for k in CONFIDENCE_DRIVERS) / len(CONFIDENCE_DRIVERS)
    assumptions = [
        f"Base volume {base:g} biryani portions/day for {decision.outlet_id} is assumed for a SYNTHETIC company"
        + ("" if decision.outlet_id in P.BASE_PORTIONS else " (outlet unknown: default used)"),
        f"{item.label} sells for INR {base_price:g}" + (" (from outlet state)" if menu_price is not None else " (seed menu)")
        + (f" and is {item.share:.0%} of biryani volume (assumed mix)" if item.group == "biryani"
           else f"; sold with {item.share:.0%} of biryani portions (assumed attach rate)"),
        "Price elasticities are ASSUMED, not fitted: there is no price history to estimate them from. "
        "Own-price elasticity by segment: " + ", ".join(f"{k} {v:g}" for k, v in P.SEGMENT_ELASTICITY.items())
        + " (students most elastic: pocket money, compare listings; office lunch sticky: habit/subsidy; "
          "iftar crowd low: fixed-time meal). Response form: q1 = q0 x (1 + delta)^elasticity",
        f"Item factor on elasticity for {item.label}: x{item.elasticity_mult:g} ({item.why})",
        f"Delivery elasticity x{P.DELIVERY_ELASTICITY_MULT:g} (rivals one swipe away)"
        + (f", further x{P.PROMO_DELIVERY_ELASTICITY_MULT:g} while a competitor promo is on" if promo else ""),
        "On feast and Ramadan days |elasticity| shrinks: " + ", ".join(f"{k} x{v:g}" for k, v in P.FESTIVAL_ELASTICITY_MULT.items()),
        f"Per-run elasticity uncertainty: each Monte Carlo run scales every segment's elasticity by N(1, {P.SIGMA_ELASTICITY:g})",
        f"Confidence is x{P.ASSUMED_ELASTICITY_CONFIDENCE:g} because elasticities are assumed, and shrinks further for "
        f"bigger moves (x(1 - {P.EXTRAPOLATION_PENALTY:g} x (|delta|/{P.MAX_ABS_PRICE_DELTA_PCT:g})^1.5)): large changes extrapolate",
        "Segment shares and driver multipliers (weekend, holiday, feast, party, cricket, rain, heat, Ramadan) are "
        "modelled estimates, not fitted to real sales",
        f"Input cost per {item.label} portion = {item.rice_kg:g} kg rice + {item.onion_kg:g} kg onion at the mandi price "
        f"+ INR {item.other_inr:g} other (assumed recipe). Revenue is menu price x portions, before GST and platform "
        "commission; gross margin = revenue - input cost",
        "Portions are demand-driven: assumes the kitchen prepped enough (no capacity or stock-out cap in this what-if)",
    ]
    if not have_mandi:
        assumptions.append("Mandi prices missing from state: onion INR 25/kg and rice INR 48/kg assumed")
    if others:
        assumptions.append(
            f"Cannibalisation: {P.RECAPTURE_SHARE:.0%} of the portions {item.id} loses (gains) show up on (come from) the "
            "other biryanis, split by their share (assumed); sides are not affected")
    else:
        assumptions.append("Side items are modelled alone: no substitution to biryani and no attach-rate knock-on")
    for c in ctxs:
        assumptions += [w for w in c.why_assumed.values() if w not in assumptions]
    if promo:
        assumptions.append(f"Competitor promo flag on (rule agent, no data feed): delivery x{P.COMPETITOR_PROMO_DELIVERY_MULT}")

    means = [seg_means(c, base) for c in ctxs]  # biryani volume (all items); the item takes its share
    used = moved_drivers(ctxs, base)
    if have_mandi:
        used += ["agmarknet.onion", "agmarknet.rice"]
    if promo and "platform.competitor_promo" not in used:
        used.append("platform.competitor_promo")

    # ---- Monte Carlo on shared draws: baseline vs new price ----------------------------------------
    seed = zlib.crc32(f"{world.seed}|price|{decision.outlet_id}|{ctxs[0].day}|{horizon}|{item.id}|{delta:g}|{promo}".encode())
    rng = random.Random(seed)
    sigma_c = P.SIGMA_COMMON + P.SIGMA_PER_ASSUMED * (1 - real_share)
    seg_names = [s.name for s in P.SEGMENTS]
    q_base, q_new, other_dq = [], [], []
    seg_new = {n: [] for n in seg_names}
    for _ in range(world.n_samples):
        em = {n: max(rng.gauss(1.0, P.SIGMA_ELASTICITY), 0.2) for n in seg_names}
        t0 = t1 = 0.0
        s1 = dict.fromkeys(seg_names, 0.0)
        for c, m in zip(ctxs, means):
            zc = rng.gauss(0, sigma_c) - sigma_c**2 / 2
            d0 = d1 = 0.0
            for n, (dine, deliv) in m.items():
                z = math.exp(zc + rng.gauss(0, P.SIGMA_SEGMENT) - P.SIGMA_SEGMENT**2 / 2) * item.share
                for vol, is_del in ((dine, False), (deliv, True)):
                    q0 = vol * z
                    q1 = q0 * mult ** (_elasticity(n, item, c, is_del, promo) * em[n])
                    d0 += q0
                    d1 += q1
                    s1[n] += q1
            e = rng.gauss(0, math.sqrt(max(d0, 1.0)))  # same count noise on both: it is not a price effect
            t0 += max(d0 + e, 0.0)
            t1 += max(d1 + e, 0.0)
        q_base.append(t0 / horizon)
        q_new.append(t1 / horizon)
        other_dq.append(-P.RECAPTURE_SHARE * (t1 - t0) / horizon if others else 0.0)
        for n in seg_names:
            seg_new[n].append(s1[n] / horizon)

    margin_new, margin_base = new_price - unit_cost, base_price - unit_cost
    rev_new = [q * new_price for q in q_new]
    rev_base = [q * base_price for q in q_base]
    gm_new = [q * margin_new for q in q_new]
    gm_base = [q * margin_base for q in q_base]
    other_gm = [dq * other_margin for dq in other_dq]
    net_gm = [a - b + o for a, b, o in zip(gm_new, gm_base, other_gm)]
    p10, p50, p90 = (_quantile(q_new, q) for q in (0.1, 0.5, 0.9))
    b50 = _quantile(q_base, 0.5)
    r50, rb50 = _quantile(rev_new, 0.5), _quantile(rev_base, 0.5)
    g50, gb50 = _quantile(gm_new, 0.5), _quantile(gm_base, 0.5)

    rel_width = (p90 - p10) / max(p50, 1.0)
    confidence = (min(max(1 - rel_width, 0.0), 1.0) * (0.4 + 0.6 * real_share) * P.ASSUMED_ELASTICITY_CONFIDENCE
                  * (1 - P.EXTRAPOLATION_PENALTY * (abs(delta) / P.MAX_ABS_PRICE_DELTA_PCT) ** 1.5))
    outcomes = {
        "price_delta_pct": round(delta, 2), "price_inr": round(new_price, 2), "baseline_price_inr": round(base_price, 2),
        "unit_cost_inr": round(unit_cost, 2),
        "margin_per_portion_inr": round(margin_new, 2), "baseline_margin_per_portion_inr": round(margin_base, 2),
        "portions_p10": round(p10, 1), "portions_p50": round(p50, 1), "portions_p90": round(p90, 1),
        "baseline_portions_p50": round(b50, 1), "portions_delta_p50": round(p50 - b50, 1),
        "revenue_inr_p50": round(r50, 1), "baseline_revenue_inr_p50": round(rb50, 1),
        "revenue_delta_inr_p50": round(r50 - rb50, 1),
        "gross_margin_inr_p50": round(g50, 1), "baseline_gross_margin_inr_p50": round(gb50, 1),
        "gross_margin_delta_inr_p50": round(g50 - gb50, 1),
        "other_items_portions_delta_p50": round(_quantile(other_dq, 0.5), 1),
        "other_items_margin_delta_inr_p50": round(_quantile(other_gm, 0.5), 1),
        "net_gross_margin_delta_inr_p50": round(_quantile(net_gm, 0.5), 1),
    }
    if others:
        outcomes["other_items_avg_price_inr"] = round(other_price, 2)
    segments = {n: {"portions_p50": round(_quantile(seg_new[n], 0.5), 1)} for n in seg_names if any(n in m for m in means)}
    pred = Prediction(
        source=PredictionSource.WORLD, outcomes=outcomes, confidence=round(min(max(confidence, 0.0), 1.0), 3),
        horizon_days=horizon, drivers_used=used, assumptions=assumptions,
        rationale=f"{world.n_samples} Monte Carlo runs: {item.label} {delta:+g}% (INR {base_price:g} -> {new_price:.0f}) at "
                  f"{decision.outlet_id}; baseline and new price share the same draws; outcomes are per-day averages over the "
                  f"horizon; {real_share:.0%} of tracked drivers are real, elasticities are assumed")
    return SimulationResult(id=new_id("sim"), prediction=pred, segments=segments, n_samples=world.n_samples,
                            seed=seed, narrative="")


__all__ = ["item_index_of", "simulate_price_change"]
