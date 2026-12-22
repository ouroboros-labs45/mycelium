"""Tests for Dubai Compliance cell + synthetic Q4 2026 Dubai data + UAE residency isolation."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from decimal import Decimal

import pytest

import mycelium.cells as cells_pkg
from mycelium.cells.dubai_compliance import (
    CAP_FIX_ISSUE,
    CAP_VAT_RETURN,
    DubaiCompliance,
    is_valid_uae_trn,
    q2,
)
from mycelium.contracts.cell import Autonomy, CellRole, Task
from mycelium.contracts.common import Currency, Residency
from mycelium.contracts.decision import ApprovalStatus
from mycelium.contracts.events import EventType
from mycelium.contracts.hivemind import (
    AGGREGATE_KIND,
    GLOBAL_AGGREGATE_FIELDS,
    Modality,
    ResidencyViolation,
    validate_global_aggregate,
)
from mycelium.contracts.policy import Executor, Verdict
from mycelium.runtime.organism import Organism
from mycelium.seed import load_company
from mycelium.synth.dubai import (
    CHANNELS,
    DEFAULT_QUARTER,
    PARTITION,
    PURCHASE_INVOICE_KIND,
    SALES_BATCH_KIND,
    generate_dubai_quarter,
    to_memory_items,
)

D = Decimal
START = datetime(2026, 12, 31, 18, 0, tzinfo=timezone.utc)
CAPS = [CAP_VAT_RETURN, CAP_FIX_ISSUE]


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def register_runtime(monkeypatch):
    monkeypatch.setitem(cells_pkg.RUNTIMES, DubaiCompliance.kind, DubaiCompliance)


def make_org(db_path):
    org = Organism(load_company(), db_path, sim_start=START)
    if "cell_dubai_compliance" not in org.cells:
        org.spawn_cell(
            DubaiCompliance.kind,
            name="Dubai Compliance",
            role=CellRole.WORKER,
            partition_id=PARTITION,
            capabilities=CAPS,
            cell_id="cell_dubai_compliance",
        )
    return org


@pytest.fixture
def org_and_quarter(register_runtime, tmp_path):
    org = make_org(tmp_path / "dubai.db")
    q = generate_dubai_quarter(seed=2026, quarter=DEFAULT_QUARTER)
    items = to_memory_items(q, org.config.id)
    org.ingest(items)
    yield org, q, items
    org.close()


def test_synth_dubai_quarter_deterministic_and_complete():
    q1 = generate_dubai_quarter(seed=2026, quarter=DEFAULT_QUARTER)
    q2_gen = generate_dubai_quarter(seed=2026, quarter=DEFAULT_QUARTER)
    assert q1 == q2_gen
    assert len(q1.sales_batches) == 13
    assert q1.sales_batches[0].period_start == "2026-10-01"
    assert q1.sales_batches[-1].period_end == "2026-12-31"

    all_orders = [o for b in q1.sales_batches for o in b.orders]
    all_refunds = [r for b in q1.sales_batches for r in b.refunds]
    assert {o.channel for o in all_orders} == set(CHANNELS)
    assert {o.tax_treatment for o in all_orders} == {"standard", "zero_rated", "exempt"}
    assert any(r.credit_note_id is not None for r in all_refunds)
    assert any(r.credit_note_id is None for r in all_refunds)
    assert any(i.supplier_trn is not None for i in q1.purchase_invoices)
    assert sum(1 for i in q1.purchase_invoices if i.supplier_trn is None) == 2
    assert 3 <= len(q1.planted_issues) <= 4
    assert {p.issue_type for p in q1.planted_issues} == {
        "missing_supplier_trn",
        "refund_missing_credit_note",
        "platform_statement_mismatch",
    }


def test_to_memory_items_layout_and_global_aggregates(org_and_quarter):
    org, q, items = org_and_quarter
    sales_items = [m for m in items if m.kind == SALES_BATCH_KIND]
    inv_items = [m for m in items if m.kind == PURCHASE_INVOICE_KIND]
    agg_items = [m for m in items if m.kind == AGGREGATE_KIND]

    assert len(sales_items) == 13
    assert len(inv_items) == len(q.purchase_invoices)
    assert len(agg_items) == 13

    for m in (*sales_items, *inv_items):
        assert m.partition_id == PARTITION
        assert m.residency == Residency.UAE
        assert m.modality == Modality.TABLE
        assert m.synthetic is True

    for agg in agg_items:
        assert agg.partition_id == PARTITION
        assert agg.residency == Residency.GLOBAL
        assert agg.modality == Modality.TABLE
        assert agg.synthetic is True
        validate_global_aggregate(agg)
        row = json.loads(agg.content)
        assert set(row) <= GLOBAL_AGGREGATE_FIELDS
        assert row["outlet_id"] == "dubai-karama"
        assert row["currency"] == "AED"

    # Idempotent re-ingest
    assert org.ingest(items) == [m.id for m in items]


def test_vat_return_arithmetic_matches_hand_computation(org_and_quarter):
    org, q, _ = org_and_quarter
    task = Task(
        id="task_vat_q4",
        company_id=org.config.id,
        kind="compliance.vat_return",
        partition_id=PARTITION,
        payload={"quarter": DEFAULT_QUARTER},
    )
    recs = run(org.submit(task))
    vat_recs = [r for r in recs if r.proposed_action.kind == "compliance.prepare_vat_return"]
    assert len(vat_recs) == 1
    vat_dec = vat_recs[0]

    # Hand computation directly from raw Hivemind UAE memories.
    raw_batches = [
        json.loads(m.content)
        for m in org.hivemind.query("", PARTITION, partitions=[PARTITION], kinds=[SALES_BATCH_KIND], k=500)
    ]
    raw_invoices = [
        json.loads(m.content)
        for m in org.hivemind.query("", PARTITION, partitions=[PARTITION], kinds=[PURCHASE_INVOICE_KIND], k=5000)
    ]

    std_net = sum(
        (D(o["net_aed"]) for b in raw_batches for o in b["orders"] if o["tax_treatment"] == "standard"),
        D("0.00"),
    )
    std_vat = sum(
        (D(o["vat_aed"]) for b in raw_batches for o in b["orders"] if o["tax_treatment"] == "standard"),
        D("0.00"),
    )
    zero_net = sum(
        (D(o["net_aed"]) for b in raw_batches for o in b["orders"] if o["tax_treatment"] == "zero_rated"),
        D("0.00"),
    )
    exempt_net = sum(
        (D(o["net_aed"]) for b in raw_batches for o in b["orders"] if o["tax_treatment"] == "exempt"),
        D("0.00"),
    )
    credited_ref_net = sum(
        (D(r["net_aed"]) for b in raw_batches for r in b["refunds"] if r.get("credit_note_id")),
        D("0.00"),
    )
    credited_ref_vat = sum(
        (D(r["vat_aed"]) for b in raw_batches for r in b["refunds"] if r.get("credit_note_id")),
        D("0.00"),
    )
    uncredited_ref_vat = sum(
        (D(r["vat_aed"]) for b in raw_batches for r in b["refunds"] if not r.get("credit_note_id")),
        D("0.00"),
    )
    rec_input_vat = sum(
        (D(i["vat_aed"]) for i in raw_invoices if is_valid_uae_trn(i.get("supplier_trn"))),
        D("0.00"),
    )
    non_rec_input_vat = sum(
        (D(i["vat_aed"]) for i in raw_invoices if not is_valid_uae_trn(i.get("supplier_trn"))),
        D("0.00"),
    )

    expected_output_vat = q2(std_vat - credited_ref_vat)
    expected_recoverable = q2(rec_input_vat)
    expected_net_payable = q2(expected_output_vat - expected_recoverable)
    expected_box_1b_supplies = q2(std_net - credited_ref_net)
    expected_box_8_supplies = q2(expected_box_1b_supplies + zero_net + exempt_net)

    p = vat_dec.proposed_action
    assert p.capability == CAP_VAT_RETURN
    assert p.amount is not None
    assert p.amount.currency == Currency.AED
    assert p.amount.amount == abs(expected_net_payable)
    assert p.params["simplified_demo"] is True
    assert "simplified demo" in p.params["disclaimer"].lower()
    assert D(p.params["output_vat_aed"]) == expected_output_vat
    assert D(p.params["recoverable_input_vat_aed"]) == expected_recoverable
    assert D(p.params["non_recoverable_input_vat_aed"]) == q2(non_rec_input_vat)
    assert D(p.params["uncredited_refund_vat_aed"]) == q2(uncredited_ref_vat)
    assert D(p.params["net_vat_payable_aed"]) == expected_net_payable

    boxes = p.params["vat201_boxes"]
    assert D(boxes["box_1b_dubai_standard_rated_supplies_aed"]) == expected_box_1b_supplies
    assert D(boxes["box_1b_dubai_standard_rated_vat_aed"]) == expected_output_vat
    assert D(boxes["box_4_zero_rated_supplies_aed"]) == q2(zero_net)
    assert D(boxes["box_5_exempt_supplies_aed"]) == q2(exempt_net)
    assert D(boxes["box_8_total_supplies_aed"]) == expected_box_8_supplies
    assert D(boxes["box_12_total_due_tax_aed"]) == expected_output_vat
    assert D(boxes["box_13_total_recoverable_tax_aed"]) == expected_recoverable
    assert D(boxes["box_14_net_vat_payable_aed"]) == expected_net_payable

    # Draft came from StubLLM and cost was metered.
    assert p.draft and "VAT 201" in p.draft and "SIMPLIFIED DEMO" in p.draft
    assert p.params["llm_stub"] is True
    assert vat_dec.token_cost > 0 and vat_dec.cost_usd > 0
    cost_summary = org.costs.summary(org.config.id)["cell_dubai_compliance"]
    assert cost_summary["tokens"] > 0 and cost_summary["cost_usd"] > 0


def test_planted_issues_detected_with_evidence(org_and_quarter):
    org, q, _ = org_and_quarter
    task = Task(
        id="task_vat_issues",
        company_id=org.config.id,
        kind="compliance.vat_return",
        partition_id=PARTITION,
        payload={"quarter": DEFAULT_QUARTER},
    )
    recs = run(org.submit(task))
    fix_recs = [r for r in recs if r.proposed_action.kind == "compliance.fix_issue"]
    assert len(fix_recs) == len(q.planted_issues) == 4

    found_pairs = {(r.proposed_action.params["issue_type"], r.proposed_action.params["ref_id"]) for r in fix_recs}
    planted_pairs = {(p.issue_type, p.ref_id) for p in q.planted_issues}
    assert found_pairs == planted_pairs

    for r in fix_recs:
        p = r.proposed_action
        assert p.capability == CAP_FIX_ISSUE
        assert p.external_facing is False
        assert p.target_partition == PARTITION
        assert p.amount is not None and p.amount.currency == Currency.AED and p.amount.amount > 0
        assert r.evidence_memory_ids, "every flagged issue must cite evidence memory ids"
        # Every cited evidence item is readable inside branch:dubai-karama and is UAE-resident.
        for mid in r.evidence_memory_ids:
            ev = org.hivemind.read(mid, PARTITION)
            assert ev.partition_id == PARTITION and ev.residency == Residency.UAE


def test_vat_filing_is_pending_human_only_even_at_auto_dial(org_and_quarter):
    org, _, _ = org_and_quarter
    task = Task(
        id="task_vat_policy",
        company_id=org.config.id,
        kind="compliance.vat_return",
        partition_id=PARTITION,
        payload={"quarter": DEFAULT_QUARTER},
    )
    recs = run(org.submit(task))
    vat_dec = next(r for r in recs if r.proposed_action.kind == "compliance.prepare_vat_return")

    assert "tax_filing" in vat_dec.proposed_action.tags
    assert vat_dec.approval_status == ApprovalStatus.PENDING
    assert vat_dec.policy is not None
    assert vat_dec.policy.verdict == Verdict.REQUIRE_APPROVAL
    assert vat_dec.policy.executor == Executor.HUMAN
    assert vat_dec.policy.effective_autonomy == Autonomy.SUGGEST
    assert "uae_tax_filing" in vat_dec.policy.matched_line_ids

    # Even if someone cranks the cell dial up to AUTO, uae_tax_filing (human_only) MUST still keep it PENDING.
    org.set_dial("cell_dubai_compliance", CAP_VAT_RETURN, Autonomy.AUTO, reason="test override")
    recs2 = run(org.submit(Task(
        id="task_vat_policy_2",
        company_id=org.config.id,
        kind="compliance.vat_return",
        partition_id=PARTITION,
        payload={"quarter": DEFAULT_QUARTER},
    )))
    vat_dec2 = next(r for r in recs2 if r.proposed_action.kind == "compliance.prepare_vat_return")
    assert vat_dec2.approval_status == ApprovalStatus.PENDING
    assert vat_dec2.policy.verdict == Verdict.REQUIRE_APPROVAL
    assert vat_dec2.policy.executor == Executor.HUMAN
    assert vat_dec2.policy.effective_autonomy == Autonomy.SUGGEST
    assert "uae_tax_filing" in vat_dec2.policy.matched_line_ids

    # Accountant approval marks APPROVED (human submits, no automated filing side effect).
    approved = run(org.approve(vat_dec.id, by="uae_accountant"))
    assert approved.approval_status == ApprovalStatus.APPROVED


def test_residency_isolation_and_global_aggregates(org_and_quarter):
    org, _, items = org_and_quarter
    # Run compliance task + approve one fix_issue so the cell also writes its own memories.
    org.set_dial("cell_dubai_compliance", CAP_FIX_ISSUE, Autonomy.APPROVE)
    recs = run(org.submit(Task(
        id="task_vat_residency",
        company_id=org.config.id,
        kind="compliance.vat_return",
        partition_id=PARTITION,
        payload={"quarter": DEFAULT_QUARTER},
    )))
    vat_dec = next(r for r in recs if r.proposed_action.kind == "compliance.prepare_vat_return")
    fix_dec = next(r for r in recs if r.proposed_action.kind == "compliance.fix_issue")
    done_fix = run(org.approve(fix_dec.id, by="dubai_manager"))
    assert done_fix.approval_status == ApprovalStatus.EXECUTED

    # Every memory written by DubaiCompliance stayed in branch:dubai-karama with Residency.UAE.
    all_dxb = org.hivemind.query("", PARTITION, partitions=[PARTITION], k=5000, company_id=org.config.id)
    cell_written = [m for m in all_dxb if m.author_cell_id == "cell_dubai_compliance"]
    assert cell_written
    for m in cell_written:
        assert m.partition_id == PARTITION
        assert m.residency == Residency.UAE

    # An IN-partition reader ("dept:finance") MUST get ResidencyViolation on UAE memories.
    uae_items = [m for m in all_dxb if m.residency == Residency.UAE]
    assert any(m.kind == SALES_BATCH_KIND for m in uae_items)
    assert any(m.kind == PURCHASE_INVOICE_KIND for m in uae_items)
    assert any(m.kind == "vat_return_workpaper" for m in uae_items)
    assert any(m.kind == "compliance_issue_action" for m in uae_items)

    sample_uae = [
        next(m for m in uae_items if m.kind == SALES_BATCH_KIND),
        next(m for m in uae_items if m.kind == PURCHASE_INVOICE_KIND),
        next(m for m in uae_items if m.kind == "vat_return_workpaper"),
        next(m for m in uae_items if m.kind == "compliance_issue_action"),
    ]
    for m in sample_uae:
        with pytest.raises(ResidencyViolation):
            org.hivemind.read(m.id, requester_partition="dept:finance")
        with pytest.raises(ResidencyViolation):
            org.hivemind.read(m.id, requester_partition="global")

    violations = [e for e in org.bus.replay(org.config.id) if e.type == EventType.POLICY_VIOLATION]
    assert len(violations) >= len(sample_uae) * 2

    # Trace from dept:finance leaks zero UAE items; trace from branch:dubai-karama sees all evidence.
    assert org.hivemind.trace(vat_dec.id, "dept:finance") == []
    assert len(org.hivemind.trace(vat_dec.id, PARTITION)) == len(vat_dec.evidence_memory_ids)

    # Weekly GLOBAL aggregates ARE readable from both "dept:finance" (IN) and "global".
    agg_items = [m for m in items if m.kind == AGGREGATE_KIND]
    assert len(agg_items) == 13
    for agg in agg_items:
        got_in = org.hivemind.read(agg.id, requester_partition="dept:finance")
        got_global = org.hivemind.read(agg.id, requester_partition="global")
        assert got_in.id == agg.id and got_global.id == agg.id

    # Querying branch:dubai-karama from dept:finance returns ONLY the 13 GLOBAL aggregates.
    visible_to_finance = org.hivemind.query(
        "", "dept:finance", partitions=[PARTITION], k=500, company_id=org.config.id
    )
    assert len(visible_to_finance) == 13
    assert all(m.kind == AGGREGATE_KIND and m.residency == Residency.GLOBAL for m in visible_to_finance)


def test_restart_safe(register_runtime, tmp_path):
    db = tmp_path / "restart.db"
    org = make_org(db)
    q = generate_dubai_quarter(seed=2026, quarter=DEFAULT_QUARTER)
    org.ingest(to_memory_items(q, org.config.id))
    recs = run(org.submit(Task(
        id="task_vat_restart",
        company_id=org.config.id,
        kind="compliance.vat_return",
        partition_id=PARTITION,
        payload={"quarter": DEFAULT_QUARTER},
    )))
    pending_ids = {r.id for r in recs if r.approval_status == ApprovalStatus.PENDING}
    assert len(pending_ids) == 5  # 1 VAT return + 4 fix_issue
    org.close()

    org2 = make_org(db)
    assert "cell_dubai_compliance" in org2.cells
    assert {r.id for r in org2.pending()} >= pending_ids
    org2.close()
