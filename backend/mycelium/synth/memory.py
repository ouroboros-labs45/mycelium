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


TICKET_TEXT = {  # what a customer writes when asking for a refund (synthetic templates)
    "late_delivery": ("Order came almost an hour late, want a refund", "Delivery was delayed way past the ETA",
                      "Waited forever for this order, it was so late"),
    "rider_issue": ("Rider was rude and dropped the bag", "Delivery partner went to the wrong address",
                    "The delivery boy was unprofessional, food spilled from his bag"),
    "missing_item": ("Raita and one biryani were missing from the order", "Item missing, only got half the order",
                     "Double ka meetha was missing"),
    "food_quality": ("Biryani tasted stale and oily", "Rice was undercooked and bland", "Mutton was burnt"),
}


def _ticket_text(order_id: str, reason: str) -> str:
    options = TICKET_TEXT[reason]
    return options[int(hashlib.sha1(order_id.encode()).hexdigest(), 16) % len(options)]


def to_memory_items(week: SynthWeek, company_id: str) -> list[MemoryItem]:
    """Order batches per branch-day, support tickets per branch-day and payout statements per platform-branch.
    Never includes the answer key. Like a real POS export, order rows say an order was refunded but not WHY:
    the reason is only in the customer's support ticket (free text), so someone has to read the tickets."""
    items: list[MemoryItem] = []
    grouped = defaultdict(list)
    for o in week.orders:
        grouped[(o.branch_id, o.ts.date())].append(o)
    for (branch, day), orders in sorted(grouped.items()):
        ref = f"synthetic:orders/{day.isoformat()}/{branch}"
        rows = [o.model_dump(mode="json", exclude={"refund_reason"}) for o in orders]
        content = {"branch_id": branch, "date": day.isoformat(), "orders": rows}
        items.append(MemoryItem(
            id=_mem_id(ref), company_id=company_id, partition_id=f"branch:{branch}", residency=Residency.IN,
            modality=Modality.TABLE, kind="order_batch", content=json.dumps(content, sort_keys=True),
            metadata={"branch_id": branch, "date": day.isoformat(), "order_count": len(orders)},
            source_ref=ref, created_at=datetime.combine(day, time(23, 59, 59), tzinfo=IST), synthetic=True))
        tickets = [{"order_id": o.order_id, "platform": o.platform, "text": _ticket_text(o.order_id, o.refund_reason)}
                   for o in orders if o.refund_reason]
        if tickets:
            tref = f"synthetic:tickets/{day.isoformat()}/{branch}"
            items.append(MemoryItem(
                id=_mem_id(tref), company_id=company_id, partition_id=f"branch:{branch}", residency=Residency.IN,
                modality=Modality.TABLE, kind="support_ticket_batch",
                content=json.dumps({"branch_id": branch, "date": day.isoformat(), "tickets": tickets}, sort_keys=True),
                metadata={"branch_id": branch, "date": day.isoformat(), "ticket_count": len(tickets)},
                source_ref=tref, created_at=datetime.combine(day, time(23, 59, 59), tzinfo=IST), synthetic=True))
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
