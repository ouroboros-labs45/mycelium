"""Reproduce synthetic controls with PYTHONPATH=backend python scripts/compare_baselines.py."""
import asyncio
import json
import os
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal

from mycelium.cells.payout_reconciler import reconcile_statement
from mycelium.cells.procurement_haggler import LOOKBACK_DAYS, COUNTER_UNDER_BEST
from mycelium.cells.ratings_sleuth import classify_ticket
from mycelium.contracts import Task
from mycelium.demo.procurement import DEFAULT_START, owner_verdict, run_scenario
from mycelium.runtime import bootstrap
from mycelium.seed import load_company
from mycelium.synth import generate_week, to_memory_items
from mycelium.synth.suppliers import generate_quotes


def static_policy(quotes, *, grade, specialist):
    """Same trailing-window comparison, optionally partitioned by category or grade."""
    history = defaultdict(list)
    rejected = 0
    for q in quotes:
        now = datetime.fromisoformat(q.quoted_at)
        key = (q.category if specialist else None, q.item, q.grade if grade else None)
        prices = [price for t, price in history[key] if now - timedelta(days=LOOKBACK_DAYS) <= t < now]
        offer = round(min(q.price_per_kg, min(prices) * COUNTER_UNDER_BEST), 1) if prices else q.price_per_kg
        ok, _ = owner_verdict(dict(item=q.item, grade=q.grade, counter_price=offer))
        rejected += int(not ok)
        history[key].append((now, q.price_per_kg))
    return rejected


async def buyers(seed):
    quotes = [q for w in range(4) for q in generate_quotes(seed, DEFAULT_START + timedelta(weeks=w), w)]
    org = bootstrap(load_company())
    try:
        weeks = await run_scenario(org, weeks=4, seed=seed)
        assert sum(w["approved"] + w["rejected"] for w in weeks) == len(quotes)
        return dict(seed=seed, quotes=len(quotes),
                    generalist=static_policy(quotes, grade=False, specialist=False),
                    grade_aware=static_policy(quotes, grade=True, specialist=False),
                    fixed_specialists=static_policy(quotes, grade=True, specialist=True),
                    adaptive=sum(w["rejected"] for w in weeks))
    finally:
        org.close()


def identities(findings):
    return {(f["kind"], f["order_id"], Decimal(f["claim_inr"])) for f in findings}


async def payouts(seed):
    org = bootstrap(load_company())
    try:
        week = generate_week(seed, date(2026, 12, 14))
        items = to_memory_items(week, org.config.id)
        tickets, orders, statements = {}, {}, []
        for item in items:
            data = json.loads(item.content)
            if item.kind == "support_ticket_batch":
                tickets.update({t["order_id"]: classify_ticket(t["text"]) for t in data["tickets"]})
            elif item.kind == "order_batch":
                orders.update({o["order_id"]: o for o in data["orders"]})
            elif item.kind == "payout_statement":
                statements.append(data)
        def plain(mapping):
            return identities(f for s in statements for f in reconcile_statement(s, mapping))
        isolated = plain(orders)
        joined = plain({oid: {**o, "refund_reason": tickets.get(oid)} for oid, o in orders.items()})
        org.ingest(items)
        await org.submit(Task(id="triage", company_id=org.config.id, kind="ratings.triage_refunds"))
        records = await org.submit(Task(id="reconcile", company_id=org.config.id, kind="payout.weekly_reconcile"))
        shared = set()
        for rec in records:
            if rec.decision_type == "payout.reconcile":
                report = org.hivemind.read(rec.proposed_action.params["report_memory_id"], "dept:finance")
                shared |= identities(json.loads(report.content)["findings"])
        truth = {(k.kind.value, k.order_id, k.loss_inr) for k in week.answer_key}
        result = dict(seed=seed, planted=len(truth))
        for method, found in (("isolated", isolated), ("join", joined), ("shared", shared)):
            result[method] = {"correct": len(found & truth), "false": len(found - truth)}
        return result
    finally:
        org.close()


async def main():
    os.environ["MYCELIUM_LLM"] = "stub"
    print(json.dumps({"buyer_rejections": [await buyers(i) for i in (11, 41, 87)],
                      "payouts": [await payouts(i) for i in (7, 41, 87)]}, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
