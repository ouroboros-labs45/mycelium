"""Router side-by-side: the LLM (stub baseline) and the World Engine answer the same prep question, the Router
picks one from the Referee's scoreboard, and past head-to-heads are listed with the real outcome."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Callable

from fastapi import APIRouter, HTTPException

from ..contracts import SimDecision
from ..drivers.state import build_state_snapshot
from ..groundtruth import HeldOutDemandGroundTruth
from ..referee import SqliteReferee
from ..referee.baseline import NaiveBaseline
from ..router import ScoreboardRouter
from ..world import SegmentDemandWorld

DECISION_TYPE = "prep.quantity"
HISTORY_DAYS = 28


def make_router(get_org: Callable) -> APIRouter:
    router = APIRouter(prefix="/api/router")
    truth = HeldOutDemandGroundTruth()  # the owner's sales ledger: past actuals only, never the day asked about

    def _pred_view(p):
        return p.model_dump(mode="json") if p else None

    @router.get("/side-by-side")
    def side_by_side(outlet_id: str = "hyd-banjara", day: date = date(2026, 12, 22), safe_to_explore: bool = False):
        org = get_org()
        outlets = {p.id.split(":", 1)[1] for p in org.config.partitions if p.kind == "branch"}
        if outlet_id not in outlets:
            raise HTTPException(404, f"unknown outlet {outlet_id}")
        world = getattr(org, "world", None) or SegmentDemandWorld(n_samples=500, seed=7)
        decision = SimDecision(decision_type=DECISION_TYPE, outlet_id=outlet_id)
        sim = world.simulate(decision, 1, build_state_snapshot(org.config, day, 1)).prediction
        history = {}
        for i in range(1, HISTORY_DAYS + 1):
            d = day - timedelta(days=i)
            try:
                history[d] = truth.observe(decision, d).values["portions"]
            except Exception:  # no observed series that day
                continue
        llm = NaiveBaseline().predict_prep(outlet_id, day, history)
        board = SqliteReferee(org.db, org.config.id).scoreboard(DECISION_TYPE)
        r = ScoreboardRouter(kv=org.kv, company_id=org.config.id)
        route = r.route(DECISION_TYPE, llm, sim, board, safe_to_explore=safe_to_explore,
                        key=f"{outlet_id}:{day.isoformat()}")
        row = board.row(DECISION_TYPE)
        return {"decision_type": DECISION_TYPE, "outlet_id": outlet_id, "day": day.isoformat(),
                "llm": _pred_view(llm), "world": _pred_view(sim), "route": route.model_dump(mode="json"),
                "scoreboard_row": row.model_dump(mode="json") if row else None,
                "params": r.params.model_dump(mode="json"),
                "note": "LLM side is a STUB baseline until real LLM calls are enabled"}

    @router.get("/modes")
    def modes():
        org = get_org()
        r = ScoreboardRouter(kv=org.kv, company_id=org.config.id)
        return {"modes": r._modes, "params": r.params.model_dump(mode="json")}

    return router
