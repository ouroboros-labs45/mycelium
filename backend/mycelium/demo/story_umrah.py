"""The Noor Umrah Tours story (SYNTHETIC): same one-click button as the biryani company, same engine.

Each step is idempotent: the weekly scenario keeps its own progress in kv, so a step only runs the weeks it is
missing, and demo.story records finished steps (safe to press twice, safe across restarts).
Order = the pitch: data -> visa desk -> hotels SPLIT -> Ramadan pulse -> post-Eid HIBERNATE -> WAKE -> federation.
"""

from __future__ import annotations

from collections import Counter

from ..contracts.evolution import EvolutionKind, EvolutionStatus
from ..evolution import OrgEvolution

STEPS: list[tuple[str, str]] = [
    ("seed_data", "Load Noor's standing data: Saudi hotel vendors and rooming manifests (kept in Saudi Arabia)"),
    ("visa_checks", "Visa Desk checks the first two weeks of applications (submissions are always a person's job)"),
    ("hotels_split", "Hotels Desk negotiates room blocks; band-A quotes break the generalist, so it SPLITS into Makkah and Madinah"),
    ("ramadan_pulse", "Ramadan pulse: bookings and visa work peak, the owner's override rate stays low"),
    ("post_eid_hibernate", "After Eid nothing sells: Seasonal Sales hibernates by itself (no deletion, nothing lost)"),
    ("wake", "The first early-bird booking of the next season wakes Seasonal Sales up"),
    ("federation", "Pilgrim manifests must stay in Saudi Arabia: blocked decisions make the organism propose a local Makkah cell"),
    ("summary", "What the organism did on its own, and what it asked you for"),
]


def _evo(org):
    return OrgEvolution(org).records()


async def run_step(org, step: str) -> str:
    cid = org.config.id
    from . import umrah as sc
    if step == "seed_data":
        from ..synth.umrah import to_memory_items
        ids = org.ingest(to_memory_items(sc.dataset(), cid))
        return f"{len(ids)} standing memories in branch:makkah-ops (SA); weekly feeds arrive as the weeks run"
    if step == "visa_checks":
        weeks = await sc.run_weeks(org, 2)
        recs = [r for r in org.ledger.list(cid, cell_id="cell_visa_desk", limit=100000)]
        asks = sum(r.proposed_action.kind == "visa.request_documents" for r in recs)
        subs = sum(r.proposed_action.kind == "visa.submit_application" for r in recs)
        return (f"{sum(w['visa'] for w in weeks)} applications checked: {asks} sent back for missing documents or "
                f"short passport validity, {subs} drafts waiting for a person to file")
    if step == "hotels_split":
        await sc.run_weeks(org, 3)
        hot = [d for d in org.ledger.list(cid, cell_id="cell_hotels_desk", limit=100000)
               if d.decision_type == "hotels.rate_counter"]
        quotes = len(hot)
        rej = sum(d.approval_status.value == "rejected" for d in hot)
        split = next((r for r in _evo(org) if r.kind == EvolutionKind.SPLIT and r.status != EvolutionStatus.PROPOSED), None)
        if not split:
            raise RuntimeError("expected hotels_desk to split (Makkah / Madinah)")
        kids = [org.cells[c].name for c in split.result_cell_ids]
        return f"{quotes} hotel quotes, {rej} counters overridden by the owner, then SPLIT into {' + '.join(kids)}"
    if step == "ramadan_pulse":
        weeks = await sc.run_weeks(org, 7)
        bookings = sum(w["booking"] for w in weeks)
        rej = sum(w["rejected"] for w in weeks)
        return (f"{bookings} bookings and {sum(w['cancellation'] for w in weeks)} cancellations over {len(weeks)} weeks; "
                f"{rej} owner overrides (specialists compare like with like)")
    if step == "post_eid_hibernate":
        await sc.run_weeks(org, 9)
        hib = next((r for r in _evo(org) if r.kind == EvolutionKind.HIBERNATE and r.status != EvolutionStatus.PROPOSED), None)
        if not hib:
            raise RuntimeError("expected seasonal_sales to hibernate after Eid")
        return f"{org.cells[hib.subject_cell_ids[0]].name} hibernated automatically: {hib.reason[:140]}"
    if step == "wake":
        await sc.run_weeks(org, 10)
        wake = next((r for r in _evo(org) if r.kind == EvolutionKind.WAKE), None)
        if not wake:
            raise RuntimeError("expected seasonal_sales to wake on the first new booking")
        return f"{org.cells[wake.subject_cell_ids[0]].name} woke on the first booking of the new season (status {org.cells[wake.subject_cell_ids[0]].status.value})"
    if step == "federation":
        denied, fed, _ = await sc.run_umrah_federation(org)
        if not fed:
            raise RuntimeError("expected a FEDERATE proposal for branch:makkah-ops")
        return (f"{len(denied)} decisions blocked by PolicyGuard (SA data from an India cell); proposal waits for your "
                f"approval: {fed.reason[:140]}")
    if step == "summary":
        recs = _evo(org)
        kinds = Counter(r.kind.value for r in recs if r.status != EvolutionStatus.PROPOSED)
        pending = [r for r in recs if r.status == EvolutionStatus.PROPOSED]
        decs = org.ledger.list(cid, limit=100000)
        human = sum(d.proposed_action.kind == "visa.submit_application" for d in decs)
        active = sum(c.status.value == "active" for c in org.cells.values())
        return (f"{len(decs)} decisions, {active} active cells; evolution: "
                + ", ".join(f"{n} x {k}" for k, n in sorted(kinds.items()))
                + f"; {len(pending)} proposal(s) waiting for you; {human} visa drafts reserved for a person")
    raise ValueError(step)
