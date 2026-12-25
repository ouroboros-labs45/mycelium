"""Council: department lenses debate ONE owner question with evidence; the chair scores options by reward weights.

v0 question shape: "Should we change <item> price by <delta>% at <outlet>?" (menu pricing is human_only in the seed
config, so the council can only *recommend*; the owner applies it).

Each member argues from its own data, not from vibes:
- finance  (Payout Reconciler): World Engine margin delta, corrected for aggregator commission on the delivery share
  measured from this outlet's order batches in Hivemind.
- kitchen  (Prep Forecaster): customers lost (net of dish switching) vs staff load and batch capacity.
- procurement (Haggler / its dept head): chicken input-cost trend from supplier quotes in Hivemind; abstains without data.
The chair (Orchestrator) scores the proposed delta, half the delta and "hold" with the company's reward_weights
(round 2 only runs when someone dissents; max_rounds bounds token cost), keeps dissent visible and emits one
DecisionRecord (price.change, council_id set) that PolicyGuard routes to a human.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from statistics import mean

from ..contracts.cell import Task
from ..contracts.common import Residency, new_id
from ..contracts.council import CouncilSession, CouncilStatus, Position
from ..contracts.decision import DecisionRecord, ProposedAction, RoutedTo
from ..contracts.events import EventType
from ..contracts.hivemind import MemoryItem, Modality
from ..contracts.world import SimDecision
from ..domain.platform_terms import COMMISSION_RATE
from ..llm import complete
from .base import BaseCell
from .prep_forecaster import _world

KV_SESSIONS = "council_sessions"
CAPABILITY = "pricing.change_price"
ASSUMED_DELIVERY_SHARE = 0.6  # used only when no order batches exist for the outlet (labelled in assumptions)
KITCHEN_MAX_LOSS = 0.12  # losing more than 12% of a dish's customers = turning regulars away (policy param)
KITCHEN_MAX_GAIN = 0.20  # more than +20% portions on one dish strains dum batches and staff at peak


def sessions(org) -> list[CouncilSession]:
    return [CouncilSession.model_validate(s) for s in org.kv.get(org.config.id, KV_SESSIONS, [])]


def _save(org, sess: CouncilSession) -> None:
    rows = [s for s in org.kv.get(org.config.id, KV_SESSIONS, []) if s["id"] != sess.id]
    org.kv.set(org.config.id, KV_SESSIONS, rows + [sess.model_dump(mode="json")])


class Council(BaseCell):
    kind = "council"
    task_prefixes = ("council.",)

    # ---------- evidence helpers ----------
    def _delivery_share(self, ctx, outlet: str) -> tuple[float, list[str], bool]:
        items = ctx.hivemind.query("", self.cell.partition_id, partitions=[f"branch:{outlet}"],
                                   kinds=["order_batch"], k=14, company_id=self.cell.company_id)
        n = deliv = 0
        rates: list[float] = []
        for it in items:
            for o in json.loads(it.content).get("orders", []):
                n += 1
                if o.get("platform") in COMMISSION_RATE:
                    deliv += 1
                    rates.append(float(COMMISSION_RATE[o["platform"]]))
        if not n:
            return ASSUMED_DELIVERY_SHARE, [], False
        self._commission = mean(rates) if rates else 0.0
        return deliv / n, [it.id for it in items], True

    def _peer_reports(self, ctx, outlet: str) -> tuple[float, list[str], list[str]]:
        """Other cells' work as evidence (shared Hivemind): the reconciler's payout leakage and the ratings
        sleuth's root causes for this outlet. A real search, so Meko's semantic index is in the path."""
        items = ctx.hivemind.query(f"reconciliation report payout leakage ratings root cause {outlet}",
                                   self.cell.partition_id, partitions=[f"branch:{outlet}"],
                                   kinds=["reconciliation_report", "ratings_report"], k=20,
                                   company_id=self.cell.company_id)
        leak, ids, notes = 0.0, [], []
        for it in items:
            if it.kind == "reconciliation_report":
                leak += float(it.metadata.get("claim_total_inr") or 0.0)
            else:
                c = json.loads(it.content)
                theme = c.get("dominant_theme") or c.get("theme")
                if theme:
                    notes.append(f"ratings: {theme}")
            ids.append(it.id)
        return leak, ids, notes

    def _chicken_trend(self, ctx, now) -> tuple[float | None, list[str]]:
        items = ctx.hivemind.query("", self.cell.partition_id, partitions=["dept:procurement"],
                                   kinds=["supplier_quote"], k=200, company_id=self.cell.company_id)
        rec, prior, ids = [], [], []
        for it in items:
            if it.metadata.get("item") != "chicken" or it.metadata.get("grade") != "standard":
                continue
            q = json.loads(it.content)
            age = (now.date() - date.fromisoformat(q["quoted_at"][:10])).days
            if 0 <= age < 14:
                rec.append(q["price_per_kg"]); ids.append(it.id)
            elif 14 <= age < 28:
                prior.append(q["price_per_kg"]); ids.append(it.id)
        if not rec or not prior:
            return None, []
        return mean(rec) / mean(prior) - 1.0, ids[:8]

    def _sim(self, ctx, outlet, item_idx, delta, day, state):
        return _world(ctx).simulate(SimDecision(decision_type="price.change", outlet_id=outlet,
                                                knobs={"item_index": float(item_idx), "price_delta_pct": float(delta)}),
                                    1, state)

    def _write_sim(self, ctx, sim, outlet, delta, now) -> str:
        m = MemoryItem(
            id=new_id("mem"), company_id=self.cell.company_id, partition_id=self.cell.partition_id,
            residency=Residency.IN, modality=Modality.TABLE, kind="world_whatif",
            content=json.dumps({"simulation_id": sim.id, "outcomes": sim.prediction.outcomes,
                                "confidence": sim.prediction.confidence,
                                "assumptions": sim.prediction.assumptions}, sort_keys=True),
            metadata={"outlet_id": outlet, "price_delta_pct": delta, "decision_type": "price.change"},
            source_ref=f"world:{sim.id}", author_cell_id=self.cell.id, created_at=now)
        return ctx.hivemind.write(m, self.cell.id)

    # ---------- the debate ----------
    async def handle(self, task: Task, ctx) -> list[DecisionRecord]:
        from ..drivers.state import build_state_snapshot
        from ..world.pricing import item_index_of

        org, me, now = ctx.org, self.cell, ctx.now()
        p = task.payload
        outlet, item = p.get("outlet_id", "hyd-banjara"), p.get("item", "chicken_dum")
        delta = float(p.get("price_delta_pct", 10))
        day = date.fromisoformat(p["day"]) if p.get("day") else now.date() + timedelta(days=1)
        question = p.get("question") or f"Should we change {item.replace('_', ' ')} price by {delta:+.0f}% at {outlet}?"
        state = build_state_snapshot(org.config, day, 1)
        idx = item_index_of(item)

        members = {"finance": org.cell_by_kind("payout_reconciler"), "kitchen": org.cell_by_kind("prep_forecaster"),
                   "procurement": org.cells.get("cell_procurement_haggler")}
        members = {k: c for k, c in members.items() if c is not None}
        chair = org.cell_by_kind("orchestrator") or me
        sess = CouncilSession(id=new_id("cou"), company_id=me.company_id, question=question, chair_cell_id=chair.id,
                              member_cell_ids=[c.id for c in members.values()], created_at=now)
        org.emit(EventType.COUNCIL_OPENED, me.id, {"council_id": sess.id, "question": question,
                                                   "members": sess.member_cell_ids})

        self._commission = 0.21
        share, order_ids, share_real = self._delivery_share(ctx, outlet)
        trend, quote_ids = self._chicken_trend(ctx, now)
        leak, peer_ids, peer_notes = self._peer_reports(ctx, outlet)
        assumptions = [] if share_real else [f"delivery share {ASSUMED_DELIVERY_SHARE:.0%} assumed (no order data)"]

        def evaluate(d: float):
            sim = self._sim(ctx, outlet, idx, d, day, state)
            o = sim.prediction.outcomes
            adj = o["net_gross_margin_delta_inr_p50"] - share * self._commission * o["revenue_delta_inr_p50"]
            # customers actually lost = portions that don't move to another biryani on the menu
            lost = -(o["portions_delta_p50"] + o.get("other_items_portions_delta_p50", 0.0)) / max(1.0, o["baseline_portions_p50"])
            return sim, adj, lost

        def positions(d: float, rnd: int, sim, adj, lost, sim_mem) -> list[Position]:
            out = []
            if "finance" in members:
                stance = "support" if adj > 0 else "oppose"
                arg = (f"At {d:+.0f}% the World Engine puts net gross margin at INR {adj:+,.0f}/day after aggregator "
                       f"commission on the {share:.0%} delivery share ({len(order_ids)} order batches).")
                if peer_ids:
                    arg += (f" Payout leakage already found this week: INR {leak:,.0f} recoverable"
                            + (f"; {', '.join(peer_notes)}" if peer_notes else "") + ".")
                out.append(Position(cell_id=members["finance"].id, stance=f"finance: {stance}", argument=arg,
                                    evidence_memory_ids=[sim_mem, *order_ids[:5], *peer_ids[:5]],
                                    world_sim_id=sim.id, round=rnd))
            if "kitchen" in members:
                dp = sim.prediction.outcomes["portions_delta_p50"]
                if lost >= 0:
                    stance = "support" if lost <= KITCHEN_MAX_LOSS else "oppose"
                    arg = (f"{dp:+.0f} portions/day of this dish; net of diners who switch dishes we lose {lost:.0%} "
                           "of its customers. " + ("Less waste and staff load; regulars mostly stay." if stance == "support"
                                                   else f"Above {KITCHEN_MAX_LOSS:.0%} we start turning regulars away."))
                else:
                    stance = "support" if -lost <= KITCHEN_MAX_GAIN else "oppose"
                    arg = (f"{dp:+.0f} portions/day ({-lost:.0%} more customers). " +
                           ("The line can absorb it." if stance == "support"
                            else f"Beyond +{KITCHEN_MAX_GAIN:.0%} the dum batches and staff run short at peak."))
                out.append(Position(cell_id=members["kitchen"].id, stance=f"kitchen: {stance}", argument=arg,
                                    evidence_memory_ids=[sim_mem], world_sim_id=sim.id, round=rnd))
            if "procurement" in members:
                if trend is None:
                    out.append(Position(cell_id=members["procurement"].id, stance="procurement: abstain",
                                        argument="No 4-week chicken quote history in Hivemind; no view on input cost.",
                                        round=rnd))
                else:
                    stance = "support" if trend > 0.03 else "neutral"
                    out.append(Position(cell_id=members["procurement"].id, stance=f"procurement: {stance}",
                                        argument=f"Standard chicken quotes moved {trend:+.1%} vs the prior two weeks.",
                                        evidence_memory_ids=quote_ids, round=rnd))
            for pos in out:  # narrative by the LLM (stub until the budget is confirmed); cost booked per member
                complete(ctx, purpose="council.position", prompt=f"{question}\n{pos.stance}\n{pos.argument}",
                         fallback=pos.argument)
            return out

        w = org.config.reward_weights

        def score(adj, lost, base_margin, conf):
            # losses past the kitchen's threshold count double: a 1-day sim can't see regulars who stop coming back
            churn = lost + max(0.0, lost - KITCHEN_MAX_LOSS)
            return conf * (w.get("margin", 0) * adj / max(1.0, abs(base_margin)) - w.get("customer", 0) * churn)

        sim, adj, lost = evaluate(delta)
        base_margin = sim.prediction.outcomes["baseline_gross_margin_inr_p50"]
        sim_mem = self._write_sim(ctx, sim, outlet, delta, now)
        r1 = positions(delta, 1, sim, adj, lost, sim_mem)
        options = {delta: (sim, adj, lost, sim_mem), 0.0: (None, 0.0, 0.0, None)}
        round_delta = {1: delta}
        all_pos = list(r1)
        if any(x.stance.endswith("oppose") for x in r1) and sess.max_rounds >= 2:
            half = round(delta / 2, 1)
            s2, a2, l2 = evaluate(half)
            m2 = self._write_sim(ctx, s2, outlet, half, now)
            options[half] = (s2, a2, l2, m2)
            round_delta[2] = half
            all_pos += positions(half, 2, s2, a2, l2, m2)
        scored = {d: score(v[1], v[2], base_margin, v[0].prediction.confidence if v[0] else 1.0)
                  for d, v in options.items()}
        best = max(scored, key=lambda d: (scored[d], -abs(d)))
        # minority views are kept: members who argued against what the chair picked
        if best == 0:
            dissent = [f"{x.stance}: {x.argument}" for x in all_pos if x.stance.endswith("support")]
        else:
            rnd = next(r for r, d in round_delta.items() if d == best)
            dissent = [f"{x.stance}: {x.argument}" for x in all_pos if x.round == rnd and x.stance.endswith("oppose")]
        assumptions.append(f"customer losses beyond {KITCHEN_MAX_LOSS:.0%} count double (assumed regular churn); "
                           "options are scored as World confidence x weighted reward vs a certain 'hold'")
        if best == 0:
            rec_text = f"Hold the {item.replace('_', ' ')} price at {outlet}: no option beat 'hold' on the weighted reward."
        else:
            b = options[best]
            rec_text = (f"Change {item.replace('_', ' ')} at {outlet} by {best:+.1f}%: INR {b[1]:+,.0f}/day margin "
                        f"after commission, {b[2]:.0%} of the dish's customers lost, World confidence {b[0].prediction.confidence:.0%}.")
        chair_note = complete(ctx, purpose="council.chair", prompt=f"{question}\n" + "\n".join(
            f"{x.stance}: {x.argument}" for x in all_pos), fallback=rec_text).text

        bsim, badj, blost, bmem = options[best]
        pred = bsim.prediction if bsim else options[delta][0].prediction
        pred = pred.model_copy(update={"assumptions": [*pred.assumptions, *assumptions]})
        evidence = list(dict.fromkeys(m for x in all_pos for m in x.evidence_memory_ids))
        dec = DecisionRecord(
            id=new_id("dec"), company_id=me.company_id, cell_id=me.id, partition_id=f"branch:{outlet}",
            decision_type="price.change", capability=CAPABILITY,
            proposed_action=ProposedAction(
                kind="menu.change_price", capability=CAPABILITY,
                params={"outlet_id": outlet, "item": item, "price_delta_pct": best, "asked_delta_pct": delta,
                        "day": day.isoformat(), "council_id": sess.id,
                        "options_scored": {f"{k:+.1f}": round(v, 4) for k, v in scored.items()}},
                target_partition=f"branch:{outlet}", tags=["pricing"], draft=chair_note),
            rationale=chair_note, evidence_memory_ids=evidence, world_prediction=pred, routed_to=RoutedTo.WORLD,
            reward_estimate={"margin": float(badj), "customer": -float(blost)}, council_id=sess.id, created_at=now)
        sess = sess.model_copy(update={"positions": all_pos, "recommendation": rec_text, "dissent": dissent,
                                       "decision_id": dec.id, "status": CouncilStatus.RESOLVED})
        _save(org, sess)
        org.emit(EventType.COUNCIL_RESOLVED, me.id, {"council_id": sess.id, "decision_id": dec.id,
                                                     "recommendation": rec_text, "dissent": len(dissent)})
        return [dec]

    async def apply(self, decision: DecisionRecord, ctx) -> dict:
        return {}  # pricing is human_only: the owner changes the menu; nothing is executed by the organism
