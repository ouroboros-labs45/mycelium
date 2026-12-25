"""Department head: what a cell becomes after it SPLITs into specialists.

It handles no tasks itself (its children do). It keeps its memory access and partition, appears in the
org graph as the children's parent, and is where a future MERGE folds them back. In v0 it is passive.
"""

from __future__ import annotations

from .base import BaseCell


class DeptHead(BaseCell):
    kind = "dept_head"
    task_prefixes = ()

    async def handle(self, task, ctx):  # pragma: no cover - never routed
        return []
