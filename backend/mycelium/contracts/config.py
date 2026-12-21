"""Per-company configuration: reward mix, human-touch lines, evolution parameters."""

from __future__ import annotations

from decimal import Decimal
from enum import StrEnum

from pydantic import Field, field_validator, model_validator

from .cell import Autonomy
from .common import Model, Partition


class RewardTerm(StrEnum):
    """Terms of the per-company reward. Each is normalised to [-1, 1] by the scorer before weighting."""

    MARGIN = "margin"  # gross margin delta
    CASH = "cash"  # cash recovered / cash-flow delta (payouts, udhaar)
    CUSTOMER = "customer"  # ratings, complaints, on-time delivery
    WASTE = "waste"  # food waste (negative = good)
    STAFF_LOAD = "staff_load"  # hours of human work saved / added
    COMPLIANCE = "compliance"  # regulatory risk (VAT, FSSAI, residency)
    TOKEN_COST = "token_cost"  # the organism's own running cost


class HumanTouchRule(StrEnum):
    """What a matching human-touch line does. Lines beat the autonomy dial, always."""

    REQUIRE_APPROVAL = "require_approval"  # capped at APPROVE: a human must approve before execution
    HUMAN_ONLY = "human_only"  # capped at SUGGEST: the cell may draft, a human executes
    FORBID = "forbid"  # the organism may not do this at all (Deny)


class HumanTouchLine(Model):
    """A hard line written by the owner. Matching is AND across the fields that are set.

    Example: refunds over INR 2,000 need approval ->
      HumanTouchLine(id="refund_big", capabilities=["payout.refund"], min_amount=2000, rule=REQUIRE_APPROVAL)
    """

    id: str
    description: str
    rule: HumanTouchRule
    capabilities: list[str] = Field(default_factory=list)  # prefix match: "payout." matches "payout.refund"
    action_kinds: list[str] = Field(default_factory=list)  # exact match on ProposedAction.kind
    min_amount: Decimal | None = None  # INR; applies when action amount (converted to INR) >= this
    external_facing: bool | None = None  # applies only to actions that reach customers/suppliers/staff
    partitions: list[str] = Field(default_factory=list)  # applies only to actions targeting these partitions
    tags: list[str] = Field(default_factory=list)  # any-match on ProposedAction.tags (e.g. "food_safety")


class EvolutionParams(Model):
    """Knobs for evolution rules v1 (see docs/interfaces-v0.md §8). Defaults tuned for the demo."""

    window_days: int = 7  # one evaluation window (sim days)
    max_cells: int = 12  # worker cap (all ACTIVE cells, incl. orchestrator)
    daily_token_budget: int = 2_000_000  # whole organism
    # split (enter thresholds are deliberately far from merge/exit thresholds = hysteresis)
    split_min_cluster_share: float = 0.30  # each of the top-2 clusters must carry >= 30% of the cell's tasks
    split_min_tasks: int = 40  # per window, so we never split on a quiet week
    split_sustain_windows: int = 2  # condition must hold for N consecutive windows
    split_min_gain_per_cost: float = 1.5  # est. reward gain / added token cost (both in INR)
    # merge / retire
    merge_max_share: float = 0.10  # a child under 10% of its parent's combined load ...
    merge_sustain_windows: int = 3  # ... for 3 windows -> merge back
    retire_idle_windows: int = 4  # no tasks at all for 4 windows -> retire (hibernate if seasonal)
    cooldown_windows: int = 2  # no restructure touching the same cell within this many windows
    # control (autonomy dial)
    delegate_min_decisions: int = 20  # per capability, in the window
    delegate_min_approval_rate: float = 0.95  # owner approved unchanged
    delegate_max_outcome_error: float = 0.15  # referee relative error bound
    reclaim_on_incident: bool = True  # one incident -> drop one step immediately (fast down, slow up)
    owner_approval_for: list[str] = Field(
        default_factory=lambda: ["cell.merged", "federate", "dept_head.split", "control.to_auto"]
    )


class CompanyConfig(Model):
    id: str
    name: str
    synthetic: bool = True  # demo company is synthetic; the UI must say so
    partitions: list[Partition]
    reward_weights: dict[RewardTerm, float]
    human_touch_lines: list[HumanTouchLine] = Field(default_factory=list)
    autonomy_defaults: dict[str, Autonomy] = Field(default_factory=dict)  # capability prefix -> starting dial
    evolution: EvolutionParams = Field(default_factory=EvolutionParams)
    inr_per_usd: float = 85.0  # for the cost meter
    fx_to_inr: dict[str, float] = Field(default_factory=lambda: {"AED": 23.0})  # human-touch amounts are INR

    @field_validator("reward_weights")
    @classmethod
    def _weights_sum_to_one(cls, v: dict[RewardTerm, float]) -> dict[RewardTerm, float]:
        if any(w < 0 for w in v.values()):
            raise ValueError("reward weights must be >= 0 (direction is in the term's normalisation)")
        total = sum(v.values())
        if abs(total - 1.0) > 1e-6:
            raise ValueError(f"reward weights must sum to 1.0, got {total}")
        return v

    @model_validator(mode="after")
    def _partition_ids_unique(self) -> "CompanyConfig":
        ids = [p.id for p in self.partitions]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate partition ids")
        if "global" not in ids:
            raise ValueError("a 'global' partition is required")
        return self

    def partition(self, pid: str) -> Partition:
        for p in self.partitions:
            if p.id == pid:
                return p
        raise KeyError(pid)
