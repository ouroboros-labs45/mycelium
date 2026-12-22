"""POST /api/whatif: a pure what-if on the World Engine. Writes NOTHING (no ledger row, no memory, no event, no cost).

Mount from app.py with `app.include_router(make_router(org))`, where `org` is the same zero-arg getter app.py uses.

Request:  {decision_type: "prep.quantity" | "price.change", outlet_id, day?, horizon_days?, knobs}
  prep.quantity knobs: prep_portions (optional float), competitor_promo, supplier_delay (optional bool)
  price.change  knobs: item ("chicken_dum" | "mutton_dum" | "veg_biryani" | "double_ka_meetha" | "mirchi_ka_salan",
                       or the menu name), price_delta_pct in [-30, 30], competitor_promo (optional bool)
Response: {"simulation": SimulationResult, "prediction": Prediction, "drivers": [driver dicts like GET /api/forecast]}
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Callable

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..contracts import SimDecision
from ..drivers.state import build_state_snapshot, outlet_ids
from ..runtime import Organism

DECISION_TYPES = ("prep.quantity", "price.change")


class WhatIfIn(BaseModel):
    decision_type: str
    outlet_id: str
    day: date | None = None  # default: tomorrow on the organism's clock
    horizon_days: int = Field(1, ge=1, le=14)
    knobs: dict[str, float | bool | str] = {}


def _flag(v) -> float:
    if isinstance(v, str):
        return 1.0 if v.strip().lower() in ("1", "true", "yes", "on") else 0.0
    return 1.0 if v else 0.0


def _num(name: str, v) -> float:
    if isinstance(v, bool) or isinstance(v, str):
        try:
            if isinstance(v, bool):
                raise ValueError
            return float(v)
        except ValueError:
            raise HTTPException(422, f"knob {name!r} must be a number, got {v!r}") from None
    return float(v)


def make_router(get_org: Callable[[], Organism]) -> APIRouter:
    router = APIRouter()

    @router.post("/api/whatif")
    def whatif(body: WhatIfIn):
        org = get_org()
        if body.decision_type not in DECISION_TYPES:
            raise HTTPException(422, f"decision_type must be one of {', '.join(DECISION_TYPES)}, got {body.decision_type!r}")
        if body.outlet_id not in outlet_ids(org.config):
            raise HTTPException(404, f"unknown outlet {body.outlet_id!r}; known: {', '.join(outlet_ids(org.config))}")
        day = body.day or (org.clock.now().date() + timedelta(days=1))
        knobs: dict[str, float] = {}
        for k, v in body.knobs.items():
            if k == "item":
                continue
            knobs[k] = _flag(v) if k in ("competitor_promo", "supplier_delay") else _num(k, v)
        try:
            state = build_state_snapshot(org.config, day, body.horizon_days)
            if body.decision_type == "price.change":
                from ..world.pricing import item_index_of
                if "item" not in body.knobs:
                    raise ValueError("price.change needs knob 'item' (e.g. 'chicken_dum') and 'price_delta_pct'")
                knobs["item_index"] = float(item_index_of(str(body.knobs["item"])))
            elif "competitor_promo" in knobs or "supplier_delay" in knobs:
                # prep.quantity reads these as outlet state flags set on a copy of the snapshot, not as knobs
                o = {**state.outlets[body.outlet_id]}
                for flag in ("competitor_promo", "supplier_delay"):
                    if flag in knobs:
                        o[flag] = bool(knobs.pop(flag))
                state = state.model_copy(update={"outlets": {**state.outlets, body.outlet_id: o}})
            world = getattr(org, "world", None)
            if world is None:  # same lazy v0 default the Prep Forecaster uses; kept local, not attached to org
                from ..world import SegmentDemandWorld
                world = SegmentDemandWorld(n_samples=500, seed=7)
            sim = world.simulate(SimDecision(decision_type=body.decision_type, outlet_id=body.outlet_id, knobs=knobs),
                                 body.horizon_days, state)
        except HTTPException:
            raise
        except ValueError as e:
            raise HTTPException(422, str(e)) from e

        used = set(sim.prediction.drivers_used)
        city = state.outlets[body.outlet_id]["location"]
        drivers = []
        for d in state.drivers:
            if d.location not in (city, body.outlet_id):
                continue
            stem = ".".join(d.driver.split(".")[:2])
            drivers.append({**d.model_dump(mode="json"), "label": d.driver, "used": d.driver in used or stem in used})
        return {"simulation": sim.model_dump(mode="json"), "prediction": sim.prediction.model_dump(mode="json"),
                "drivers": drivers}

    return router


__all__ = ["make_router", "WhatIfIn"]
