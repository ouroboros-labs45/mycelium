"""Procurement Haggler: counters supplier quotes using the price memory in the hivemind.

One task per incoming quote (``procurement.quote``, payload ``{quote_memory_id}``). The cell looks up
earlier quotes for the same item in ``dept:procurement`` and drafts a counter-offer a little under the
best earlier price. Counter-offers reach a supplier, so they are owner-gated by the dial (SUGGEST at
start) and by the ``supplier_commit_50k`` human-touch line.

All imported quotes compare item and grade from the start. Only the synthetic teaching
scenario replays the earlier grade-blind buyer to demonstrate what triggered a split.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from decimal import Decimal

from .. import llm
from ..contracts.cell import Task
from ..contracts.common import Currency, Money, Residency, new_id
from ..contracts.decision import DecisionRecord, ProposedAction
from ..contracts.hivemind import MemoryItem, Modality
from ..domain.procurement import CATEGORIES, COUNTER_CAPABILITY, COUNTER_DECISION_TYPE, QUOTE_KIND, category_of
from .base import BaseCell

PARTITION = "dept:procurement"
COUNTER_UNDER_BEST = 0.97  # counter 3% under the best earlier quote
LOOKBACK_DAYS = 28
MAX_EVIDENCE = 5


def scope_of(capabilities: list[str]) -> tuple[str, ...]:
    """Categories this haggler covers; empty tuple = generalist (all categories)."""
    if COUNTER_CAPABILITY in capabilities:
        return ()
    return tuple(c.rsplit(".", 1)[1] for c in capabilities
                 if c.startswith(COUNTER_CAPABILITY + ".") and c.rsplit(".", 1)[1] in CATEGORIES)


def counter_capability(capabilities: list[str], category: str) -> str:
    return COUNTER_CAPABILITY if COUNTER_CAPABILITY in capabilities else f"{COUNTER_CAPABILITY}.{category}"


class ProcurementHaggler(BaseCell):
    kind = "procurement_haggler"
    splittable = True
    task_prefixes = ("procurement.quote",)

    def accepts(self, task: Task) -> bool:
        scope = scope_of(self.cell.capabilities)
        if not scope:
            return True
        cat = task.payload.get("category")
        return cat in scope if cat else False

    async def handle(self, task: Task, ctx) -> list[DecisionRecord]:
        qmem = self.read_input(task, ctx, "quote_memory_id", PARTITION)
        q = json.loads(qmem.content)
        scope = scope_of(self.cell.capabilities)
        teaching = qmem.synthetic and qmem.source_ref.startswith(("synthetic:supplier_quote/", "sim:quote/"))
        grade_aware = bool(scope) or not teaching
        imported = qmem.metadata.get("source") in {"user_added", "user_pasted"}
        quoted_at = datetime.fromisoformat(q["quoted_at"])

        refs = []
        for m in ctx.hivemind.query("", PARTITION, partitions=[PARTITION], kinds=[QUOTE_KIND], k=1000,
                                    company_id=ctx.company_id):
            if imported and m.metadata.get("source") not in {"user_added", "user_pasted"}:
                continue
            r = json.loads(m.content)
            if m.id == qmem.id or r["item"] != q["item"]:
                continue
            if grade_aware and r["grade"] != q["grade"]:
                continue
            t = datetime.fromisoformat(r["quoted_at"])
            if quoted_at - timedelta(days=LOOKBACK_DAYS) <= t < quoted_at:  # no peeking at later quotes
                refs.append((r["price_per_kg"], m.id, r))
        refs.sort(key=lambda x: x[0])

        quote_price = float(q["price_per_kg"])
        if refs:
            best = refs[0][0]
            counter = round(min(quote_price, best * COUNTER_UNDER_BEST), 1)
        else:
            best, counter = None, quote_price  # no memory yet: accept and start remembering
        accept = counter >= quote_price
        saving = round((quote_price - counter) * q["qty_kg"], 2)
        basis = "item+grade" if grade_aware else "item"

        ref_lines = "\n".join(f"- {r['supplier_name']} {r['item']} ({r['grade']}) INR {p}/kg on {r['quoted_at'][:10]}"
                              for p, _, r in refs[:20])
        buyer = ctx.config.name if imported else "a Hyderabad biryani kitchen"
        prompt = (f"You are the procurement haggler for {buyer}. Scope: "
                  f"{', '.join(scope) or 'all items'}. Compare by {basis}.\nQuote: {q['supplier_name']} offers "
                  f"{q['qty_kg']} kg {q['item']} ({q['grade']}) at INR {quote_price}/kg.\nEarlier quotes:\n"
                  f"{ref_lines or '(none)'}\nDraft a short, polite counter-offer message in English.")
        needs_reference = imported and not refs
        if needs_reference:
            prompt = "Ask the supplier for their best quote without committing to a purchase."
            fallback = f"Please confirm your best price for {q['item']} ({q['grade']}). No purchase is confirmed."
        elif accept:
            fallback = (f"Namaste {q['supplier_name']}, thank you. We accept INR {quote_price}/kg for "
                        f"{q['qty_kg']} kg {q['item']} ({q['grade']}). Please confirm delivery slot.")
        else:
            fallback = (f"Namaste {q['supplier_name']}, thank you for the quote of INR {quote_price}/kg for "
                        f"{q['qty_kg']} kg {q['item']} ({q['grade']}). We have recent offers near INR {best}/kg. "
                        f"Can you do INR {counter}/kg? We can confirm today and pay on delivery.")
        rec_id = new_id("dec")
        res = llm.complete(ctx, purpose="procurement.draft", prompt=prompt, fallback=fallback, decision_id=rec_id)

        cat = category_of(q["item"])
        cap = counter_capability(self.cell.capabilities, cat)
        total = Decimal(str(round(counter * q["qty_kg"], 2)))
        why = (f"accept: quote INR {quote_price}/kg is at or under the best earlier {basis} price" if accept else
               f"counter INR {counter}/kg = 3% under best earlier {basis} quote INR {best}/kg "
               f"({len(refs)} earlier quotes); saves ~INR {saving:,.0f}")
        if needs_reference:
            why = "No earlier quote for this item and grade. Request another price before committing."
        rec = DecisionRecord(
            id=rec_id, company_id=ctx.company_id, cell_id=self.cell.id, partition_id=PARTITION,
            decision_type=COUNTER_DECISION_TYPE, capability=cap,
            proposed_action=ProposedAction(
                kind="supplier.request_price" if needs_reference else ("supplier.accept_quote" if accept else "supplier.send_counter_offer"), capability=cap,
                params={"quote_id": q["quote_id"], "supplier_id": q["supplier_id"],
                        "supplier_name": q["supplier_name"], "item": q["item"], "grade": q["grade"],
                        "cluster": cat, "qty_kg": q["qty_kg"], "quote_price": quote_price,
                        "counter_price": counter, "reference_price": best, "reference_basis": basis,
                        "reference_count": len(refs), "est_saving_inr": saving, "llm_stub": res.stub},
                amount=Money(amount=total, currency=Currency.INR), target_partition=PARTITION,
                external_facing=True, reversible=True, tags=["procurement"], draft=res.text),
            rationale=why, evidence_memory_ids=[qmem.id] + [mid for _, mid, _ in refs[:MAX_EVIDENCE]],
            token_cost=res.tokens_in + res.tokens_out, cost_usd=res.cost_usd,
            reward_estimate={"margin": saving}, created_at=ctx.now())
        return [rec]

    async def apply(self, decision: DecisionRecord, ctx) -> dict:
        p = decision.proposed_action
        msg = MemoryItem(
            id=new_id("mem"), company_id=decision.company_id, partition_id=PARTITION, residency=Residency.IN,
            modality=Modality.TEXT, kind="supplier_message", content=p.draft or "",
            metadata={"decision_id": decision.id, "supplier_id": p.params.get("supplier_id"),
                      "counter_price": p.params.get("counter_price"), "outbox": "simulated"},
            source_ref=f"cell:{self.cell.id}", author_cell_id=self.cell.id, created_at=ctx.now())
        ctx.hivemind.write(msg, self.cell.id)
        ctx.hivemind.link(decision.id, [msg.id])
        return {"supplier_message_memory_id": msg.id, "outbox": "simulated"}
