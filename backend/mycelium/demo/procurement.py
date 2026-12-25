"""Scenario "the first SPLIT": N weeks of supplier quotes through the Procurement Haggler, with a
simulated owner approving or rejecting each counter-offer, and the evolution engine evaluated at the
end of every week.

Week 0: only standard-grade suppliers. The generalist haggler's counters are fair, the owner approves.
Week 1: premium meat suppliers (country chicken, young lamb) start quoting. The grade-blind generalist
        counters premium mutton at standard-mutton prices, the owner rejects ("insulting offer, we'd lose
        the supplier"), override rate in 'meat' jumps -> split.v1 fires at the end of the week.
Week 2+: the 'meat' specialist compares like with like; overrides fall. metrics_after shows it.

The owner simulator knows the ASSUMED fair price (synth.suppliers.FAIR_PRICE); the haggler never does.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from ..contracts.cell import Task
from ..contracts.common import new_id
from ..contracts.decision import ApprovalStatus
from ..evolution import OrgEvolution
from ..synth.suppliers import FAIR_PRICE, generate_quotes, quote_memory_item

IST = ZoneInfo("Asia/Kolkata")
OWNER_MIN_FAIR_SHARE = 0.92  # owner rejects a counter under 92% of the fair price for that grade
DEFAULT_START = date(2026, 11, 30)  # three weeks ending 20 Dec 2026, before the slice's payout week
KV_PROGRESS = "demo_procurement_weeks_done"


def owner_verdict(params: dict) -> tuple[bool, str]:
    fair = FAIR_PRICE[(params["item"], params["grade"])]
    counter = float(params["counter_price"])
    if counter >= OWNER_MIN_FAIR_SHARE * fair:
        return True, ""
    return False, (f"INR {counter:.0f}/kg for {params['grade']} {params['item']} is an insulting offer "
                   f"(fair is ~INR {fair:.0f}); we'd lose the supplier. Compare like with like.")


async def run_week(org, week_index: int, *, seed: int = 11, start: date = DEFAULT_START,
                   premium_from_week: int = 1) -> dict:
    week_start = start + timedelta(weeks=week_index)
    quotes = generate_quotes(seed, week_start, week_index, premium_from_week=premium_from_week)
    approved = rejected = 0
    for q in quotes:
        mem = quote_memory_item(q, org.config.id)
        org.clock.set(datetime.fromisoformat(q.quoted_at))
        org.ingest([mem])
        recs = await org.submit(Task(id=new_id("task"), company_id=org.config.id, kind="procurement.quote",
                                     partition_id="dept:procurement",
                                     payload={"quote_memory_id": mem.id, "category": q.category}))
        org.clock.advance(minutes=20)  # owner looks at it a bit later
        for r in recs:
            if r.approval_status != ApprovalStatus.PENDING:
                continue
            ok, why = owner_verdict(r.proposed_action.params)
            if ok:
                await org.approve(r.id, by="owner")
                approved += 1
            else:
                await org.reject(r.id, by="owner", reason=why)
                rejected += 1
    end = datetime.combine(week_start + timedelta(days=7), time(0, 0), tzinfo=IST)
    org.clock.set(end)
    evo = await OrgEvolution(org).run_window(end)
    org.kv.set(org.config.id, KV_PROGRESS, week_index + 1)
    return {"week_index": week_index, "week_start": week_start.isoformat(), "quotes": len(quotes),
            "approved": approved, "rejected": rejected, "evolution": [e.id for e in evo]}


async def run_scenario(org, weeks: int = 3, **kw) -> list[dict]:
    """Run the remaining weeks (idempotent across restarts: continues where it stopped)."""
    done = org.kv.get(org.config.id, KV_PROGRESS, 0)
    return [await run_week(org, i, **kw) for i in range(done, weeks)]
