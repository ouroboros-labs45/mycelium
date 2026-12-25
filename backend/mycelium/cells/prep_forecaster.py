"""Prep Forecaster: tomorrow's biryani prep per outlet, from whichever forecaster has earned it.

The cell asks both the World Engine and the baseline (a seasonal-naive STUB standing in for an LLM), and the
Router picks from the Referee's scoreboard. World acting: a quantity between p50 and p90, trading waste
against stock-outs. Baseline acting: its point estimate (it has no interval), with the World Engine logged in
shadow. Either way the World Engine is asked what that prep risks. It proposes ``prep.set_quantities``. The seed config keeps that capability at SUGGEST, so the
kitchen manager decides; the cell assists. Every driver value it used is written to Hivemind as evidence,
REAL or ASSUMED, so the glass box can show exactly what the prediction stood on.
"""

from __future__ import annotations

import json
from datetime import date, timedelta

from ..contracts.cell import Task
from ..contracts.common import Residency, new_id
from ..contracts.decision import DecisionRecord, PredictionSource, ProposedAction, RoutedTo
from ..contracts.hivemind import MemoryItem, Modality
from ..contracts.world import SimDecision
from ..referee import SqliteReferee
from ..referee.backtest import sales_history
from ..referee.baseline import NaiveBaseline
from ..router import ScoreboardRouter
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
        world_qty = round(o["portions_p50"] + SAFETY * (o["portions_p90"] - o["portions_p50"]))
        history = sales_history(outlet, day, now.date())
        baseline = NaiveBaseline().predict_prep(outlet, day, history) if history else None
        board = SqliteReferee(ctx.org.db, me.company_id).scoreboard("prep.quantity")
        router = ScoreboardRouter(kv=ctx.org.kv, company_id=me.company_id)
        route = router.route("prep.quantity", baseline, base.prediction, board)
        world_acts = route.selected == PredictionSource.WORLD
        capacity = int(o.get("capacity_portions", 10**9))
        world_qty = min(world_qty, capacity)
        baseline_qty = None if baseline is None else min(round(baseline.outcomes["portions_p50"]), capacity)
        prep = world_qty if world_acts else baseline_qty
        row = board.row("prep.quantity")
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
        demand = (f"{o['portions_p50']:.0f} portions at {outlet} on {day} (p10 {o['portions_p10']:.0f}, "
                  f"p90 {o['portions_p90']:.0f})")
        risk = (f"stock-out risk at {so.get('stockout_prob', 0):.0%} for "
                f"~{so.get('waste_kg_if_prep_p50', 0):.1f} kg expected waste")
        if world_acts:
            rationale = (f"World Engine ({sim.n_samples} runs, confidence {p.confidence:.0%}) expects {demand}. "
                         f"Prepping {prep} keeps the {risk}.")
        else:
            rationale = (f"Baseline acted (stub): prep {prep}. World Engine, in shadow, would prep {world_qty}: it "
                         f"expects {demand} and puts the {risk} at {prep}.")
        routing = {"acted_by": "world" if world_acts else "baseline_stub", "world_portions": world_qty,
                   "baseline_portions": baseline_qty, "world_win_rate": row.world_win_rate if row else None,
                   "samples": row.sample_count if row else 0, "needed_win_rate": router.params.promote_min_win_rate,
                   "needed_samples": router.params.promote_min_samples}
        rec = DecisionRecord(
            id=new_id("dec"), company_id=me.company_id, cell_id=me.id, partition_id=part,
            decision_type="prep.quantity", capability="prep.set_quantities",
            proposed_action=ProposedAction(
                kind="prep.set_quantities", capability="prep.set_quantities",
                params={"outlet_id": outlet, "day": day.isoformat(), "biryani_portions": prep,
                        "simulation_id": sim.id, "driver_snapshot_memory_id": snap_id, "route": routing},
                target_partition=part, tags=["kitchen"],
                draft=f"Kitchen note for {outlet}, {day}: prep {prep} biryani portions."),
            rationale=rationale, evidence_memory_ids=[snap_id],
            llm_prediction=baseline, world_prediction=p,
            routed_to=RoutedTo.WORLD if world_acts else RoutedTo.SHADOW, route_rationale=route.rationale,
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
