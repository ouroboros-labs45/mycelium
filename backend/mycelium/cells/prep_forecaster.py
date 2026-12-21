"""Prep Forecaster: tomorrow's biryani prep per outlet, from the World Engine (not the LLM).

The cell asks WorldEngine.simulate() for the demand distribution, then picks a prep quantity that
trades waste against stock-outs (between p50 and p90), and asks the World Engine again what that prep
costs. It proposes ``prep.set_quantities``. The seed config keeps that capability at SUGGEST, so the
kitchen manager decides; the cell assists. Every driver value it used is written to Hivemind as evidence,
REAL or ASSUMED, so the glass box can show exactly what the prediction stood on.
"""

from __future__ import annotations

import json
from datetime import date, timedelta

from ..contracts.cell import Task
from ..contracts.common import Residency, new_id
from ..contracts.decision import DecisionRecord, ProposedAction, RoutedTo
from ..contracts.hivemind import MemoryItem, Modality
from ..contracts.world import SimDecision
from .base import BaseCell

SAFETY = 0.5  # prep = p50 + SAFETY * (p90 - p50): biryani is cooked in batches, a stock-out loses the order


def _world(ctx):
    world = getattr(ctx.org, "world", None)
    if world is None:
        from ..world import SegmentDemandWorld  # the organism may run without one wired; v0 default
        world = ctx.org.world = SegmentDemandWorld(n_samples=500, seed=7)
    return world


class PrepForecaster(BaseCell):
    kind = "prep_forecaster"
    task_prefixes = ("prep.",)

    async def handle(self, task: Task, ctx) -> list[DecisionRecord]:
        from ..drivers.state import build_state_snapshot

        me, hm, now = self.cell, ctx.hivemind, ctx.now()
        outlet = task.payload.get("outlet_id", "hyd-banjara")
        day = date.fromisoformat(task.payload["day"]) if task.payload.get("day") else (now.date() + timedelta(days=1))
        horizon = int(task.payload.get("horizon_days", 1))
        part = f"branch:{outlet}"
        residency = next((p.residency for p in ctx.org.config.partitions if p.id == part), Residency.IN)

        state = build_state_snapshot(ctx.org.config, day, horizon)
        world = _world(ctx)
        base = world.simulate(SimDecision(decision_type="prep.quantity", outlet_id=outlet), horizon, state)
        o = base.prediction.outcomes
        prep = round(o["portions_p50"] + SAFETY * (o["portions_p90"] - o["portions_p50"]))
        prep = min(prep, int(o.get("capacity_portions", prep)))
        sim = world.simulate(SimDecision(decision_type="prep.quantity", outlet_id=outlet,
                                         knobs={"prep_portions": float(prep)}), horizon, state)
        ctx.record_cost(model="world-engine-v0", purpose="prep.simulate")  # sim runs, zero LLM tokens

        city = state.outlets.get(outlet, {}).get("location")
        drivers = [d for d in state.drivers if d.location in (city, outlet)]
        snap = MemoryItem(
            id=new_id("mem"), company_id=me.company_id, partition_id=part, residency=residency,
            modality=Modality.TABLE, kind="driver_snapshot",
            content=json.dumps([d.model_dump(mode="json") for d in drivers], sort_keys=True),
            metadata={"outlet_id": outlet, "day": day.isoformat(), "n": len(drivers),
                      "real": sum(d.real for d in drivers), "assumed": sum(not d.real for d in drivers)},
            source_ref="drivers:offline-cache (Open-Meteo, curated calendar, Wikipedia fixtures; mandi ASSUMED)",
            author_cell_id=me.id, created_at=now)
        snap_id = hm.write(snap, me.id)

        p = sim.prediction
        so = p.outcomes
        rationale = (f"World Engine ({sim.n_samples} runs, confidence {p.confidence:.0%}) expects "
                     f"{o['portions_p50']:.0f} portions at {outlet} on {day} (p10 {o['portions_p10']:.0f}, "
                     f"p90 {o['portions_p90']:.0f}). Prepping {prep} keeps the stock-out risk at "
                     f"{so.get('stockout_prob', 0):.0%} for ~{so.get('waste_kg_if_prep_p50', 0):.1f} kg expected waste.")
        rec = DecisionRecord(
            id=new_id("dec"), company_id=me.company_id, cell_id=me.id, partition_id=part,
            decision_type="prep.quantity", capability="prep.set_quantities",
            proposed_action=ProposedAction(
                kind="prep.set_quantities", capability="prep.set_quantities",
                params={"outlet_id": outlet, "day": day.isoformat(), "biryani_portions": prep,
                        "simulation_id": sim.id, "driver_snapshot_memory_id": snap_id},
                target_partition=part, tags=["kitchen"],
                draft=f"Kitchen note for {outlet}, {day}: prep {prep} biryani portions."),
            rationale=rationale, evidence_memory_ids=[snap_id],
            world_prediction=p, routed_to=RoutedTo.WORLD,
            reward_estimate={"waste": -float(so.get("waste_kg_if_prep_p50", 0.0)),
                             "customer": -float(so.get("stockout_prob", 0.0))},
            created_at=now)
        return [rec]

    async def apply(self, decision: DecisionRecord, ctx) -> dict:
        p = decision.proposed_action
        note = MemoryItem(
            id=new_id("mem"), company_id=decision.company_id, partition_id=decision.partition_id,
            residency=next((x.residency for x in ctx.org.config.partitions if x.id == decision.partition_id),
                           Residency.IN),
            modality=Modality.TEXT, kind="prep_plan", content=p.draft or "",
            metadata={"decision_id": decision.id, **{k: p.params[k] for k in ("outlet_id", "day", "biryani_portions")}},
            source_ref=f"cell:{self.cell.id}", author_cell_id=self.cell.id, created_at=ctx.now())
        ctx.hivemind.write(note, self.cell.id)
        ctx.hivemind.link(decision.id, [note.id])
        return {"prep_plan_memory_id": note.id}
