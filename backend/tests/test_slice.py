"""Vertical slice: synthetic week -> Hivemind -> Payout Reconciler -> ledger -> PolicyGuard -> approve; survives restart."""

import asyncio
from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

from mycelium.contracts import Autonomy, Task
from mycelium.contracts.decision import ApprovalStatus
from mycelium.runtime import bootstrap
from mycelium.seed import load_company
from mycelium.synth import generate_week, to_memory_items

WEEK = date(2026, 12, 14)
START = datetime(2026, 12, 21, 9, 0, tzinfo=timezone.utc)


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def setup(tmp_path):
    cfg = load_company()
    week = generate_week(7, WEEK)
    db = tmp_path / "org.db"
    org = bootstrap(cfg, db, sim_start=START)
    org.ingest(to_memory_items(week, cfg.id))
    return cfg, week, db, org


def reconcile(org, triage=True):
    if triage:  # Ratings Sleuth reads the support tickets first; the reconciler reuses its refund_cause memory
        run(org.submit(Task(id="t0", company_id=org.config.id, kind="ratings.triage_refunds")))
    return run(org.submit(Task(id="t1", company_id=org.config.id, kind="payout.weekly_reconcile")))


def test_reconciler_finds_exactly_the_planted_discrepancies(setup):
    cfg, week, _, org = setup
    decs = reconcile(org)
    import json
    found = set()
    for d in decs:
        if d.decision_type == "payout.reconcile":
            rid = d.proposed_action.params["report_memory_id"]
            rep = json.loads(org.hivemind.read(rid, "dept:finance").content)
            found |= {(f["kind"], f["order_id"], Decimal(f["claim_inr"])) for f in rep["findings"]}
    # same orders AND the same amounts as the held-out answer key (claims must not over- or under-state the loss)
    assert found == {(k.kind.value, k.order_id, k.loss_inr) for k in week.answer_key}


def test_policy_gates_disputes(setup):
    _, _, _, org = setup
    decs = reconcile(org)
    recon = [d for d in decs if d.decision_type == "payout.reconcile"]
    disputes = [d for d in decs if d.decision_type == "payout.dispute"]
    assert recon and all(d.approval_status == ApprovalStatus.AUTO for d in recon)
    assert disputes and all(d.approval_status == ApprovalStatus.PENDING for d in disputes)
    big = [d for d in disputes if d.proposed_action.amount.amount >= Decimal(2000)]
    for d in big:
        assert "refund_over_2k" in d.policy.matched_line_ids
    for d in disputes:
        assert d.evidence_memory_ids and org.hivemind.trace(d.id, "dept:finance")


def test_approve_executes_and_survives_restart(setup):
    cfg, _, db, org = setup
    decs = reconcile(org)
    d = next(x for x in decs if x.approval_status == ApprovalStatus.PENDING)
    done = run(org.approve(d.id))
    assert done.approval_status == ApprovalStatus.EXECUTED and done.approved_by == "owner"
    org.set_dial("cell_payout_reconciler", "payout.raise_dispute", Autonomy.AUTO, reason="test")
    n_events = len(org.bus.replay(cfg.id))
    org.close()

    org2 = bootstrap(cfg, db, sim_start=datetime(2030, 1, 1, tzinfo=timezone.utc))
    assert org2.clock.now() == START
    assert set(org2.cells) == {"cell_orchestrator", "cell_payout_reconciler", "cell_prep_forecaster",
                          "cell_procurement_haggler", "cell_council", "cell_udhaar", "cell_ratings_sleuth", "cell_dubai_compliance"}
    assert org2.cells["cell_payout_reconciler"].dial("payout.raise_dispute") == Autonomy.AUTO
    assert org2.ledger.get(d.id).approval_status == ApprovalStatus.EXECUTED
    assert len(org2.bus.replay(cfg.id)) == n_events
    assert any(m.kind == "dispute_ticket" for m in org2.hivemind.trace(d.id, "dept:finance"))
    org2.ingest(to_memory_items(generate_week(7, WEEK), cfg.id))  # idempotent re-seed
    org2.close()


def test_reject_and_double_approve(setup):
    _, _, _, org = setup
    pend = [x for x in reconcile(org) if x.approval_status == ApprovalStatus.PENDING]
    r = run(org.reject(pend[0].id, reason="talk to KAM first"))
    assert r.approval_status == ApprovalStatus.REJECTED
    with pytest.raises(ValueError):
        run(org.approve(pend[0].id))
