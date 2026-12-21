"""Decisions, predictions, outcomes and the cost meter. Feeds the decision ledger, cost meter and replay."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Protocol, runtime_checkable

from pydantic import Field, field_validator

from .common import Model, Money


class ProposedAction(Model):
    """What a cell wants to do. PolicyGuard reads ONLY this + the cell + the config."""

    kind: str  # e.g. "payout.raise_dispute", "prep.set_quantities", "supplier.send_counter_offer"
    capability: str  # must be in cell.capabilities
    params: dict = Field(default_factory=dict)
    amount: Money | None = None  # money at stake, if any (drives min_amount lines)
    target_partition: str = "global"
    external_facing: bool = False  # reaches a customer / supplier / staff / platform
    reversible: bool = True
    tags: list[str] = Field(default_factory=list)  # e.g. "food_safety", "staff", "pricing", "personal_data"
    draft: str | None = None  # human-readable text (message to send, note to kitchen)


class PredictionSource(StrEnum):
    LLM = "llm"
    WORLD = "world"


class Prediction(Model):
    source: PredictionSource
    outcomes: dict[str, float]  # metric -> value, e.g. {"biryani_portions": 412, "waste_kg": 6.1}
    confidence: float = Field(ge=0.0, le=1.0)
    horizon_days: int = 1
    drivers_used: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)  # anything not grounded in a real signal
    rationale: str = ""


class OutcomeSource(StrEnum):
    """Where the 'actual' came from. Never the World Engine: that is the synthetic ground-truth trap."""

    GROUND_TRUTH_GENERATOR = "ground_truth"  # held-out generator, separate code + params from the sim
    REAL_SERIES = "real_series"  # held-out real data (e.g. later mandi weeks, observed weather)
    OWNER_REPORTED = "owner"  # the human told us
    ARITHMETIC = "arithmetic"  # deterministic checks (payout reconciliation)


class Outcome(Model):
    source: OutcomeSource
    values: dict[str, float]
    observed_at: datetime  # sim time
    external_shocks: list[str] = Field(default_factory=list)  # "heavy_rain", "swiggy_outage", ...
    note: str = ""


class RoutedTo(StrEnum):
    LLM = "llm"
    WORLD = "world"
    SHADOW = "shadow"  # both computed, LLM acted, world logged for the referee
    NONE = "none"  # deterministic decision, no prediction needed


class ApprovalStatus(StrEnum):
    PROPOSED = "proposed"  # not yet through PolicyGuard
    AUTO = "auto"  # allowed and executed without a human
    PENDING = "pending"  # waiting on a human
    APPROVED = "approved"
    REJECTED = "rejected"
    DENIED = "denied"  # PolicyGuard forbade it
    EXECUTED = "executed"


class CostEntry(Model):
    """One LLM (or tool) call. Summed per cell/decision for the cost meter and the worker-cap rule."""

    id: str
    company_id: str
    cell_id: str
    decision_id: str | None = None
    model: str
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    wall_time: datetime
    purpose: str = ""  # "draft", "classify", "narrative", "council"


class DecisionRecord(Model):
    id: str
    company_id: str
    cell_id: str
    partition_id: str
    decision_type: str  # stable key the Router/Referee score by, e.g. "prep.quantity", "payout.dispute"
    capability: str
    proposed_action: ProposedAction
    rationale: str
    evidence_memory_ids: list[str] = Field(default_factory=list)
    llm_prediction: Prediction | None = None
    world_prediction: Prediction | None = None
    routed_to: RoutedTo = RoutedTo.NONE
    route_rationale: str = ""
    policy: "PolicyVerdict | None" = None
    approval_status: ApprovalStatus = ApprovalStatus.PROPOSED
    approved_by: str | None = None  # "owner" | "cell:<id>" | None
    token_cost: int = 0  # sum of CostEntry tokens for this decision
    cost_usd: float = 0.0
    reward_estimate: dict[str, float] = Field(default_factory=dict)  # RewardTerm -> normalised delta
    actual_outcome: Outcome | None = None
    council_id: str | None = None
    created_at: datetime  # sim time
    resolved_at: datetime | None = None

    @field_validator("evidence_memory_ids")
    @classmethod
    def _dedupe(cls, v: list[str]) -> list[str]:
        return list(dict.fromkeys(v))


@runtime_checkable
class DecisionLedger(Protocol):
    def put(self, record: DecisionRecord) -> None:
        """Insert or replace (records are immutable; updates are model_copy(update=...) + put)."""
        ...

    def get(self, decision_id: str) -> DecisionRecord: ...

    def list(
        self,
        company_id: str,
        *,
        cell_id: str | None = None,
        decision_type: str | None = None,
        status: ApprovalStatus | None = None,
        limit: int = 100,
    ) -> list[DecisionRecord]: ...


@runtime_checkable
class CostLedger(Protocol):
    def record(self, entry: CostEntry) -> None: ...

    def summary(self, company_id: str, *, since: datetime | None = None) -> dict[str, dict[str, float]]:
        """cell_id -> {"tokens": n, "cost_usd": x, "decisions": k}."""
        ...


from .policy import PolicyVerdict  # noqa: E402  (forward ref)

DecisionRecord.model_rebuild()
