"""Scenario "Noor Umrah Tours": ten weeks around a Ramadan pulse, through the same engine as the biryani company.

Every week the synthetic feed (synth.umrah) delivers bookings, cancellations, visa applications and hotel quotes in
time order. Cells do the work; a simulated owner approves or rejects what reaches them; at the end of every week the
evolution engine runs one window:
  * weeks 0-1  Hotels Desk (a generalist) counters fairly, the owner approves.
  * week 2     band-A hotels (under 300 m from the Haram) start quoting; the band-blind generalist counters them at
               band-B prices, the owner rejects, override rate jumps -> split.v1 fires: Makkah and Madinah specialists.
  * weeks 3-6  Ramadan pulse: sales is busy.
  * weeks 7-8  after Eid nothing new sells; Seasonal Sales sits idle -> hibernate (auto, owner notified).
  * week 9     the first booking of the next season wakes it up.
The owner simulator knows the ASSUMED fair rates (synth.umrah.FAIR_SAR); the cells never do.
"""

from __future__ import annotations

from datetime import datetime, time, timedelta
from functools import lru_cache

from ..contracts.cell import Task
from ..contracts.common import new_id
from ..contracts.decision import ApprovalStatus
from ..contracts.evolution import EvolutionKind
from ..evolution import OrgEvolution
from ..synth.umrah import (FAIR_SAR, IST, WEEKS, UmrahDataset, booking_item, cancellation_item, generate_umrah,
                           quote_item, visa_item, week_start)

OWNER_MIN_FAIR_SHARE = 0.92  # owner rejects a hotel counter under 92% of the fair rate for that city + band
KV_PROGRESS = "demo_umrah_weeks_done"
SA_BRANCH = "makkah-ops"


@lru_cache(maxsize=2)
def dataset(seed: int = 2027) -> UmrahDataset:
    return generate_umrah(seed)


def owner_verdict(rec) -> tuple[bool, str]:
    """The simulated owner. Hotel counters are judged against the fair rate; everything else is approved,
    except visa submissions (human-only: a person handles the portal, so they stay pending)."""
    p = rec.proposed_action.params
    if rec.decision_type == "hotels.rate_counter":
        fair = FAIR_SAR[(p["city"], p["band"])]
        counter = float(p["counter_rate_sar"])
        if counter >= OWNER_MIN_FAIR_SHARE * fair:
            return True, ""
        return False, (f"SAR {counter:.0f} for a band-{p['band']} {p['city'].title()} hotel is an insulting offer "
                       f"(fair is ~SAR {fair:.0f}); they will stop answering us. Compare like with like: same city, "
                       f"same distance to the Haram.")
    return True, ""


async def _drive(org, task: Task) -> tuple[int, int]:
    """Submit one task, then let the owner look at whatever is pending. Returns (approved, rejected)."""
    ok = no = 0
    recs = await org.submit(task)
    org.clock.advance(minutes=20)
    for r in recs:
        if r.approval_status != ApprovalStatus.PENDING or r.proposed_action.kind == "visa.submit_application":
            continue  # human-only visa submissions wait for a person
        good, why = owner_verdict(r)
        if good:
            await org.approve(r.id, by="owner")
            ok += 1
        else:
            await org.reject(r.id, by="owner", reason=why)
            no += 1
    return ok, no


def _events(ds: UmrahDataset, week_index: int, cid: str) -> list[tuple[str, str, object]]:
    start = datetime.combine(week_start(week_index), time(0, 0), tzinfo=IST)
    end = start + timedelta(days=7)
    ev: list[tuple[str, str, object]] = []
    for b in ds.bookings:
        if start <= datetime.fromisoformat(b.booked_at) < end:
            ev.append((b.booked_at, "booking", b))
    for c in ds.cancellations:
        if start <= datetime.fromisoformat(c.requested_at) < end:
            ev.append((c.requested_at, "cancellation", c))
    for a in ds.visas:
        if start <= datetime.fromisoformat(a.submitted_at) < end:
            ev.append((a.submitted_at, "visa", a))
    for q in ds.quotes:
        if start <= datetime.fromisoformat(q.quoted_at) < end:
            ev.append((q.quoted_at, "quote", q))
    ev.sort(key=lambda e: (e[0], e[1]))
    return ev


