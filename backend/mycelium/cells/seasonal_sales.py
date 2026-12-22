"""Seasonal Sales: quotes for new Umrah bookings and refunds for cancellations.

Umrah demand is seasonal (Ramadan pulse, then near zero after Eid, then a Hajj blackout), so this cell is marked
``seasonal``: when it has had nothing to do for ``retire_idle_windows`` windows, the evolution engine HIBERNATES it
(automatically; it costs nothing while asleep) instead of proposing to retire it. The first new inquiry of the
next season wakes it up again (Organism.route -> OrgEvolution.wake).

Tasks (everything is read from ``dept:sales``):
  * ``sales.inquiry``       payload ``{booking_memory_id}``       -> ``sales.send_quote`` (external, owner sees it)
  * ``sales.cancellation``  payload ``{cancellation_memory_id}``  -> ``sales.refund`` (AUTO by default; the seed
                                                                    line ``refund_over_25k`` pulls big ones to the owner)
``params.cluster`` is the package (economy / standard / premium).
"""

from __future__ import annotations

import json
from decimal import Decimal

from .. import llm
from ..contracts.cell import Task
from ..contracts.common import Currency, Money, Residency, new_id
from ..contracts.decision import DecisionRecord, ProposedAction
from ..contracts.hivemind import MemoryItem, Modality
from ..domain.umrah import PARTITION_SALES
from .base import BaseCell

CAP_QUOTE, CAP_REFUND = "sales.send_quote", "sales.refund"


class SeasonalSales(BaseCell):
    kind = "seasonal_sales"
    task_prefixes = ("sales.",)
    seasonal = True  # read by the evolution engine: idle -> HIBERNATE, not RETIRE

    async def handle(self, task: Task, ctx) -> list[DecisionRecord]:
        if task.kind == "sales.cancellation":
            return await self._refund(task, ctx)
        return await self._quote(task, ctx)

    async def _quote(self, task: Task, ctx) -> list[DecisionRecord]:
        mem = ctx.hivemind.read(task.payload["booking_memory_id"], PARTITION_SALES)
        b = json.loads(mem.content)
        rec_id = new_id("dec")
        fallback = (f"Assalamu alaikum {b['lead_name']}, thank you for your Umrah inquiry. Our {b['package']} package "
                    f"for {b['pax']} pilgrim(s), travelling around {b['travel_date']}, is INR {b['price_per_head_inr']:,} "
                    f"per person (INR {b['total_inr']:,} in total, {b['season'].replace('_', ' ')} rate). Visa support "
                    f"and hotels in Makkah and Madinah are included.")
        res = llm.complete(ctx, purpose="sales.draft", decision_id=rec_id, fallback=fallback,
                           prompt=f"Draft a warm quote message for an Umrah {b['package']} package, {b['pax']} pilgrims.")
        return [DecisionRecord(
            id=rec_id, company_id=ctx.company_id, cell_id=self.cell.id, partition_id=PARTITION_SALES,
            decision_type="sales.quote", capability=CAP_QUOTE,
            proposed_action=ProposedAction(
                kind="sales.send_quote", capability=CAP_QUOTE, target_partition=PARTITION_SALES,
                amount=Money(amount=Decimal(b["total_inr"]), currency=Currency.INR), external_facing=True,
                reversible=True, tags=["sales"], draft=res.text,
                params={"booking_id": b["booking_id"], "package": b["package"], "cluster": b["package"],
                        "pax": b["pax"], "season": b["season"], "per_head_inr": b["price_per_head_inr"],
                        "llm_stub": res.stub}),
            rationale=(f"{b['pax']} pilgrim(s), {b['package']}, {b['season'].replace('_', ' ')} season rate "
                       f"INR {b['price_per_head_inr']:,}/head."),
            evidence_memory_ids=[mem.id], token_cost=res.tokens_in + res.tokens_out, cost_usd=res.cost_usd,
            reward_estimate={"margin": float(b["total_inr"]) * 0.12}, created_at=ctx.now())]

    async def _refund(self, task: Task, ctx) -> list[DecisionRecord]:
        cmem = ctx.hivemind.read(task.payload["cancellation_memory_id"], PARTITION_SALES)
        c = json.loads(cmem.content)
        bmem = ctx.hivemind.read(task.payload["booking_memory_id"], PARTITION_SALES)
        b = json.loads(bmem.content)
        pct = c["refund_inr"] / b["total_inr"] if b["total_inr"] else 0.0
        return [DecisionRecord(
            id=new_id("dec"), company_id=ctx.company_id, cell_id=self.cell.id, partition_id=PARTITION_SALES,
            decision_type="sales.refund", capability=CAP_REFUND,
            proposed_action=ProposedAction(
                kind="sales.refund", capability=CAP_REFUND, target_partition=PARTITION_SALES,
                amount=Money(amount=Decimal(c["refund_inr"]), currency=Currency.INR), external_facing=False,
                reversible=True, tags=["sales", "refund"],
                params={"booking_id": b["booking_id"], "cancellation_id": c["cancellation_id"],
                        "package": b["package"], "cluster": b["package"], "refund_pct": round(pct, 2),
                        "reason": c["reason"]}),
            rationale=(f"Cancellation of {b['booking_id']} ({c['reason']}): refund INR {c['refund_inr']:,} = "
                       f"{pct:.0%} of INR {b['total_inr']:,}."),
            evidence_memory_ids=[cmem.id, bmem.id], created_at=ctx.now(), reward_estimate={"customer": 0.5})]

    async def apply(self, decision: DecisionRecord, ctx) -> dict:
        p = decision.proposed_action
        kind = "quote_message" if p.kind == "sales.send_quote" else "refund_entry"
        content = p.draft or json.dumps(p.params, sort_keys=True)
        mem = MemoryItem(
            id=new_id("mem"), company_id=decision.company_id, partition_id=PARTITION_SALES, residency=Residency.IN,
            modality=Modality.TEXT, kind=kind, content=content,
            metadata={"decision_id": decision.id, "booking_id": p.params.get("booking_id"), "outbox": "simulated"},
            source_ref=f"cell:{self.cell.id}", author_cell_id=self.cell.id, created_at=ctx.now())
        ctx.hivemind.write(mem, self.cell.id)
        ctx.hivemind.link(decision.id, [mem.id])
        return {"memory_id": mem.id}
