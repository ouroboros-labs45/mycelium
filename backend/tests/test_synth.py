import json
import re
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from mycelium.contracts.common import Residency
from mycelium.contracts.hivemind import MemoryItem, Modality
from mycelium.synth import DiscrepancyKind as K
from mycelium.synth import answer_key, generate_week, to_memory_items
from mycelium.synth.terms import (CANCEL_COMPENSATION_SHARE, COMMISSION_RATE, PG_FEE_RATE, PLATFORM_FAULT_REASONS,
                                  TCS_RATE, TDS_RATE, q2)

WEEK = date(2026, 12, 14)


@pytest.fixture(scope="module")
def week():
    return generate_week(42, WEEK)


@pytest.fixture(scope="module")
def clean():
    return generate_week(42, WEEK, n_discrepancies=0)


def test_determinism(week):
    again = generate_week(42, WEEK)
    assert again == week
    assert again.model_dump_json() == week.model_dump_json()
    assert generate_week(43, WEEK) != week


def test_shape(week):
    assert len(week.orders) > 4 * 7 * 150
    assert {o.platform for o in week.orders} == {"swiggy", "zomato", "direct"}
    assert {o.branch_id for o in week.orders} == {"hyd-banjara", "hyd-gachibowli", "hyd-tolichowki", "hyd-kondapur"}
    assert len({o.order_id for o in week.orders}) == len(week.orders)
    assert len(week.payouts) == 8  # 2 platforms x 4 branches
    assert 8 <= len(week.answer_key) <= 15
    assert {d.kind for d in week.answer_key} == set(K)
    assert answer_key(week) == week.answer_key


def _expected_net(o):
    commission = q2(o.gross * COMMISSION_RATE[o.platform])
    taxable = o.gross - o.discount_platform - o.discount_restaurant + o.packaging
    refund = o.refund_amount if o.refund_amount and o.refund_reason not in PLATFORM_FAULT_REASONS else Decimal(0)
    return (o.gross + o.packaging - commission - q2(o.gross * PG_FEE_RATE[o.platform]) - q2(taxable * TCS_RATE)
            - q2(taxable * TDS_RATE) - o.discount_restaurant - refund)


def test_payout_arithmetic_balances_when_clean(clean):
    assert clean.answer_key == ()
    for st in clean.payouts:
        orders = [o for o in clean.orders if o.platform == st.platform and o.branch_id == st.branch_id]
        paid = [o for o in orders if o.status in ("delivered", "refunded")]
        comp = sum((q2(o.gross * CANCEL_COMPENSATION_SHARE) for o in orders if o.status == "cancelled_after_prep"), Decimal(0))
        ads = sum((a.amount for a in st.adjustments if a.kind == "ad_spend"), Decimal(0))
        assert {l.order_id for l in st.lines} == {o.order_id for o in paid}
        assert st.summary.line_net == sum((_expected_net(o) for o in paid), Decimal(0))
        assert st.summary.net_payout == st.summary.line_net + comp + ads
        s = st.summary
        assert s.line_net == s.gross + s.packaging - s.commission - s.pg_fee - s.tcs - s.tds - s.discount_restaurant - s.refund_charged
        assert all(l.net == _expected_net(next(o for o in paid if o.order_id == l.order_id)) for l in st.lines[:20])


def test_order_money_consistent(week):
    for o in week.orders:
        assert o.customer_total == o.gross - o.discount_platform - o.discount_restaurant + o.packaging + o.gst
        assert (o.refund_reason is not None) == (o.status == "refunded")
        if o.platform == "direct":
            assert o.discount_platform == 0


def detect(week):
    """Independent reconciler: only orders + payouts + public terms."""
    orders = {o.order_id: o for o in week.orders}
    found = set()
    for st in week.payouts:
        in_stmt = {l.order_id for l in st.lines}
        comp_for = {a.order_id for a in st.adjustments if a.kind == "cancel_compensation"}
        ded_for = {a.order_id for a in st.adjustments if a.kind == "commission_deduction"}
        for l in st.lines:
            o = orders[l.order_id]
            if l.commission_rate != COMMISSION_RATE[st.platform]:
                found.add((K.WRONG_COMMISSION_RATE, l.order_id))
            if l.refund_charged and o.refund_reason in PLATFORM_FAULT_REASONS:
                found.add((K.PLATFORM_FAULT_REFUND_CHARGED, l.order_id))
        for oid in ded_for:
            if oid in in_stmt:
                found.add((K.DUPLICATE_DEDUCTION, oid))
        for o in week.orders:
            if o.platform != st.platform or o.branch_id != st.branch_id:
                continue
            if o.status == "delivered" and o.order_id not in in_stmt:
                found.add((K.MISSING_ORDER, o.order_id))
            if o.status == "cancelled_after_prep" and o.order_id not in comp_for:
                found.add((K.UNCOMPENSATED_CANCEL_AFTER_PREP, o.order_id))
    return found


@pytest.mark.parametrize("seed", [1, 42, 2026])
def test_answer_key_detectable_from_orders_and_payouts_only(seed):
    w = generate_week(seed, WEEK)
    assert detect(w) == {(d.kind, d.order_id) for d in w.answer_key}
    assert all(d.loss_inr > 0 for d in w.answer_key)


def test_clean_week_has_no_findings(clean):
    assert detect(clean) == set()


def test_memory_items_validate(week):
    items = to_memory_items(week, "co_dum_pukht_demo")
    assert len(items) == 4 * 7 + 4 * 7 + 8  # order batches + support-ticket batches + statements
    assert all('refund_reason' not in o for i in items if i.kind == 'order_batch' for o in __import__('json').loads(i.content)['orders'])
    assert len({i.id for i in items}) == len(items)
    assert items == to_memory_items(week, "co_dum_pukht_demo")
    for i in items:
        MemoryItem.model_validate(i.model_dump())
        assert i.modality == Modality.TABLE and i.residency == Residency.IN and i.synthetic
        assert i.kind in ("order_batch", "payout_statement", "support_ticket_batch")
        assert i.partition_id.startswith("branch:hyd-")
        assert i.source_ref.startswith("synthetic:")
        json.loads(i.content)
    blob = "".join(i.content + json.dumps(i.metadata) for i in items)
    assert "ak_0" not in blob and "wrong_commission_rate" not in blob


def test_reconciler_side_never_imports_synth():
    """The organism (cells, runtime, store, contracts, world) never imports synth; nothing outside synth
    touches the answer key. Only the demo loader in api/ may call generate_week/to_memory_items."""
    pkg = Path(__file__).resolve().parents[1] / "mycelium"
    banned = {"cells", "runtime", "store", "contracts", "world", "drivers", "domain", "evolution", "llm", "referee"}
    for f in pkg.rglob("*.py"):
        if "synth" in f.parts:
            continue
        src = f.read_text()
        assert "answer_key" not in src, f
        if banned & set(f.relative_to(pkg).parts):
            assert not re.search(r"^\s*(from|import)\s+(mycelium\.synth|\.\.synth|\.synth)\b", src, re.M), f
