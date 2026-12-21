"""Router: per decision type, who do we trust, the LLM or the World Engine?"""

from __future__ import annotations

from enum import StrEnum
from typing import Protocol, runtime_checkable

from .common import Model
from .decision import Prediction, PredictionSource
from .referee import Scoreboard


class RouteMode(StrEnum):
    LLM_ONLY = "llm_only"  # no sim for this type yet
    SHADOW = "shadow"  # both run, LLM acts, world logged (default start)
    WORLD_PRIMARY = "world_primary"  # world acts, LLM logged


class RouteDecision(Model):
    decision_type: str
    selected: PredictionSource
    mode: RouteMode
    explored: bool = False  # True if this pick was an exploration on a small safe decision
    rationale: str


class RouterParams(Model):
    promote_min_samples: int = 20  # per decision type
    promote_min_win_rate: float = 0.6  # world closer than LLM in >= 60% of scored pairs
    demote_win_rate: float = 0.45  # hysteresis: drop back below 45%
    explore_rate: float = 0.1  # only on decisions PolicyGuard marked reversible + under the small-amount line
    explore_max_amount_inr: float = 2000.0


@runtime_checkable
class Router(Protocol):
    def route(
        self,
        decision_type: str,
        llm_pred: Prediction | None,
        sim_pred: Prediction | None,
        scoreboard: Scoreboard,
        *,
        safe_to_explore: bool = False,
    ) -> RouteDecision: ...
