"""Memory fission routes (v0.2, behind MYCELIUM_FISSION=1; every route is 404 when the flag is off).

GET  /api/fission/status       -> {enabled, example_available}   (the UI probes this)
POST /api/fission/preview      -> dry-run FissionReport (writes nothing)         body {plan?}  default = example plan
POST /api/fission/propose      -> PROPOSED org.fission EvolutionRecord + report  body {plan?}
GET  /api/fission/{id}         -> {record, plan, report}   (?full=1 adds every placement)
Approve with the existing POST /api/evolution/{id}/approve.
"""

from __future__ import annotations

from typing import Callable

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..fission import FissionPlan, fission_enabled, service
from ..fission.example import SEED_COMPANY, example_plan


class PlanIn(BaseModel):
    plan: FissionPlan | None = None


def _flag() -> None:
    if not fission_enabled():
        raise HTTPException(404, "Not Found")


def _strip(report: dict, full: bool) -> dict:
    if not full:
        report = {**report, "placements": []}
    return report


def make_router(org: Callable) -> APIRouter:
    r = APIRouter(dependencies=[Depends(_flag)])

    def plan_of(body: PlanIn) -> FissionPlan:
        return body.plan or example_plan(org().config)


    @r.post("/api/fission/preview")
    def preview(body: PlanIn = PlanIn(), full: bool = False):
        return _strip(service.preview(org(), plan_of(body)).model_dump(mode="json"), full)

    @r.post("/api/fission/propose")
    def propose(body: PlanIn = PlanIn()):
        o = org()
        rec = service.propose(o, plan_of(body))
        _, rep = service.load(o, rec.id)
        return {"record": rec.model_dump(mode="json"), "report": _strip(rep.model_dump(mode="json"), False)}

    @r.get("/api/fission/{record_id}")
    def get(record_id: str, full: bool = False):
        o = org()
        try:
            plan, rep = service.load(o, record_id)
            from ..evolution import OrgEvolution
            rec = OrgEvolution(o).get(record_id)
        except KeyError:
            raise HTTPException(404, record_id)
        return {"record": rec.model_dump(mode="json"), "plan": plan.model_dump(mode="json"),
                "report": _strip(rep.model_dump(mode="json"), full)}

    outer = APIRouter()

    @outer.get("/api/fission/status")  # always answers (no 404 when off), so the UI probe is quiet in the console
    def status():
        on = fission_enabled()
        return {"enabled": on, "example_available": on and org().config.id == SEED_COMPANY}

    outer.include_router(r)
    return outer

