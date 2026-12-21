"""Council: department heads debate an owner question with evidence; the Orchestrator chairs."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Protocol, runtime_checkable

from pydantic import Field

from .common import Model


class CouncilStatus(StrEnum):
    OPEN = "open"
    RESOLVED = "resolved"  # recommendation ready for the owner
    DECIDED = "decided"  # owner chose


class Position(Model):
    cell_id: str
    stance: str  # short claim
    argument: str
    evidence_memory_ids: list[str] = Field(default_factory=list)
    world_sim_id: str | None = None  # a what-if run backing the claim
    round: int = 1


class CouncilSession(Model):
    id: str
    company_id: str
    question: str  # the owner's question, verbatim
    chair_cell_id: str
    member_cell_ids: list[str]
    positions: list[Position] = Field(default_factory=list)
    recommendation: str | None = None
    dissent: list[str] = Field(default_factory=list)  # minority views are kept, not hidden
    decision_id: str | None = None  # the DecisionRecord the outcome becomes
    status: CouncilStatus = CouncilStatus.OPEN
    max_rounds: int = 2  # token-cost bound
    created_at: datetime


@runtime_checkable
class Council(Protocol):
    async def convene(self, question: str, member_cell_ids: list[str]) -> CouncilSession: ...
