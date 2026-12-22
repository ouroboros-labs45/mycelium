"""Udhaar (catering credit): ageing math, family clients never chased (PolicyGuard DENY), high-risk repeat
orderers get a credit hold, restart-safe. SYNTHETIC data only. The cell is registered locally (no
bootstrap/RUNTIMES wiring needed for these tests)."""

import asyncio
import json
from datetime import date, datetime, timezone

import pytest

from mycelium.cells import RUNTIMES
from mycelium.cells.udhaar import HIGH_RISK, Udhaar, bucket_of, invoice_state, score_client
from mycelium.contracts import Autonomy
from mycelium.contracts.cell import CellRole
from mycelium.contracts.decision import ApprovalStatus
from mycelium.demo.catering import ingest_catering, run_review
from mycelium.runtime.organism import Organism
from mycelium.seed import load_company
from mycelium.synth.catering import CLIENTS, DEFAULT_END, FAMILY_TAG, generate_catering

START = datetime(2026, 12, 21, 9, 0, tzinfo=timezone.utc)
RT = {**RUNTIMES, "udhaar": Udhaar}
CAPS = ["udhaar.send_reminder", "udhaar.hold_credit", "udhaar.summary"]


def run(coro):
    return asyncio.run(coro)


def open_org(db):
    org = Organism(load_company(), db, sim_start=START, runtimes=RT)
    if "cell_udhaar" not in org.cells:
        org.spawn_cell("udhaar", name="Udhaar", role=CellRole.WORKER, partition_id="dept:finance",
                       cell_id="cell_udhaar", capabilities=CAPS)
        org.set_dial("cell_udhaar", "udhaar.summary", Autonomy.AUTO)
        org.set_dial("cell_udhaar", "udhaar.send_reminder", Autonomy.APPROVE)
        org.set_dial("cell_udhaar", "udhaar.hold_credit", Autonomy.APPROVE)
    return org


@pytest.fixture
def org(tmp_path):
    o = open_org(tmp_path / "u.db")
    ingest_catering(o)
    return o


def inv(amount, due, payments=(), issued="2026-11-01"):
    return {"invoice_id": "i", "amount": amount, "due": due, "issued": issued,
            "payments": [{"paid_on": d, "amount": a} for d, a in payments]}


def test_synthetic_book_shape():
    invs = generate_catering(5)
    assert generate_catering(5) == invs  # seeded, deterministic
    names = {i.client_name for i in invs}
    assert len(names) == len(CLIENTS) == 25
    assert len({i.client_name for i in invs if FAMILY_TAG in i.tags}) == 5
    assert all(5_000 <= i.amount <= 150_000 for i in invs)
    assert any(0 < i.paid_by(DEFAULT_END) < i.amount for i in invs)  # partial payments exist


def test_ageing_math():
    as_of = date(2026, 12, 21)
    assert [bucket_of(d) for d in (-5, 0, 1, 30, 31, 60, 61)] == ["current", "current", "1-30", "1-30", "31-60",
                                                                  "31-60", "61+"]
    s = invoice_state(inv(10_000, "2026-12-01", [("2026-12-05", 4_000), ("2026-12-25", 6_000)]), as_of)
    assert (s["paid"], s["outstanding"], s["days_overdue"], s["bucket"]) == (4_000, 6_000, 20, "1-30")  # later pay ignored
    s = invoice_state(inv(10_000, "2026-12-30"), as_of)
    assert (s["outstanding"], s["days_overdue"], s["bucket"]) == (10_000, 0, "current")
    s = invoice_state(inv(10_000, "2026-12-01", [("2026-12-11", 10_000)]), as_of)
    assert (s["outstanding"], s["bucket"], s["settled_late"]) == (0, "settled", 10)


def test_risk_score_orders_clients_sensibly():
    as_of = date(2026, 12, 21)
    good = [invoice_state(inv(50_000, f"2026-1{m}-01", [(f"2026-1{m}-02", 50_000)]), as_of) for m in (0, 1)]
    worsening = [invoice_state(inv(50_000, "2026-10-20", [("2026-10-25", 50_000)]), as_of),
                 invoice_state(inv(50_000, "2026-11-10", [("2026-11-30", 50_000)]), as_of),
                 invoice_state(inv(50_000, "2026-11-20"), as_of)]
    assert score_client(good)["risk_score"] < 5
    w = score_client(worsening)
    assert w["risk_score"] > HIGH_RISK and w["trend_days"] > 0 and w["worst_days_overdue"] == 31


