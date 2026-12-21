"""HeldOutDemandGroundTruth: 'what really happened' for the synthetic company.

A separate generative process from the world engine (log-linear negative binomial, day-of-week table,
log-rain and quadratic-temperature responses, random external shocks). It reads the OBSERVED weather series
(what actually fell/was recorded), where the world engine only sees forecasts. Deterministic per
(seed, outlet, day): asking twice about the same day returns the same actuals, and the prep knob never
changes demand. Must not import mycelium.world.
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

    def observe(self, decision: SimDecision, day: date):
        if decision.decision_type != "prep.quantity":
            raise ValueError(f"ground truth only generates 'prep.quantity', got {decision.decision_type!r}")
        loc = location_of_outlet(decision.outlet_id)
        rng = random.Random(zlib.crc32(f"{self.seed}|{decision.outlet_id}|{day}".encode()))
        level = G.LEVEL.get(decision.outlet_id, G.DEFAULT_LEVEL)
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
        demand = _poisson_like(rng, lam)
        values = {"portions": float(demand)}
        prep = decision.knobs.get("prep_portions")
        if prep is not None:
            values["sold_if_prep"] = float(min(demand, prep))
            values["waste_kg_if_prep"] = round(max(prep - demand, 0.0) * G.PORTION_KG, 2)
            values["stockout"] = float(demand > prep)
        return Outcome(source=OutcomeSource.GROUND_TRUTH_GENERATOR, values=values,
                       observed_at=datetime.combine(day, time(23, 0), tzinfo=IST), external_shocks=shocks,
                       note=f"{self.name}: observed weather (rain {rain:g} mm, tmax {tmax:g} C)")
