"""Ingest helper + runner for the catering credit (Udhaar) scenario. SYNTHETIC data only."""

from __future__ import annotations

from datetime import date

from ..contracts.cell import Task
from ..contracts.common import new_id
from ..synth.catering import DEFAULT_END, generate_catering, to_memory_items

SEED = 5


def ingest_catering(org, *, seed: int = SEED, end: date = DEFAULT_END) -> list[str]:
    """Load 8 weeks of synthetic catering invoices into dept:finance. Idempotent on item id."""
    return org.ingest(to_memory_items(generate_catering(seed, end), org.config.id))


async def run_review(org, as_of: date = DEFAULT_END):
    """Submit one udhaar.review task and return its decision records."""
    return await org.submit(Task(id=new_id("task"), company_id=org.config.id, kind="udhaar.review",
                                 partition_id="dept:finance", payload={"as_of": as_of.isoformat()}))
