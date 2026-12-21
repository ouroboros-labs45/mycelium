"""Cells: the units of the organism (axis 1 = how many/specialised, axis 2 = who controls what)."""

from __future__ import annotations

from enum import IntEnum, StrEnum
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from pydantic import Field

from .common import Model

if TYPE_CHECKING:
    from .decision import DecisionRecord
    from .events import Event


class CellRole(StrEnum):
    ORCHESTRATOR = "orchestrator"
    COUNCIL = "council"
    DEPT_HEAD = "dept_head"
    WORKER = "worker"
    FRONT_DESK = "front_desk"


class CellStatus(StrEnum):
    ACTIVE = "active"
    HIBERNATING = "hibernating"  # seasonal: keeps memory, takes no tasks
    MERGED = "merged"  # folded into merged_into_id; memory kept
    RETIRED = "retired"


class Autonomy(IntEnum):
    """Per-capability autonomy dial (axis 2). Ordered: delegation moves up one step, reclaim moves down.

    SUGGEST: cell drafts, a human executes.
    APPROVE: cell executes after a human approves.
    AUTO:    cell executes, human is notified (and can reclaim).
    """

    SUGGEST = 0
    APPROVE = 1
    AUTO = 2


class Cell(Model):
    id: str
    company_id: str
    name: str
    role: CellRole
    parent_id: str | None = None
    partition_id: str = "global"  # home partition; also bounds what it can read
    capabilities: list[str] = Field(default_factory=list)  # e.g. "payout.reconcile", "payout.chase_refund"
    autonomy: dict[str, Autonomy] = Field(default_factory=dict)  # capability -> dial; missing = SUGGEST
    status: CellStatus = CellStatus.ACTIVE
    merged_into_id: str | None = None
    token_budget_daily: int = 200_000
    model: str = "claude-haiku-5-5"  # cheapest model that does the job; cost meter reads this

    def dial(self, capability: str) -> Autonomy:
        return self.autonomy.get(capability, Autonomy.SUGGEST)


class Task(Model):
    """Unit of work routed to a cell (from the bus, a schedule, or the owner)."""

    id: str
    company_id: str
    kind: str  # e.g. "payout.weekly_reconcile", "prep.forecast_tomorrow"
    partition_id: str = "global"
    payload: dict = Field(default_factory=dict)


@runtime_checkable
class CellRuntime(Protocol):
    """What every worker/orchestrator implementation provides. The runtime injects deps via CellContext."""

    cell: Cell

    async def handle(self, task: Task, ctx: "CellContext") -> list["DecisionRecord"]:
        """Do the work: read/write Hivemind, optionally simulate, return PROPOSED decisions.

        Must not execute side effects itself; execution happens after PolicyGuard via ctx.execute().
        """
        ...

    async def on_event(self, event: "Event", ctx: "CellContext") -> None: ...


class CellContext(Protocol):
    """Dependencies handed to a cell. Implemented by the runtime (Step 2)."""

    company_id: str

    @property
    def hivemind(self): ...  # Hivemind
    @property
    def bus(self): ...  # EventBus
    @property
    def world(self): ...  # WorldEngine
    @property
    def guard(self): ...  # PolicyGuard
    @property
    def costs(self): ...  # CostLedger
    @property
    def clock(self): ...  # Clock

    async def execute(self, decision: "DecisionRecord") -> "DecisionRecord":
        """Run PolicyGuard, then execute / queue for approval / deny. Returns the updated record."""
        ...
