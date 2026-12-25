"""Platform settlement terms (the contract the reconciler is allowed to know). SYNTHETIC numbers (illustrative, not real Swiggy/Zomato rates)."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

PLATFORMS = ("swiggy", "zomato")  # aggregators that issue payout statements
ALL_PLATFORMS = ("swiggy", "zomato", "direct")

COMMISSION_RATE = {"swiggy": Decimal("0.20"), "zomato": Decimal("0.22")}
PG_FEE_RATE = {"swiggy": Decimal("0.0190"), "zomato": Decimal("0.0200")}
TCS_RATE = Decimal("0.01")   # GST TCS on taxable value
TDS_RATE = Decimal("0.001")  # s.194-O TDS on taxable value
GST_RATE = Decimal("0.05")
CANCEL_COMPENSATION_SHARE = Decimal("0.50")  # of item gross, when the customer cancels after prep started

# Refund reasons. Platform-fault refunds must NOT be charged to the restaurant.
RESTAURANT_FAULT_REASONS = frozenset({"missing_item", "food_quality"})
PLATFORM_FAULT_REASONS = frozenset({"late_delivery", "rider_issue"})

CENT = Decimal("0.01")


def q2(x: Decimal) -> Decimal:
    return x.quantize(CENT, rounding=ROUND_HALF_UP)
