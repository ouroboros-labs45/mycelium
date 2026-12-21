"""Hivemind: the one shared memory. SQLite in v0, Meko adapter in P3, same Protocol."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Protocol, runtime_checkable

from pydantic import Field

from .common import Model, Residency


class Modality(StrEnum):
    TEXT = "text"
    TABLE = "table"  # structured rows (orders, payouts) stored as JSON in content
    PDF = "pdf"
    IMAGE = "image"


class MemoryItem(Model):
    id: str
    company_id: str
    partition_id: str
    residency: Residency  # must equal the partition's residency, or GLOBAL data in any partition
    modality: Modality
    kind: str  # e.g. "order_batch", "payout_statement", "supplier_quote", "observation", "decision_note"
    content: str  # text, or JSON for TABLE, or a blob path for PDF/IMAGE
    metadata: dict = Field(default_factory=dict)
    source_ref: str  # where it came from: "synthetic:orders/2026-W51", "agmarknet:onion/2026-12-20", "cell:<id>"
    author_cell_id: str | None = None
    created_at: datetime  # sim time
    supersedes_id: str | None = None  # newer version of a fact; old item stays for the trace
    synthetic: bool = False  # True for generated seed data; the glass box labels it


class Conflict(Model):
    existing_id: str
    new_id: str | None
    field: str
    existing_value: str
    new_value: str
    note: str = ""


AGGREGATE_KIND = "aggregate"
# Numeric-only fields a residency partition (e.g. UAE) may publish as GLOBAL. Signed off with friend-a, 21 Dec.
GLOBAL_AGGREGATE_FIELDS: frozenset[str] = frozenset(
    {"period_start", "period_end", "outlet_id", "revenue", "order_count", "waste", "avg_rating", "currency"}
)
_AGGREGATE_NON_NUMERIC = {"period_start", "period_end", "outlet_id", "currency"}


def validate_global_aggregate(item: "MemoryItem") -> None:
    """A GLOBAL item written from an IN/UAE partition must be an allowlisted numeric aggregate (no PII).
    Raises ResidencyViolation otherwise."""
    import json

    if item.kind != AGGREGATE_KIND or item.modality != Modality.TABLE:
        raise ResidencyViolation("only kind='aggregate' TABLE items may leave a residency partition as GLOBAL")
    try:
        row = json.loads(item.content)
    except ValueError:
        raise ResidencyViolation("aggregate content must be a JSON object") from None
    if not isinstance(row, dict):
        raise ResidencyViolation("aggregate content must be a JSON object")
    extra = set(row) - GLOBAL_AGGREGATE_FIELDS
    if extra:
        raise ResidencyViolation(f"aggregate fields not allowlisted: {sorted(extra)}")
    for k, v in row.items():
        if k not in _AGGREGATE_NON_NUMERIC and (isinstance(v, bool) or not isinstance(v, (int, float))):
            raise ResidencyViolation(f"aggregate field {k!r} must be numeric")


class ResidencyViolation(PermissionError):
    """Raised when a read/write would move data across a residency boundary."""


@runtime_checkable
class Hivemind(Protocol):
    """Residency rules (v0):
    - write: item.residency must match its partition's residency. A GLOBAL item written into an IN/UAE
      partition must pass validate_global_aggregate (allowlisted numeric aggregates only, zero PII).
    - read/query: a requester in an IN partition sees IN + GLOBAL; in a UAE partition sees UAE + GLOBAL;
      the global partition sees GLOBAL only + aggregates the UAE cell chose to publish as GLOBAL.
    - Violations raise ResidencyViolation and emit a policy event; they are never silently filtered on write.
    """

    def write(self, item: MemoryItem, actor_cell_id: str) -> str: ...

    def read(self, memory_id: str, requester_partition: str) -> MemoryItem: ...

    def query(
        self,
        query: str,
        requester_partition: str,
        *,
        partitions: list[str] | None = None,
        modalities: list[Modality] | None = None,
        kinds: list[str] | None = None,
        k: int = 10,
    ) -> list[MemoryItem]: ...

    def check_contradictions(self, item: MemoryItem) -> list[Conflict]: ...

    def link(self, decision_id: str, memory_ids: list[str]) -> None:
        """Attach evidence to a decision (called when a DecisionRecord is stored)."""
        ...

    def trace(self, decision_id: str, requester_partition: str) -> list[MemoryItem]:
        """Evidence chain for the glass box, residency-filtered like query()."""
        ...
