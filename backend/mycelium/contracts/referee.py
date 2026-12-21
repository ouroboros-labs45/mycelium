"""Referee: independent scorer. Logs both predictions BEFORE the outcome, scores after.

Honest limits (shown in the UI): it only sees the outcome of the action actually taken (bandit
problem), external shocks are recorded and such samples are flagged, and sample counts are shown.
"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol, runtime_checkable

from pydantic import Field

from .common import Model
from .decision import Outcome, OutcomeSource, Prediction

ALLOWED_OUTCOME_SOURCES = {OutcomeSource.GROUND_TRUTH_GENERATOR, OutcomeSource.REAL_SERIES,
                           OutcomeSource.OWNER_REPORTED, OutcomeSource.ARITHMETIC}


class ScoreRow(Model):
    decision_type: str
    sample_count: int
    shocked_count: int  # samples with external shocks (reported, excluded from win_rate by default)
    llm_mae: float | None
    world_mae: float | None
    world_win_rate: float | None  # share of pairs where world was closer
    window_start: datetime | None = None
    window_end: datetime | None = None


class Scoreboard(Model):
    rows: dict[str, ScoreRow] = Field(default_factory=dict)  # decision_type -> row

    def row(self, decision_type: str) -> ScoreRow | None:
        return self.rows.get(decision_type)


@runtime_checkable
class Referee(Protocol):
    def log_predictions(self, decision_id: str, decision_type: str, llm_pred: Prediction | None,
                        sim_pred: Prediction | None) -> None:
        """Must be called before record_outcome for the same decision (pre-registration)."""
        ...

    def record_outcome(self, decision_id: str, outcome: Outcome) -> None:
        """Rejects outcomes whose source is not in ALLOWED_OUTCOME_SOURCES."""
        ...

    def scoreboard(self, decision_type: str | None = None, *, since: datetime | None = None,
                   include_shocked: bool = False) -> Scoreboard: ...
