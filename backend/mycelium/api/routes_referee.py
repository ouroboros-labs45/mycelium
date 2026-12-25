"""Referee HTTP routes (wired in create_app):

    from .routes_referee import make_router
    app.include_router(make_router(org))     # `org` is the closure inside create_app that returns the Organism

GET  /api/referee/scoreboard?decision_type=&include_shocked=false&since=   -> everything ever logged
POST /api/referee/backtest {start_day, days, outlet_ids?, include_shocked?} -> runs the pre-registration loop,
                                                                          returns that run's scoreboard
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Callable

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..referee import SqliteReferee
from ..referee.backtest import run_backtest_detailed

LIMITS = [
    "Only the outcome of the action actually taken is observed (bandit problem).",
    "Small samples: read sample_count before trusting a win rate.",
    "The company and its ground truth are SYNTHETIC; 'llm' here is a seasonal-naive STUB until real LLM calls land.",
    "Samples with external shocks (heavy rain, platform outage, local event) are counted but excluded unless include_shocked.",
]


class BacktestIn(BaseModel):
    start_day: date = date(2026, 12, 1)
    days: int = Field(14, ge=1, le=90)
    outlet_ids: list[str] | None = None
    include_shocked: bool = False


def make_router(get_org: Callable[[], object]) -> APIRouter:
    router = APIRouter(prefix="/api/referee", tags=["referee"])
    cache: dict[int, SqliteReferee] = {}

    def referee() -> SqliteReferee:
        org = get_org()
        if id(org.db) not in cache:
            cache[id(org.db)] = SqliteReferee(org.db, org.config.id)
        return cache[id(org.db)]

    @router.get("/scoreboard")
    def scoreboard(decision_type: str | None = None, include_shocked: bool = False, since: datetime | None = None):
        board = referee().scoreboard(decision_type, since=since, include_shocked=include_shocked)
        return {"scoreboard": board.model_dump(mode="json"), "include_shocked": include_shocked, "limits": LIMITS,
                "calibration": referee().calibration(include_shocked=include_shocked)}

    @router.post("/backtest")
    def backtest(body: BacktestIn):
        org = get_org()
        emit = lambda etype, company_id, payload: org.emit(etype, None, payload, payload.get("partition_id", "global"))  # noqa: E731
        try:
            run = run_backtest_detailed(org.config, org.db, body.start_day, body.days, body.outlet_ids,
                                        referee=referee(), world=getattr(org, "world", None), emit=emit,
                                        include_shocked=body.include_shocked)
        except ValueError as e:
            raise HTTPException(400, str(e))
        return {"scoreboard": run.scoreboard.model_dump(mode="json"), "include_shocked": body.include_shocked,
                "run": {"start_day": body.start_day.isoformat(), "days": body.days, "n_scored": run.n_scored,
                        "n_new": run.n_new, "n_reused": run.n_reused, "skipped_days": run.skipped_days},
                "limits": LIMITS, "calibration": referee().calibration(include_shocked=body.include_shocked)}

    return router
