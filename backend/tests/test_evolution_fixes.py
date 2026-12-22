"""Regression tests for review findings on PR #1: worker cap, router sample count, split triggers, federation."""

import asyncio
from datetime import timedelta

import pytest

from mycelium.contracts import Prediction, PredictionSource, RouteMode, Scoreboard, ScoreRow
from mycelium.contracts.common import new_id
from mycelium.contracts.decision import ApprovalStatus, DecisionRecord, ProposedAction
from mycelium.contracts.evolution import EvolutionStatus
from mycelium.evolution import OrgEvolution
from mycelium.evolution.metrics import compute_snapshot, window_decisions
from mycelium.evolution.rules import federate_v1, split_v1
from mycelium.router import ScoreboardRouter
from mycelium.runtime import bootstrap
from mycelium.seed import load_company

PAYOUT = "cell_payout_reconciler"
HAGGLER = "cell_procurement_haggler"  # splittable, so evaluate() runs split.v1 on it


def _org():
    return bootstrap(load_company(), ":memory:")


def _decision(org, cid, *, days_ago, status, capability="payout.reconcile", cluster="a", tokens=0, cost=0.0):
    return DecisionRecord(
        id=new_id("dec"), company_id=org.config.id, cell_id=cid, partition_id="dept:finance", decision_type=cluster,
        capability=capability, approval_status=status, token_cost=tokens, cost_usd=cost,
        proposed_action=ProposedAction(kind="x", capability=capability, target_partition="dept:finance",
                                       external_facing=False, reversible=True, tags=[], params={}),
        rationale="t", evidence_memory_ids=[], created_at=org.clock.now() - timedelta(days=days_ago))


def _history(org, cid, *, prev=ApprovalStatus.EXECUTED, reject_every=3, tokens=0, cost=0.0):
    for days_ago in (10, 2):
        for i in range(60):
            status = prev if days_ago == 10 else (
                ApprovalStatus.REJECTED if reject_every and i % reject_every == 0 else ApprovalStatus.EXECUTED)
            org.ledger.put(_decision(org, cid, days_ago=days_ago, status=status, cluster="ab"[i % 2],
                                     tokens=tokens, cost=cost))


def test_split_counts_cells_already_pending_in_this_window():
    org = _org()
    _history(org, PAYOUT)
    end = org.clock.now()
    start, prev_start = end - timedelta(days=7), end - timedelta(days=14)
    snap = compute_snapshot(org, start, end)

    def split(pending):
        return split_v1(cell=org.cells[PAYOUT], params=org.config.evolution, snap=snap,
                        prev=compute_snapshot(org, prev_start, start),
                        decs=window_decisions(org.ledger, org.config.id, start, end, PAYOUT),
                        prev_decs=window_decisions(org.ledger, org.config.id, prev_start, start, PAYOUT),
                        history=[], company_id=org.config.id, now=end, inr_per_usd=85, pending_cells=pending)

    room = org.config.evolution.max_cells - snap.active_cells - 2
    assert split(room) is not None and split(room + 1) is None


def test_router_does_not_subtract_shocked_samples_twice():
    pred = lambda src: Prediction(source=src, outcomes={"portions_p50": 1.0}, confidence=0.5, horizon_days=1)  # noqa: E731
    board = Scoreboard(rows={"t": ScoreRow(decision_type="t", sample_count=30, shocked_count=15, llm_mae=1,
                                          world_mae=1, world_win_rate=0.9)})
    route = ScoreboardRouter().route("t", pred(PredictionSource.LLM), pred(PredictionSource.WORLD), board)
    assert route.mode == RouteMode.WORLD_PRIMARY


def test_over_budget_alone_can_split_and_quality_shows_not_passed():
    org = _org()
    _history(org, HAGGLER, reject_every=0, tokens=60_000, cost=2.0)
    [rec] = OrgEvolution(org).evaluate()
    checks = {c.name: c.passed for c in rec.checks}
    assert not checks["quality_drop_worst_cluster"] and checks["tokens_per_day_over_cell_budget"]
    assert "tokens/day" in rec.reason and "None" not in rec.reason and rec.evidence_decision_ids


def test_over_budget_split_needs_to_save_more_than_the_specialists_add():
    org = _org()
    _history(org, HAGGLER, reject_every=0, tokens=30_000, cost=2.0)  # 22% over budget, specialists add 25%
    assert OrgEvolution(org).evaluate() == []


def test_no_split_when_org_token_budget_would_be_exceeded():
    org = _org()
    _history(org, HAGGLER, tokens=1_000_000)
    assert OrgEvolution(org).evaluate() == []


def test_first_decided_window_is_not_a_quality_drop():
    org = _org()
    _history(org, HAGGLER, prev=ApprovalStatus.PENDING)
    assert OrgEvolution(org).evaluate() == []
    compared = _org()
    _history(compared, HAGGLER)
    assert len(OrgEvolution(compared).evaluate()) == 1


def test_federation_dedupes_per_cell_and_capability_not_per_branch():
    org = _org()
    pid = "branch:dubai-karama"
    now = org.clock.now()

    def propose(capability, history):
        denied = [_decision(org, PAYOUT, days_ago=1, status=ApprovalStatus.DENIED, capability=capability)
                  for _ in range(2)]
        return federate_v1(partition_id=pid, partition_residency="UAE", denied=denied, cells=org.cells,
                           params=org.config.evolution, snap=compute_snapshot(org, now - timedelta(days=7), now),
                           history=history, company_id=org.config.id, now=now, inr_per_usd=85)

    first = propose("payout.reconcile", [])
    applied = first.model_copy(update={"status": EvolutionStatus.APPLIED})
    assert propose("payout.reconcile", [first]) is None and propose("payout.reconcile", [applied]) is None
    assert propose("payout.raise_dispute", [applied]) is not None
    declined = first.model_copy(update={"status": EvolutionStatus.REJECTED})
    assert propose("payout.reconcile", [declined]) is None
    old_no = declined.model_copy(update={"created_at": now - timedelta(days=30)})
    assert propose("payout.reconcile", [old_no]) is not None


def test_owner_no_to_retire_holds_until_the_cell_works_and_idles_again():
    org, evo = _org(), None
    org.ledger.put(_decision(org, PAYOUT, days_ago=0, status=ApprovalStatus.EXECUTED))
    evo = OrgEvolution(org)

    def proposals():
        return [r for r in evo.evaluate() if r.subject_cell_ids == [PAYOUT]]

    org.clock.advance(days=40)
    [first] = proposals()
    evo._save(first)
    evo.reject(first.id, reason="keep it")
    org.clock.advance(days=30)
    assert proposals() == []
    org.ledger.put(_decision(org, PAYOUT, days_ago=0, status=ApprovalStatus.EXECUTED))  # works again ...
    org.clock.advance(days=40)  # ... and goes idle again
    assert len(proposals()) == 1


def test_retire_proposal_goes_stale_when_the_cell_works_again():
    org = _org()
    org.ledger.put(_decision(org, PAYOUT, days_ago=0, status=ApprovalStatus.EXECUTED))
    evo = OrgEvolution(org)
    org.clock.advance(days=40)
    [first] = [r for r in evo.evaluate() if r.subject_cell_ids == [PAYOUT]]
    evo._save(first)  # the new work lands at the same sim instant: still newer than the proposal
    org.ledger.put(_decision(org, PAYOUT, days_ago=0, status=ApprovalStatus.EXECUTED))
    with pytest.raises(ValueError, match="stale"):
        asyncio.run(evo.approve(first.id))
    assert org.cells[PAYOUT].status == "active" and evo.get(first.id).status == EvolutionStatus.REJECTED
