"""Shared primitives: ids, time, money, partitions and residency."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


def new_id(prefix: str) -> str:
    """Prefixed opaque id, e.g. ``dec_3f9a...``. Prefixes: cell, mem, evt, dec, evo, cfg, sim, cns."""
    return f"{prefix}_{uuid.uuid4().hex[:20]}"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Model(BaseModel):
    """Base for all contract models: strict-ish, immutable by default, JSON-friendly."""

    model_config = ConfigDict(frozen=True, extra="forbid", use_enum_values=False)


class Residency(StrEnum):
    """Where data is legally allowed to live. Enforced by the Hivemind on every read/write."""

    IN = "IN"
    UAE = "UAE"
    SA = "SA"  # v0.1 (additive): Saudi Arabia, for the second seed (Umrah operator)
    GLOBAL = "GLOBAL"  # non-personal, aggregate or public data only


class PartitionKind(StrEnum):
    GLOBAL = "global"
    DEPT = "dept"
    BRANCH = "branch"


class Partition(Model):
    """A memory partition. id format: ``global`` | ``dept:<name>`` | ``branch:<name>``."""

    id: str
    kind: PartitionKind
    residency: Residency
    parent_id: str | None = None  # dept/branch partitions hang off global


class Currency(StrEnum):
    INR = "INR"
    AED = "AED"


class Money(Model):
    amount: Decimal
    currency: Currency = Currency.INR


class TimeStamps(Model):
    """Every record carries both clocks: sim_time drives replay, wall_time drives the cost meter."""

    sim_time: datetime
    wall_time: datetime = Field(default_factory=utcnow)


class Clock:
    """Sim clock protocol-ish base: the runtime advances it; replay re-runs events in seq order."""

    def now(self) -> datetime:  # pragma: no cover - interface
        raise NotImplementedError
