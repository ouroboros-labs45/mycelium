"""Event bus. In-process asyncio pub/sub in v0; every event is also appended to the SQLite event log (replay)."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Awaitable, Callable, Protocol, runtime_checkable

from pydantic import Field

from .common import Model, utcnow


class EventType(StrEnum):
    TASK_RECEIVED = "task.received"
    DECISION_PROPOSED = "decision.proposed"
    DECISION_APPROVED = "decision.approved"
    DECISION_REJECTED = "decision.rejected"
    DECISION_EXECUTED = "decision.executed"
    DECISION_DENIED = "decision.denied"  # PolicyGuard said no
    OUTCOME_OBSERVED = "outcome.observed"
    MEMORY_WRITTEN = "memory.written"
    MEMORY_CONFLICT = "memory.conflict"
    POLICY_VIOLATION = "policy.violation"  # attempted cross-residency read, forbidden action, ...
    COST_RECORDED = "cost.recorded"
    # evolution (payload = EvolutionRecord.model_dump())
    EVOLUTION_PROPOSED = "evolution.proposed"
    CELL_SPLIT = "cell.split"
    CELL_MERGED = "cell.merged"
    CELL_RETIRED = "cell.retired"
    CELL_HIBERNATED = "cell.hibernated"
    CELL_WOKEN = "cell.woken"  # v0.1 additive
    CELL_GROWN = "cell.grown"  # additive: grow.v1 started a helper that was only in the profile
    CONTROL_CHANGED = "control.changed"
    COUNCIL_OPENED = "council.opened"
    COUNCIL_RESOLVED = "council.resolved"


class Event(Model):
    id: str
    company_id: str
    type: EventType
    source_cell_id: str | None
    partition_id: str = "global"
    payload: dict = Field(default_factory=dict)
    sim_time: datetime
    wall_time: datetime = Field(default_factory=utcnow)
    seq: int | None = None  # assigned by the log on append; total order for replay


Handler = Callable[[Event], Awaitable[None]]


@runtime_checkable
class EventBus(Protocol):
    async def publish(self, event: Event) -> Event:
        """Append to the durable log (assigns seq), then fan out to subscribers."""
        ...

    def subscribe(self, event_type: EventType | str, handler: Handler) -> None:
        """'*' subscribes to everything (the glass-box websocket uses this)."""
        ...

    def replay(self, company_id: str, since_seq: int = 0, until_sim_time: datetime | None = None) -> list[Event]: ...
