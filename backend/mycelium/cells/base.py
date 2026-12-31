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

    @classmethod
    def matches_spec(cls, spec: dict, task: Task) -> bool:
        """May this dormant implementation handle the work that just arrived?"""
        return any(task.kind.startswith(prefix) for prefix in cls.task_prefixes)

    async def handle(self, task: Task, ctx) -> list[DecisionRecord]:  # pragma: no cover - abstract
        raise NotImplementedError

    @staticmethod
    def read_input(task: Task, ctx, key: str, partition_id: str):
        """The memory item a task points at. A missing or unknown id is the caller's mistake (ValueError)."""
        memory_id = task.payload.get(key)
        if not isinstance(memory_id, str):
            raise ValueError(f"{task.kind} needs payload {key!r}")
        try:
            return ctx.hivemind.read(memory_id, partition_id)
        except KeyError:
            raise ValueError(f"no memory {memory_id!r} (payload {key!r})") from None

    async def apply(self, decision: DecisionRecord, ctx) -> dict:
        """Perform the side effect. Returns a small dict describing what happened (goes into the event)."""
        return {}

    async def on_event(self, event: Event, ctx) -> None:
        return None
