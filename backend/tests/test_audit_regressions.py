import pytest
from mycelium.cells.payout_reconciler import reconcile_statement


@pytest.mark.parametrize("rate,fee,expected", [
    ("0.15", 15, []), ("0.20", 25, ["5.00"]), ("0.25", 25, ["5.00"]),
    ("0.25", 20, []), ("0.20", 20, []),
])
def test_dispute_only_actual_overcharges(rate, fee, expected):
    line = dict(order_id="1", commission_rate=rate, commission=fee, gross=100, refund_charged=0)
    credit = dict(order_id="1", kind="commission_deduction", amount=5)
    stmt = dict(platform="swiggy", branch_id="B", lines=[line], adjustments=[credit])
    assert [x["claim_inr"] for x in reconcile_statement(stmt, {})] == expected


def test_import_is_lossless_or_rejected():
    from mycelium.onboard import parse_document
    p = parse_document('invoice, A, "42,000", 2026-11-01\ninvoice, B, "1,23,456.78", 2026-11-10')
    assert [v["amount"] for v in p.invoices] == [42000, 123456.78]
    assert p.invoices[0]["due"] == "2026-11-01"
    for line in ("invoice, A, 42,000, 2026-11-01", "invoice, A, 100",
                 "invoice, A, -12, 2026-11-10", "invoice, A, 1, 2026-02-30"):
        p = parse_document(line)
        assert p.errors and not p.invoices
    assert not parse_document("private booking").detected_regions
    assert not parse_document("A owes ₹100").invoices
    assert len(parse_document("invoice, A, 100, 2026-11-01\n" * 121).invoices) == 121


@pytest.mark.parametrize("ticket,expected", [
    ("Delivery was not late. The biryani was cold.", None),
    ("The rider was excellent, the restaurant forgot my drink.", "missing_item"),
    ("The restaurant was late preparing the food.", None),
    ("Rider arrived on time. Missing item.", "missing_item"),
    ("The rider was great.", None), ("No delay. Food quality was bad.", None),
    ("The driver never arrived.", "rider_issue"), ("Delivery was late.", "late_delivery"),
    ("Delivery was late and food was cold.", None),
])
def test_ambiguous_tickets_cannot_assign_platform_fault(ticket, expected):
    from mycelium.cells.ratings_sleuth import classify_ticket
    assert classify_ticket(ticket) == expected


def test_seeded_tickets_still_match():
    from mycelium.cells.ratings_sleuth import classify_ticket
    from mycelium.synth.memory import TICKET_TEXT
    for cause, examples in TICKET_TEXT.items():
        for message in examples:
            assert classify_ticket(message) == cause, message


def test_imported_buyer_uses_grade_and_no_fabricated_reference():
    import asyncio
    from mycelium.runtime import bootstrap
    from mycelium.seed import load_company
    from mycelium.synth.suppliers import generate_quotes, quote_memory_item
    from mycelium.contracts import Task
    from dataclasses import replace
    from datetime import date, datetime, timedelta

    org = bootstrap(load_company())
    try:
        q = generate_quotes(41, date(2026, 12, 14), 0)[0]
        for i, grade in enumerate(["standard", "premium", "premium"]):
            t = datetime.fromisoformat(q.quoted_at) + timedelta(hours=i)
            entry = quote_memory_item(replace(q, grade=grade, quote_id=str(i), quoted_at=t.isoformat()), org.config.id)
            entry = entry.model_copy(update={"metadata": {"source": "user_pasted"}, "source_ref": f"quote/{i}"})
            org.ingest([entry])
            task = Task(id=f"t{i}", company_id=org.config.id, kind="procurement.quote",
                        partition_id="dept:procurement", payload={"quote_memory_id": entry.id, "category": q.category})
            rec = asyncio.run(org.submit(task))[0].proposed_action
            assert rec.params["reference_basis"] == "item+grade"
            assert rec.params["reference_count"] == int(i == 2)
            if i < 2:
                assert rec.kind == "supplier.request_price"
    finally:
        org.close()
