"""Shared primitives: ids, time, money, partitions and residency."""

from __future__ import annotations

import hashlib
import itertools
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from decimal import Decimal
from enum import StrEnum
from typing import Callable

from pydantic import BaseModel, ConfigDict, Field

_ID_GEN: ContextVar[Callable[[str], str] | None] = ContextVar("mycelium_id_gen", default=None)


@contextmanager
def use_id_generator(gen: Callable[[str], str]):
    """Temporarily override ``new_id`` within the current async task (used for deterministic custom sandboxes)."""
    token = _ID_GEN.set(gen)
    try:
        yield
    finally:
        _ID_GEN.reset(token)


def repeatable_ids(scope: str) -> Callable[[str], str]:
    """Same scope and same order of calls give the same ids, so separate servers agree on a replayed story."""
    n = itertools.count(1)
    return lambda prefix: f"{prefix}_{hashlib.sha1(f'{scope}:{prefix}:{next(n)}'.encode()).hexdigest()[:20]}"


def new_id(prefix: str) -> str:
    """Prefixed opaque id, e.g. ``dec_3f9a...``. Prefixes: cell, mem, evt, dec, evo, cfg, sim, cns."""
    gen = _ID_GEN.get()
    if gen is not None:
        return gen(prefix)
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
