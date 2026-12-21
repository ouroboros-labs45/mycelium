"""PolicyGuard: runs in code before ANY execution. Human-touch lines beat the autonomy dial, always.

This module ships the reference implementation (pure function, no I/O) because the hard lines are the
one thing we never want two versions of.
"""

from __future__ import annotations

from decimal import Decimal
from enum import StrEnum
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from pydantic import Field

from .cell import Autonomy, Cell, CellStatus
from .common import Currency, Model, Residency
from .config import CompanyConfig, HumanTouchLine, HumanTouchRule

if TYPE_CHECKING:
    from .decision import ProposedAction


class Verdict(StrEnum):
    ALLOW = "allow"
    REQUIRE_APPROVAL = "require_approval"
    DENY = "deny"


class Executor(StrEnum):
    CELL = "cell"  # the cell executes (now, or after approval)
    HUMAN = "human"  # the cell only drafted; a human does it
    NONE = "none"  # denied


class PolicyVerdict(Model):
    verdict: Verdict
    executor: Executor
    effective_autonomy: Autonomy | None
    matched_line_ids: list[str] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)


# Lines that exist for every company and cannot be removed by config.
BUILTIN_LINES: list[HumanTouchLine] = [
    HumanTouchLine(
        id="builtin.irreversible_external",
        description="Irreversible actions that reach the outside world always need a human yes.",
        rule=HumanTouchRule.REQUIRE_APPROVAL,
        external_facing=True,
        tags=["irreversible"],
    ),
    HumanTouchLine(
        id="builtin.staff_decisions",
        description="Hiring, firing, discipline and pay are human decisions. The organism may only draft.",
        rule=HumanTouchRule.HUMAN_ONLY,
        tags=["staff"],
    ),
    HumanTouchLine(
        id="builtin.food_safety",
        description="Anything about food safety or a health complaint goes to a human.",
        rule=HumanTouchRule.HUMAN_ONLY,
        tags=["food_safety"],
    ),
]

_CAP = {
    HumanTouchRule.REQUIRE_APPROVAL: Autonomy.APPROVE,
    HumanTouchRule.HUMAN_ONLY: Autonomy.SUGGEST,
}


def _amount_in_inr(action: "ProposedAction", config: CompanyConfig) -> Decimal | None:
    if action.amount is None:
        return None
    if action.amount.currency == Currency.INR:
        return action.amount.amount
    rate = config.fx_to_inr.get(action.amount.currency)
    if rate is None:
        raise ValueError(f"no fx rate for {action.amount.currency}")
    return action.amount.amount * Decimal(str(rate))


def line_matches(line: HumanTouchLine, action: "ProposedAction", config: CompanyConfig) -> bool:
    tags = set(action.tags) | ({"irreversible"} if not action.reversible else set())
    if line.capabilities and not any(action.capability.startswith(c) for c in line.capabilities):
        return False
    if line.action_kinds and action.kind not in line.action_kinds:
        return False
    if line.external_facing is not None and action.external_facing != line.external_facing:
        return False
    if line.partitions and action.target_partition not in line.partitions:
        return False
    if line.tags and not (set(line.tags) & tags):
        return False
    if line.min_amount is not None:
        amt = _amount_in_inr(action, config)
        if amt is None or amt < line.min_amount:  # min_amount is always INR
            return False
    return True


def evaluate(cell: Cell, action: "ProposedAction", config: CompanyConfig) -> PolicyVerdict:
    """Order: cell state -> capability grant -> residency -> human-touch lines -> autonomy dial."""

    def deny(reason: str, lines: list[str] | None = None) -> PolicyVerdict:
        return PolicyVerdict(
            verdict=Verdict.DENY, executor=Executor.NONE, effective_autonomy=None,
            matched_line_ids=lines or [], reasons=[reason],
        )

    if cell.status != CellStatus.ACTIVE:
        return deny(f"cell is {cell.status.value}")
    if action.capability not in cell.capabilities:
        return deny(f"capability {action.capability!r} not granted to {cell.name}")

    # residency: a cell may only act on partitions of its own residency (GLOBAL-home cells may act
    # anywhere, but never on personal data outside GLOBAL).
    home = config.partition(cell.partition_id).residency
    target = config.partition(action.target_partition).residency
    if home != Residency.GLOBAL and target not in (home, Residency.GLOBAL):
        return deny(f"residency: {home.value} cell cannot act on {target.value} partition")
    if home == Residency.GLOBAL and target != Residency.GLOBAL and "personal_data" in action.tags:
        return deny(f"residency: personal data in {target.value} must be handled by a local cell")

    cap = Autonomy.AUTO
    matched: list[str] = []
    reasons: list[str] = []
    for line in [*BUILTIN_LINES, *config.human_touch_lines]:
        if not line_matches(line, action, config):
            continue
        matched.append(line.id)
        if line.rule == HumanTouchRule.FORBID:
            return deny(f"human-touch line {line.id}: {line.description}", matched)
        if _CAP[line.rule] < cap:
            cap = _CAP[line.rule]
        reasons.append(f"line {line.id} caps at {_CAP[line.rule].name}")

    dial = cell.dial(action.capability)
    effective = min(dial, cap)
    reasons.append(f"dial={dial.name}, cap={cap.name} -> {effective.name}")
    if effective == Autonomy.AUTO:
        return PolicyVerdict(verdict=Verdict.ALLOW, executor=Executor.CELL, effective_autonomy=effective,
                             matched_line_ids=matched, reasons=reasons)
    return PolicyVerdict(
        verdict=Verdict.REQUIRE_APPROVAL,
        executor=Executor.CELL if effective == Autonomy.APPROVE else Executor.HUMAN,
        effective_autonomy=effective, matched_line_ids=matched, reasons=reasons,
    )


@runtime_checkable
class PolicyGuard(Protocol):
    def check(self, cell: Cell, action: "ProposedAction") -> PolicyVerdict: ...


class ConfigPolicyGuard:
    """Default PolicyGuard bound to one company's config."""

    def __init__(self, config: CompanyConfig):
        self.config = config

    def check(self, cell: Cell, action: "ProposedAction") -> PolicyVerdict:
        return evaluate(cell, action, self.config)
