"""Demo: the Dubai outlet's data is UAE-resident, so the India-hosted Prep Forecaster is blocked by PolicyGuard
when it tries to act there. After a window of denials, federate.v1 proposes growing a local Dubai cell; the owner
approves it in the glass box and control of Dubai prep moves to that cell."""

from __future__ import annotations

from ..contracts import Task, new_id
from ..contracts.evolution import EvolutionKind
from ..evolution import OrgEvolution

DUBAI = "dubai-karama"


async def ask_dubai_forecasts(org, days=("2026-12-22", "2026-12-23")):
    out = []
    for day in days:
        out += await org.submit(Task(id=new_id("task"), company_id=org.config.id, kind="prep.forecast",
                                     payload={"outlet_id": DUBAI, "day": day}))
    return out


async def run_federation(org, *, approve: bool = False):
    """Returns (denied decisions, federate record or None, decisions after approval)."""
    denied = await ask_dubai_forecasts(org)
    org.clock.advance(hours=1)  # window end is exclusive
    evo = OrgEvolution(org)
    fed = next((r for r in await evo.run_window() if r.kind == EvolutionKind.FEDERATE), None)
    after = []
    if fed and approve:
        await evo.approve(fed.id, by="owner")
        after = await ask_dubai_forecasts(org, days=("2026-12-24",))
    return denied, fed, after