async def run_event(org, at: str, what: str, obj, by_booking: dict, *, drive=None) -> tuple[int, int]:
    """One synthetic feed event through the engine at its own simulated time. ``drive`` (default: the simulated owner
    answers) lets the sandbox submit without answering. Returns (approved, rejected)."""
    cid = org.config.id
    org.clock.set(datetime.fromisoformat(at))
    if what == "booking":
        mem = booking_item(obj, cid)
        org.ingest([mem])
        task = Task(id=new_id("task"), company_id=cid, kind="sales.inquiry", partition_id="dept:sales",
                    payload={"booking_memory_id": mem.id})
    elif what == "cancellation":
        mem = cancellation_item(obj, cid)
        org.ingest([mem])
        task = Task(id=new_id("task"), company_id=cid, kind="sales.cancellation", partition_id="dept:sales",
                    payload={"cancellation_memory_id": mem.id,
                             "booking_memory_id": booking_item(by_booking[obj.booking_id], cid).id})
    elif what == "visa":
        mem = visa_item(obj, cid)
        org.ingest([mem])
        task = Task(id=new_id("task"), company_id=cid, kind="visa.check", partition_id="dept:ops",
                    payload={"application_memory_id": mem.id, "visa_type": obj.visa_type})
    else:
        mem = quote_item(obj, cid)
        org.ingest([mem])
        task = Task(id=new_id("task"), company_id=cid, kind="hotels.quote", partition_id="dept:ops",
                    payload={"quote_memory_id": mem.id, "city": obj.city, "band": obj.band})
    return await (drive or _drive)(org, task)


async def run_week(org, week_index: int, *, seed: int = 2027) -> dict:
    cid, ds = org.config.id, dataset(seed)
    by_booking = {b.booking_id: b for b in ds.bookings}
    counts = {"booking": 0, "cancellation": 0, "visa": 0, "quote": 0}
    approved = rejected = 0
    for at, what, obj in _events(ds, week_index, cid):
        counts[what] += 1
        a, r = await run_event(org, at, what, obj, by_booking)
        approved, rejected = approved + a, rejected + r
    end = datetime.combine(week_start(week_index) + timedelta(days=7), time(0, 0), tzinfo=IST)
    org.clock.set(end)
    evo = await OrgEvolution(org).run_window(end)
    org.kv.set(cid, KV_PROGRESS, week_index + 1)
    return {"week_index": week_index, "week_start": week_start(week_index).isoformat(), **counts,
            "approved": approved, "rejected": rejected,
            "evolution": [{"id": e.id, "kind": e.kind.value, "rule": e.rule_id, "cells": e.subject_cell_ids,
                           "status": e.status.value} for e in evo]}


async def run_weeks(org, upto: int, **kw) -> list[dict]:
    """Run the remaining weeks up to (not including) ``upto`` (idempotent across restarts)."""
    done = org.kv.get(org.config.id, KV_PROGRESS, 0)
    return [await run_week(org, i, **kw) for i in range(done, min(upto, WEEKS))]


async def run_umrah_federation(org, *, approve: bool = False, seed: int = 2027):
    """Rooming lists for the Makkah groups. Saudi pilgrim manifests live in branch:makkah-ops (SA), so the
    India-hosted Hotels Desk is denied; federate.v1 proposes a local Makkah cell. Returns
    (denied decisions, federate record or None, decisions after approval)."""
    from ..synth.umrah import manifest_item

    ds = dataset(seed)

    async def ask(manifests) -> list:
        out = []
        for m in manifests:
            out += await org.submit(Task(
                id=new_id("task"), company_id=org.config.id, kind="hotels.rooming_list", partition_id=f"branch:{SA_BRANCH}",
                payload={"manifest_memory_id": manifest_item(m, org.config.id).id, "manifest_id": m["manifest_id"],
                         "group_id": m["group_id"], "city": m["city"], "branch_id": SA_BRANCH}))
        return out

    denied = await ask(ds.manifests[:2])
    org.clock.advance(hours=1)  # window end is exclusive
    evo = OrgEvolution(org)
    fed = next((r for r in await evo.run_window() if r.kind == EvolutionKind.FEDERATE), None)
    after = []
    if fed and approve:
        await evo.approve(fed.id, by="owner")
        after = await ask(ds.manifests[2:])
    return denied, fed, after
