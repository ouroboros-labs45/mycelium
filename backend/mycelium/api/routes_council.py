"""Council HTTP routes: GET /api/council (sessions, newest first), POST /api/council (convene on one question)."""

from __future__ import annotations

from datetime import date
from typing import Callable

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..cells.council import sessions
from ..contracts.cell import Task
from ..contracts.common import new_id
from ..runtime import Organism


class ConveneIn(BaseModel):
    question: str | None = None
    outlet_id: str = "hyd-banjara"
    item: str = "chicken_dum"
    price_delta_pct: float = Field(10, ge=-30, le=30)
    day: date | None = None


def make_router(get_org: Callable[[], Organism]) -> APIRouter:
    router = APIRouter()

    def _view(org, s):
        d = s.model_dump(mode="json")
        dec = org.ledger.get(s.decision_id) if s.decision_id else None
        d["decision_status"] = dec.approval_status if dec else None
        if dec and dec.approval_status in ("approved", "executed", "rejected"):
            d["status"] = "decided"
        return d

    @router.get("/api/council")
    def list_sessions():
        org = get_org()
        return [_view(org, s) for s in sorted(sessions(org), key=lambda s: s.created_at, reverse=True)]

    @router.post("/api/council")
    async def convene(body: ConveneIn):
        org = get_org()
        payload = body.model_dump(mode="json", exclude_none=True)
        try:
            decs = await org.submit(Task(id=new_id("task"), company_id=org.config.id, kind="council.convene",
                                         payload=payload))
        except ValueError as e:
            raise HTTPException(422, str(e)) from None
        s = next((x for x in sessions(org) if decs and x.decision_id == decs[0].id), None)
        return {"session": _view(org, s) if s else None, "decisions": [d.model_dump(mode="json") for d in decs]}

    return router
