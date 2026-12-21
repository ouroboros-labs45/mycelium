"""World Engine (calibrated business simulator), its real drivers, and the SEPARATE ground truth.

Hard rule (friend-a): the Referee's actual outcomes never come from WorldEngine code or params.
GroundTruth implementations live in a different package (mycelium.groundtruth) with their own params,
and are fed held-out real series. A test enforces the two packages don't import each other.
"""

from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum
from typing import Protocol, runtime_checkable

from pydantic import Field

from .common import Model
from .decision import Outcome, Prediction


class DriverKind(StrEnum):
    MANDI_PRICE = "mandi_price"  # Agmarknet: onion, rice, ...
    WEATHER = "weather"
    RAMADAN = "ramadan"  # iftar / prayer times
    FESTIVAL = "festival"
    CRICKET = "cricket"
    PLATFORM = "platform"  # Swiggy/Zomato promos, outages (assumed unless sourced)


class DriverValue(Model):
    """One observation of a real local signal. `real=False` means assumed; the UI labels it."""

    driver: str  # "agmarknet.onion.hyderabad", "weather.rain_mm.hyderabad", "cricket.ind_match"
    kind: DriverKind
    location: str  # "hyderabad" | "dubai" | outlet id
    day: date
    value: float
    unit: str
    real: bool
    source_ref: str  # URL/dataset id + retrieval date


class StateSnapshot(Model):
    """What the sim starts from: per-outlet state as of sim_time."""

    company_id: str
    sim_time: datetime
    outlets: dict[str, dict] = Field(default_factory=dict)  # outlet id -> {"menu_prices":..., "stock":...}
    drivers: list[DriverValue] = Field(default_factory=list)


class SimDecision(Model):
    """The decision as the sim sees it: a type plus numeric knobs."""

    decision_type: str  # "prep.quantity", "pricing.change", "procurement.buy"
    outlet_id: str
    knobs: dict[str, float] = Field(default_factory=dict)  # {"biryani_portions": 400} or {"price_delta_pct": 5}


class SimulationResult(Model):
    id: str
    prediction: Prediction  # source=WORLD; outcomes, confidence, drivers_used, assumptions
    segments: dict[str, dict[str, float]] = Field(default_factory=dict)  # segment -> outcome breakdown
    n_samples: int = 1  # Monte Carlo runs behind the confidence
    seed: int | None = None
    narrative: str = ""  # optional LLM text; never feeds the numbers


@runtime_checkable
class DriverFeed(Protocol):
    def get(self, driver: str, location: str, start: date, end: date) -> list[DriverValue]: ...


@runtime_checkable
class WorldEngine(Protocol):
    def simulate(self, decision: SimDecision, horizon_days: int, state: StateSnapshot) -> SimulationResult: ...


@runtime_checkable
class GroundTruth(Protocol):
    """Separate generator of 'what really happened' for the synthetic company. NOT the WorldEngine."""

    name: str

    def observe(self, decision: SimDecision, day: date) -> Outcome:
        """Outcome.source must be GROUND_TRUTH_GENERATOR or REAL_SERIES; shocks listed explicitly."""
        ...
