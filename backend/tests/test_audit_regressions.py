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
