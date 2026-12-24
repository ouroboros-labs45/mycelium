"""Evolution: SPLIT/MERGE/RETIRE (axis 1, differentiation) and DELEGATE/RECLAIM/FEDERATE (axis 2, control).

Every change is an EvolutionRecord: reason + evidence + metric snapshot. The glass box renders these as
the org-graph timeline. Rules v1 are specified in docs/interfaces-v0.md §8; parameters in EvolutionParams.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Protocol, runtime_checkable

from pydantic import Field

from .cell import Autonomy
from .common import Model


class Axis(StrEnum):
    DIFFERENTIATION = "differentiation"  # axis 1: how many cells, how specialised
    CONTROL = "control"  # axis 2: who decides / executes


class EvolutionKind(StrEnum):
    SPLIT = "cell.split"
    MERGE = "cell.merged"
    RETIRE = "cell.retired"
    HIBERNATE = "cell.hibernated"
    WAKE = "cell.woken"
    DELEGATE = "control.changed"  # dial up one step (kind stays control.changed; direction in ControlChange)
    RECLAIM = "control.reclaimed"
    FEDERATE = "control.federated"  # a branch gets its own local control + partition
    GROW = "cell.grown"  # additive: a helper that did not exist yet is started by the first task of its kind (grow.v1)
    ORG_FISSION = "org.fission"  # v0.2 additive: one org's Hivemind splits into two (docs/fission.md); owner-gated


class EvolutionStatus(StrEnum):
    PROPOSED = "proposed"  # rule fired; waiting on cooldown/owner
    APPROVED = "approved"
    APPLIED = "applied"
    REJECTED = "rejected"  # by owner or by a later check (cap, cost)
    REVERTED = "reverted"  # every change is reversible; revert is a new record pointing back


class CellMetrics(Model):
    """Per-cell numbers over one window. Computed from the ledger + cost ledger + event log."""

    cell_id: str
    tasks: int = 0
    task_clusters: dict[str, int] = Field(default_factory=dict)  # cluster label -> task count (split signal)
    approval_rate: float | None = None  # owner approved unchanged / decided
    override_rate: float | None = None  # owner edited or rejected
    incidents: int = 0  # executed-then-reverted, violations attempted, outcome error over bound
    referee_rel_error: float | None = None  # mean relative error of this cell's predictions
    tokens: int = 0
    cost_usd: float = 0.0
    reward: float = 0.0  # weighted reward contribution in the window (company reward_weights)


class MetricSnapshot(Model):
    window_start: datetime
    window_end: datetime
    cells: dict[str, CellMetrics]  # cell_id -> metrics
    org_tokens_per_day: float = 0.0
    active_cells: int = 0


class ControlChange(Model):
    capability: str
    from_level: Autonomy
    to_level: Autonomy
    from_cell_id: str | None = None  # FEDERATE: control moves from (parent) ...
    to_cell_id: str | None = None  # ... to (branch cell)


class RuleCheck(Model):
    """One threshold the rule evaluated; the glass box lists these under 'why'."""

    name: str  # e.g. "top2_cluster_share"
    value: float
    threshold: float
    passed: bool


class EvolutionRecord(Model):
    id: str
    company_id: str
    kind: EvolutionKind
    axis: Axis
    rule_id: str  # e.g. "split.v1", "delegate.v1", "reclaim.v1"
    status: EvolutionStatus = EvolutionStatus.PROPOSED
    subject_cell_ids: list[str]  # cells that changed (parent for SPLIT, child+target for MERGE)
    result_cell_ids: list[str] = Field(default_factory=list)  # new cells (SPLIT children)
    control_changes: list[ControlChange] = Field(default_factory=list)
    reason: str  # one-paragraph plain-English why, written from memory/evidence
    checks: list[RuleCheck] = Field(default_factory=list)
    evidence_memory_ids: list[str] = Field(default_factory=list)
    evidence_decision_ids: list[str] = Field(default_factory=list)
    metrics_before: MetricSnapshot
    metrics_after: MetricSnapshot | None = None  # filled one window later (did it pay off?)
    est_reward_gain: float | None = None
    est_added_cost_usd_per_day: float | None = None
    requires_owner: bool = False
    approved_by: str | None = None  # "owner" | "rule" (auto-applied small change)
    reverts_id: str | None = None
    created_at: datetime  # sim time
    applied_at: datetime | None = None
    trigger_task_id: str | None = None  # additive (GROW): the task whose arrival started the helper
    trigger_task_kind: str | None = None


@runtime_checkable
class EvolutionEngine(Protocol):
    def evaluate(self, company_id: str, snapshot: MetricSnapshot, history: list[EvolutionRecord]) -> list[EvolutionRecord]:
        """Run all rules over one window; return PROPOSED records (pure: no side effects)."""
        ...

    async def apply(self, record: EvolutionRecord) -> EvolutionRecord:
        """Mutate the org (cells, dials, partitions), publish the event, return APPLIED record."""
        ...

    async def revert(self, record_id: str, reason: str) -> EvolutionRecord: ...
