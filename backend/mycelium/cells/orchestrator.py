"""Orchestrator: the first cell. v0 routes tasks (done by the runtime) and owns the org; it proposes nothing yet."""

from __future__ import annotations

from ..contracts.cell import Task
from ..contracts.decision import DecisionRecord
from .base import BaseCell


class Orchestrator(BaseCell):
    kind = "orchestrator"
    task_prefixes = ("org.",)

    async def handle(self, task: Task, ctx) -> list[DecisionRecord]:
        return []
