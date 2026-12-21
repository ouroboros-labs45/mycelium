"""Deterministic synthetic week of orders + aggregator payouts with planted discrepancies.

SYNTHETIC data only. ``answer_key`` is the scoring ground truth: the reconciler must never read it.
"""

from .generate import generate_week
from .memory import to_memory_items
from .models import Discrepancy, DiscrepancyKind, SynthWeek


def answer_key(week: SynthWeek) -> tuple[Discrepancy, ...]:
    return week.answer_key


__all__ = ["generate_week", "to_memory_items", "answer_key", "SynthWeek", "Discrepancy", "DiscrepancyKind"]
