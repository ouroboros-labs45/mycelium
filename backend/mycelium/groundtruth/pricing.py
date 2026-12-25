"""Held-out price-response process for ground truth 'price.change'. Must not import mycelium.world.

Different structure from the world engine's constant-elasticity segment model:
  * two customer pools (app browsers: Swiggy/Zomato, who compare listings; regulars: direct/dine-in habit)
  * demand reacts to the price relative to a competitor REFERENCE price (reference-price effect), not to
    the % change itself: the same +10% hurts more on an item already priced above the market
  * a tolerance band (a price slightly above the reference goes unnoticed), then a linear penalty, then a
    steeper one past a kink (the "too expensive" cliff)
  * a weaker, capped response to cuts (loss aversion; deep discounts do not keep paying)
The response is calibrated so that at the current menu price demand equals the day's actual demand.
"""

from __future__ import annotations

import math
import random
import zlib
from datetime import date

from . import params as G


def parse_knobs(knobs: dict[str, float]) -> tuple[str, float]:
    if "item_index" not in knobs or "price_delta_pct" not in knobs:
        raise ValueError("price.change needs knobs item_index and price_delta_pct")
    n, delta = knobs["item_index"], float(knobs["price_delta_pct"])
    if n != int(n) or not 0 <= int(n) < len(G.PRICE_ITEMS):
        raise ValueError(f"item_index {n!r} out of range 0..{len(G.PRICE_ITEMS) - 1}")
    if not math.isfinite(delta) or abs(delta) > G.MAX_ABS_PRICE_DELTA_PCT:
        raise ValueError(f"price_delta_pct must be within +/-{G.MAX_ABS_PRICE_DELTA_PCT:g}, got {delta!r}")
    return G.PRICE_ITEMS[int(n)], delta


def _penalty(price: float, ref: float, pool: tuple, promo: bool) -> float:
    """Log-demand penalty of charging `price` against the reference (higher = fewer sales)."""
    _, tol, slope, kink, extra, gain, cap = pool
    x = math.log(price / ref)
    if promo and pool is G.PRICE_POOLS["app_browsers"]:
        tol -= G.PROMO_TOLERANCE_CUT
    pen = slope * max(x - tol, 0.0) + extra * max(x - kink, 0.0)
    pen -= gain * min(max(-G.BAND_BELOW_REF - x, 0.0), cap)
    return pen


def multiplier(item_id: str, delta_pct: float, promo: bool) -> float:
    """Demand multiplier for the item vs charging today's menu price (weighted over the two pools)."""
    menu, ref = G.PRICE_ITEM[item_id][:2]
    new = menu * (1 + delta_pct / 100)
    out = 0.0
    for pool in G.PRICE_POOLS.values():
        m = math.exp(-(_penalty(new, ref, pool, promo) - _penalty(menu, ref, pool, promo)))
        if promo and pool is G.PRICE_POOLS["app_browsers"]:
            m *= G.PROMO_APP_DEMAND_MULT
        out += pool[0] * m
    return out


def price_outcome(seed: int, outlet_id: str, day: date, day_demand: float, item_id: str, delta_pct: float,
                  promo: bool, onion_inr_kg: float, rice_inr_kg: float) -> dict[str, float]:
    menu, _, mix, _is_side, rice_kg, onion_kg, other = G.PRICE_ITEM[item_id]
    price = menu * (1 + delta_pct / 100)
    # item noise is seeded by (outlet, day, item) only: the realised mix and count noise do not move with the price
    rng = random.Random(zlib.crc32(f"{seed}|price|{outlet_id}|{day}|{item_id}".encode()))
    expect = day_demand * mix * math.exp(rng.gauss(0, G.SIGMA_ITEM_MIX) - G.SIGMA_ITEM_MIX**2 / 2)
    mu = expect * multiplier(item_id, delta_pct, promo)
    z = rng.gauss(0, 1)
    portions = float(max(round(mu + math.sqrt(max(mu, 1.0)) * z), 0))
    unit_cost = rice_kg * rice_inr_kg + onion_kg * onion_inr_kg + other
    return {"portions": portions, "revenue_inr": round(portions * price, 2),
            "gross_margin_inr": round(portions * (price - unit_cost), 2), "price_inr": round(price, 2),
            "unit_cost_inr": round(unit_cost, 2)}
