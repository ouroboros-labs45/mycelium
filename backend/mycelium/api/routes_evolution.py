"""Org evolution routes (axis 1 SPLIT/MERGE + their reasons) and the SYNTHETIC procurement scenario.

GET  /api/evolution                    -> every EvolutionRecord (newest first) incl. checks, reason, metrics
POST /api/evolution/{id}/approve       -> owner approves a PROPOSED (owner-gated) change
POST /api/evolution/{id}/reject {reason} -> owner says no to a PROPOSED change
POST /api/evolution/{id}/revert {reason} -> undo an applied SPLIT (logged as its own record)
POST /api/demo/procurement {weeks}     -> run the remaining scenario weeks (resumable)
"""

from __future__ import annotations

from typing import Callable

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..evolution import OrgEvolution


class RevertIn(BaseModel):
    reason: str = "owner reverted"


class RejectIn(BaseModel):
    reason: str = "owner rejected (no reason given)"


class ScenarioIn(BaseModel):
    weeks: int = Field(3, ge=1, le=8)


def make_router(org: Callable) -> APIRouter:
    r = APIRouter()

    @r.get("/api/evolution")
    def list_evolution():
        recs = OrgEvolution(org()).records()
        return [x.model_dump(mode="json") for x in reversed(recs)]

    @r.post("/api/evolution/{record_id}/approve")
    async def approve(record_id: str):
        try:
            return (await OrgEvolution(org()).approve(record_id)).model_dump(mode="json")
        except KeyError:
            raise HTTPException(404, record_id)
        except ValueError as e:
            raise HTTPException(409, str(e))

    @r.post("/api/evolution/{record_id}/reject")
    def reject(record_id: str, body: RejectIn = RejectIn()):
        try:
            return OrgEvolution(org()).reject(record_id, reason=body.reason).model_dump(mode="json")
        except KeyError:
            raise HTTPException(404, record_id)
        except ValueError as e:
            raise HTTPException(409, str(e))

    @r.post("/api/evolution/{record_id}/revert")
    async def revert(record_id: str, body: RevertIn):
        try:
            return (await OrgEvolution(org()).revert(record_id, body.reason)).model_dump(mode="json")
        except KeyError:
            raise HTTPException(404, record_id)
        except ValueError as e:
            raise HTTPException(409, str(e))

    @r.post("/api/demo/procurement")
    async def demo_procurement(body: ScenarioIn):
        from ..demo.procurement import run_scenario
        return {"weeks": await run_scenario(org(), weeks=body.weeks), "synthetic": True}

    return r
