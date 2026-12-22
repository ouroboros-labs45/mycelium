"""Shared plumbing for cell runtimes (the contract is contracts.cell.CellRuntime)."""

from __future__ import annotations

from ..contracts.cell import Cell, Task
from ..contracts.decision import DecisionRecord
from ..contracts.events import Event


class BaseCell:
    """A cell runtime. ``handle`` proposes; ``apply`` performs the side effect once PolicyGuard allows it.

    ``apply`` is only ever called by the runtime (RuntimeContext.execute / Organism.approve), never by the cell.
    """

    kind: str = "base"  # runtime implementation key, persisted with the cell
    task_prefixes: tuple[str, ...] = ()  # task kinds this runtime handles, e.g. ("payout.",)
    # split.v1 only fires for runtimes that understand scoped capabilities ("cap.<cluster>"); others would
    # be denied every action after a split (friend-a review, PR #1).
    splittable: bool = False

    def __init__(self, cell: Cell):
        self.cell = cell

    async def handle(self, task: Task, ctx) -> list[DecisionRecord]:  # pragma: no cover - abstract
        raise NotImplementedError

    async def apply(self, decision: DecisionRecord, ctx) -> dict:
        """Perform the side effect. Returns a small dict describing what happened (goes into the event)."""
        return {}

    async def on_event(self, event: Event, ctx) -> None:
        return None
