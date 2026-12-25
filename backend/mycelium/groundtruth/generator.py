"""HeldOutDemandGroundTruth: 'what really happened' for the synthetic company.

A separate generative process from the world engine (log-linear negative binomial, day-of-week table,
log-rain and quadratic-temperature responses, random external shocks). It reads the OBSERVED weather series
(what actually fell/was recorded), where the world engine only sees forecasts. Deterministic per
(seed, outlet, day): asking twice about the same day returns the same actuals, and the prep knob never
changes demand. 'price.change' (see pricing.py) layers a separate kinked, reference-price response on the same
actual day. Must not import mycelium.world.
"""

from __future__ import annotations

import math
import random
import zlib
from datetime import date, datetime, time, timedelta, timezone

from mycelium.contracts import Outcome, OutcomeSource, SimDecision
from mycelium.drivers import CompositeFeed
from mycelium.drivers.cache import location_of_outlet

from . import params as G
from . import pricing

IST = timezone(timedelta(hours=5, minutes=30))


def _poisson_like(rng: random.Random, lam: float) -> float:
    return max(round(rng.gauss(lam, math.sqrt(max(lam, 1.0)))), 0)


class HeldOutDemandGroundTruth:
    name = "heldout_nb_loglinear_v0"

    def __init__(self, seed: int = 20261221, feed=None):
        self.seed = seed
        self.feed = feed or CompositeFeed("observed")

    def _val(self, driver: str, loc: str, day: date, default: float = 0.0) -> float:
        rows = self.feed.get(driver, loc, day, day)
        return rows[0].value if rows else default

    def _day(self, outlet_id: str, day: date):
        """The day's realised total biryani demand: (demand, shocks, rain, tmax, location). Independent of any
        decision knob (prep or price), so every decision about the same outlet-day sees the same actuals."""
        loc = location_of_outlet(outlet_id)
        rng = random.Random(zlib.crc32(f"{self.seed}|{outlet_id}|{day}".encode()))
        level = G.LEVEL.get(outlet_id, G.DEFAULT_LEVEL)
        eta = math.log(level) + math.log(G.DOW[loc][day.weekday()])
        rain = self._val("weather.rain_mm", loc, day)
        tmax = self._val("weather.tmax_c", loc, day, G.TEMP_OPT_C)
        eta += G.BETA_LOG_RAIN * math.log1p(rain) + G.BETA_TEMP_QUAD * (tmax - G.TEMP_OPT_C) ** 2
        if self._val("calendar.feast", loc, day):
            eta += G.FEAST
        if self._val("calendar.party", loc, day):
            eta += G.PARTY
        if self._val("calendar.public_holiday", loc, day) and day.weekday() < 5:
            eta += G.HOLIDAY_WEEKDAY
        if self._val("ramadan.day", loc, day):
            eta += G.RAMADAN
        start = self._val("cricket.ind_match", loc, day)
        if start >= 17:
            eta += G.CRICKET_NIGHT
        elif start >= 12:
            eta += G.CRICKET_DAY_NIGHT
        shocks = []
        if rain >= G.HEAVY_RAIN_MM:
            eta += G.EFFECT_HEAVY_RAIN
            shocks.append("heavy_rain")
        if rng.random() < G.P_PLATFORM_OUTAGE:
            eta += G.EFFECT_PLATFORM_OUTAGE
            shocks.append("platform_outage")
        if rng.random() < G.P_LOCAL_EVENT:
            eta += G.EFFECT_LOCAL_EVENT
            shocks.append("local_event")
        mu = math.exp(eta)
        lam = rng.gammavariate(G.NB_DISPERSION, mu / G.NB_DISPERSION)  # NB = gamma-mixed Poisson
        return _poisson_like(rng, lam), shocks, rain, tmax, loc

    def observe(self, decision: SimDecision, day: date):
        if decision.decision_type == "price.change":
            return self._observe_price(decision, day)
        if decision.decision_type != "prep.quantity":
            raise ValueError(f"ground truth generates 'prep.quantity' and 'price.change', got {decision.decision_type!r}")
        demand, shocks, rain, tmax, _ = self._day(decision.outlet_id, day)
        values = {"portions": float(demand)}
        prep = decision.knobs.get("prep_portions")
        if prep is not None:
            values["sold_if_prep"] = float(min(demand, prep))
            values["waste_kg_if_prep"] = round(max(prep - demand, 0.0) * G.PORTION_KG, 2)
            values["stockout"] = float(demand > prep)
        return Outcome(source=OutcomeSource.GROUND_TRUTH_GENERATOR, values=values,
                       observed_at=datetime.combine(day, time(23, 0), tzinfo=IST), external_shocks=shocks,
                       note=f"{self.name}: observed weather (rain {rain:g} mm, tmax {tmax:g} C)")

    def _observe_price(self, decision: SimDecision, day: date):
        item_id, delta = pricing.parse_knobs(decision.knobs)
        demand, shocks, rain, tmax, loc = self._day(decision.outlet_id, day)
        if loc != "hyderabad":
            raise ValueError("ground truth price.change is generated for Hyderabad outlets only (INR menu)")
        promo_rng = random.Random(zlib.crc32(f"{self.seed}|promo|{decision.outlet_id}|{day}".encode()))
        forced = decision.knobs.get("competitor_promo")
        promo = bool(forced) if forced is not None else promo_rng.random() < G.P_COMPETITOR_PROMO
        if promo:
            shocks = [*shocks, "competitor_promo"]
        onion = self._val("agmarknet.onion", loc, day, G.DEFAULT_ONION_INR_KG)
        rice = self._val("agmarknet.rice", loc, day, G.DEFAULT_RICE_INR_KG)
        res = pricing.price_outcome(self.seed, decision.outlet_id, day, demand, item_id, delta, promo, onion, rice)
        return Outcome(source=OutcomeSource.GROUND_TRUTH_GENERATOR, values=res,
                       observed_at=datetime.combine(day, time(23, 0), tzinfo=IST), external_shocks=shocks,
                       note=f"{self.name}: {item_id} {delta:+g}% price; two-pool kinked response around a competitor "
                            f"reference price; observed weather (rain {rain:g} mm, tmax {tmax:g} C)")