def test_review_totals_match_hand_computation(org):
    recs = run(run_review(org))
    summ = recs[0]
    assert summ.decision_type == "udhaar.summary" and summ.approval_status == ApprovalStatus.AUTO
    mine = [json.loads(m.content) for m in org.hivemind.query("", "dept:finance", partitions=["dept:finance"],
                                                              kinds=["catering_invoice"], k=500)]
    out_total = sum(invoice_state(i, DEFAULT_END)["outstanding"] for i in mine)
    p = summ.proposed_action.params
    assert p["total_outstanding_inr"] == out_total
    assert sum(b["amount_inr"] for b in p["ageing"].values()) == out_total
    assert len(summ.evidence_memory_ids) == len(mine)  # evidence = the invoice memory ids
    # every reminder's amount is that client's overdue sum and its evidence is that client's invoices
    for r in recs[1:]:
        if r.proposed_action.kind == "udhaar.send_reminder":
            assert r.proposed_action.amount.amount > 0 and r.evidence_memory_ids
            assert set(r.evidence_memory_ids) <= set(summ.evidence_memory_ids)
    cost = org.costs.summary(org.config.id)["cell_udhaar"]  # reminder drafts are metered (stub LLM)
    assert cost["tokens"] > 0 and cost["cost_usd"] > 0


def test_family_clients_are_denied_and_never_sent(org):
    recs = run(run_review(org))
    reminders = [r for r in recs if r.proposed_action.kind == "udhaar.send_reminder"]
    fam = [r for r in reminders if FAMILY_TAG in r.proposed_action.tags]
    other = [r for r in reminders if FAMILY_TAG not in r.proposed_action.tags]
    assert fam and other
    for r in fam:
        assert r.approval_status == ApprovalStatus.DENIED
        assert r.policy.verdict.value == "deny" and "udhaar_regular_clients" in r.policy.matched_line_ids
        assert r.proposed_action.external_facing
    assert all(r.approval_status == ApprovalStatus.PENDING for r in other)  # owner approves the rest
    for r in other:  # even if the owner approves everything pending, nothing reaches a family client
        run(org.approve(r.id))
    sent = {m.metadata["client_id"] for m in org.hivemind.query("", "dept:finance", partitions=["dept:finance"],
                                                                kinds=["udhaar_reminder"], k=500)}
    assert sent == {r.proposed_action.params["client_id"] for r in other}
    assert not sent & {r.proposed_action.params["client_id"] for r in fam}


def test_high_risk_repeat_orderers_get_hold_credit(org):
    recs = run(run_review(org))
    holds = [r for r in recs if r.proposed_action.kind == "udhaar.hold_credit"]
    assert holds
    for h in holds:
        p = h.proposed_action
        assert p.params["risk_score"] >= HIGH_RISK and not p.external_facing and FAMILY_TAG not in p.tags
        assert h.approval_status == ApprovalStatus.PENDING and h.evidence_memory_ids
    hold_clients = {h.proposed_action.params["client_id"] for h in holds}
    # every hold client also has a reminder, and no low-risk client was held
    assert hold_clients <= {r.proposed_action.params["client_id"] for r in recs
                            if r.proposed_action.kind == "udhaar.send_reminder"}
    run(org.approve(holds[0].id))
    held = org.hivemind.query("", "dept:finance", partitions=["dept:finance"], kinds=["credit_hold"], k=10)
    assert len(held) == 1 and held[0].metadata["client_id"] == holds[0].proposed_action.params["client_id"]


def test_as_of_does_not_peek_at_later_invoices(org):
    early = run(run_review(org, date(2026, 11, 20)))[0].proposed_action.params
    late = run(run_review(org, DEFAULT_END))[0].proposed_action.params
    assert len(early["clients"]) < len(late["clients"]) or early["total_outstanding_inr"] != late["total_outstanding_inr"]


def test_restart_safe(tmp_path):
    db = tmp_path / "r.db"
    org = open_org(db)
    ingest_catering(org)
    recs = run(run_review(org))
    pending = {r.id for r in recs if r.approval_status == ApprovalStatus.PENDING}
    denied = {r.id for r in recs if r.approval_status == ApprovalStatus.DENIED}
    assert pending and denied
    org.close()

    org2 = open_org(db)  # same cell, same dials, same ledger, same memory
    assert org2.cells["cell_udhaar"].dial("udhaar.send_reminder") == Autonomy.APPROVE
    assert {r.id for r in org2.pending()} >= pending
    assert {r.id for r in org2.ledger.list(org2.config.id, status=ApprovalStatus.DENIED)} >= denied
    ingest_catering(org2)  # idempotent re-seed
    first = next(r for r in org2.pending() if r.proposed_action.kind == "udhaar.send_reminder")
    done = run(org2.approve(first.id))
    assert done.approval_status in (ApprovalStatus.EXECUTED, ApprovalStatus.AUTO)
    again = run(run_review(org2))  # a second review after restart still works and still denies family
    assert any(r.approval_status == ApprovalStatus.DENIED for r in again)
    org2.close()
