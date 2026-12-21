"""SynthWeek -> MemoryItems (TABLE, partition branch:<id>, residency IN, synthetic)."""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from datetime import datetime, time, timedelta

from ..contracts.common import Residency
from ..contracts.hivemind import MemoryItem, Modality
from .orders import IST
from .models import SynthWeek


def _mem_id(source_ref: str) -> str:
    return "mem_" + hashlib.sha1(source_ref.encode()).hexdigest()[:20]  # deterministic


def to_memory_items(week: SynthWeek, company_id: str) -> list[MemoryItem]:
    """Order batches per branch-day and payout statements per platform-branch. Never includes the answer key."""
    items: list[MemoryItem] = []
    grouped = defaultdict(list)
    for o in week.orders:
        grouped[(o.branch_id, o.ts.date())].append(o)
    for (branch, day), orders in sorted(grouped.items()):
        ref = f"synthetic:orders/{day.isoformat()}/{branch}"
        content = {"branch_id": branch, "date": day.isoformat(), "orders": [o.model_dump(mode="json") for o in orders]}
        items.append(MemoryItem(
            id=_mem_id(ref), company_id=company_id, partition_id=f"branch:{branch}", residency=Residency.IN,
            modality=Modality.TABLE, kind="order_batch", content=json.dumps(content, sort_keys=True),
            metadata={"branch_id": branch, "date": day.isoformat(), "order_count": len(orders)},
            source_ref=ref, created_at=datetime.combine(day, time(23, 59, 59), tzinfo=IST), synthetic=True))
    for st in week.payouts:
        ref = f"synthetic:payout/{st.statement_id}"
        items.append(MemoryItem(
            id=_mem_id(ref), company_id=company_id, partition_id=f"branch:{st.branch_id}", residency=Residency.IN,
            modality=Modality.TABLE, kind="payout_statement", content=json.dumps(st.model_dump(mode="json"), sort_keys=True),
            metadata={"platform": st.platform, "branch_id": st.branch_id, "statement_id": st.statement_id,
                      "period_start": st.period_start.isoformat(), "period_end": st.period_end.isoformat()},
            source_ref=ref,
            created_at=datetime.combine(st.period_end + timedelta(days=1), time(9, 0), tzinfo=IST), synthetic=True))
    return items
