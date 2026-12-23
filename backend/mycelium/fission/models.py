"""Memory fission v0.2: the plan, the per-item placement and the report (see docs/fission.md)."""

from __future__ import annotations

from fnmatch import fnmatchcase
from enum import StrEnum
from typing import Literal

from pydantic import Field, model_validator

from ..contracts.common import Model, Residency
from ..contracts.hivemind import MemoryItem


class FissionAction(StrEnum):
    KEEP_A = "KEEP_A"
    KEEP_B = "KEEP_B"
    COPY_BOTH = "COPY_BOTH"  # explicit duplicate, listed in the report
    PRIVATE = "PRIVATE"  # owner side only; the other side gets a tombstone
    REDACT = "REDACT"  # owner keeps it; the other side gets a copy with redact_fields masked


class Selector(Model):
    """Fields are ANDed; at least one is required. partition/kind/author_cell are globs (fnmatch)."""

    partition: str | None = None
    kind: str | None = None
    author_cell: str | None = None
    tag: str | None = None  # metadata.tags contains it, or metadata.entity / branch_id / outlet_id equals it

    @model_validator(mode="after")
    def _non_empty(self) -> "Selector":
        if not any((self.partition, self.kind, self.author_cell, self.tag)):
            raise ValueError("a selector needs at least one of partition, kind, author_cell, tag")
        return self

    def matches(self, item: MemoryItem) -> bool:
        if self.partition and not fnmatchcase(item.partition_id, self.partition):
            return False
        if self.kind and not fnmatchcase(item.kind, self.kind):
            return False
        if self.author_cell and not fnmatchcase(item.author_cell_id or "", self.author_cell):
            return False
        if self.tag:
            md = item.metadata or {}
            tags = md.get("tags") or []
            hit = self.tag in (tags if isinstance(tags, list) else [tags])
            hit = hit or any(md.get(k) == self.tag for k in ("entity", "branch_id", "outlet_id"))
            if not hit:
                return False
        return True


class FissionRule(Model):
    id: str
    selector: Selector
    action: FissionAction
    redact_fields: list[str] = Field(default_factory=list)  # REDACT only: key names to mask
    owner: Literal["a", "b"] | None = None  # PRIVATE / REDACT only: overrides the item's owner side
    note: str = ""

    @model_validator(mode="after")
    def _coherent(self) -> "FissionRule":
        if (self.action == FissionAction.REDACT) != bool(self.redact_fields):
            raise ValueError(f"rule {self.id}: redact_fields is required for REDACT and only for REDACT")
        if self.owner and self.action not in (FissionAction.PRIVATE, FissionAction.REDACT):
            raise ValueError(f"rule {self.id}: owner only applies to PRIVATE and REDACT")
        return self


class FissionSide(Model):
    org_id: str
    name: str
    residencies: list[Residency]  # what this org may legally hold; GLOBAL is always allowed
    partitions: list[str]  # "global" is always implicit


class FissionPlan(Model):
    company_id: str
    side_a: FissionSide
    side_b: FissionSide
    rules: list[FissionRule]  # priority order: first match wins
    default_owner: Literal["a", "b"] = "a"  # owner of items in a partition both sides (or neither) hold

    @model_validator(mode="after")
    def _coherent(self) -> "FissionPlan":
        ids = [r.id for r in self.rules]
        if len(ids) != len(set(ids)):
            raise ValueError("rule ids must be unique")
        if self.side_a.org_id == self.side_b.org_id:
            raise ValueError("the two sides need different org ids")
        return self


class Placement(Model):
    item_id: str
    kind: str
    partition_id: str
    residency: Residency
    rule_id: str | None  # None = no rule matched (defaulted PRIVATE)
    action: FissionAction
    defaulted: bool = False
    owner: Literal["a", "b"]
    a: Literal["present", "redacted", "tombstone", "blocked"]
    b: Literal["present", "redacted", "tombstone", "blocked"]
    a_id: str | None = None  # id of the new item on side A (None for tombstone / blocked)
    b_id: str | None = None
    redacted_fields: list[str] = Field(default_factory=list)
    note: str = ""  # why a side got a tombstone / was blocked / was re-homed


class FissionReport(Model):
    ok: bool  # False = some item would land on neither side, or the plan is invalid for this config
    dry_run: bool
    fission_id: str
    company_id: str
    plan_digest: str
    total_items: int
    counts: dict[str, int]  # per action (defaulted PRIVATE included)
    per_side: dict[str, dict[str, int]]  # "a"/"b" -> present / redacted / tombstone / blocked
    defaulted_private: int = 0
    redactions: list[dict] = Field(default_factory=list)  # {item_id, rule_id, fields, side}
    blocked: list[dict] = Field(default_factory=list)  # {item_id, side, reason}
    duplicated: list[str] = Field(default_factory=list)  # COPY_BOTH items present on both sides
    rehomed: list[str] = Field(default_factory=list)  # GLOBAL aggregates moved to a side's `global` partition
    unused_rules: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    sample: list[Placement] = Field(default_factory=list)
    placements: list[Placement] = Field(default_factory=list)  # every item id -> its destination
    side_dbs: dict[str, str] | None = None  # set by execute only
