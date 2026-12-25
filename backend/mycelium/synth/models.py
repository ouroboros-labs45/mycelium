"""Frozen pydantic models for the synthetic week."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from ..contracts.common import Model


class OrderStatus(StrEnum):
    DELIVERED = "delivered"
    CANCELLED = "cancelled"  # before prep started: no money moves
    CANCELLED_AFTER_PREP = "cancelled_after_prep"  # customer-side; platform owes compensation
    REFUNDED = "refunded"


class OrderItem(Model):
    name: str
    qty: int
    unit_price: Decimal


class Order(Model):
    order_id: str
    branch_id: str  # e.g. "hyd-banjara" (partition is "branch:<id>")
    platform: str  # swiggy | zomato | direct
    ts: datetime
    items: tuple[OrderItem, ...]
    gross: Decimal  # item total before discounts
    discount_platform: Decimal  # funded by the platform
    discount_restaurant: Decimal  # funded by the restaurant
    packaging: Decimal
    gst: Decimal  # 5% of (gross - discounts + packaging)
    customer_total: Decimal
    status: OrderStatus
    refund_reason: str | None = None
    refund_amount: Decimal = Decimal("0")


class PayoutLine(Model):
    order_id: str
    order_date: date
    gross: Decimal
    packaging: Decimal
    commission_rate: Decimal
    commission: Decimal
    pg_fee: Decimal
    tcs: Decimal
    tds: Decimal
    discount_restaurant: Decimal
    refund_charged: Decimal
    net: Decimal  # gross + packaging - commission - pg_fee - tcs - tds - discount_restaurant - refund_charged


class Adjustment(Model):
    kind: str  # ad_spend | cancel_compensation | commission_deduction
    order_id: str | None
    amount: Decimal  # signed: + credit to restaurant, - debit
    note: str = ""


class PayoutSummary(Model):
    order_count: int
    gross: Decimal
    packaging: Decimal
    commission: Decimal
    pg_fee: Decimal
    tcs: Decimal
    tds: Decimal
    discount_restaurant: Decimal
    refund_charged: Decimal
    line_net: Decimal
    adjustments_total: Decimal
    net_payout: Decimal  # line_net + adjustments_total


class PayoutStatement(Model):
    statement_id: str
    platform: str
    branch_id: str
    period_start: date
    period_end: date
    lines: tuple[PayoutLine, ...]
    adjustments: tuple[Adjustment, ...]
    summary: PayoutSummary


class DiscrepancyKind(StrEnum):
    WRONG_COMMISSION_RATE = "wrong_commission_rate"
    PLATFORM_FAULT_REFUND_CHARGED = "platform_fault_refund_charged"
    MISSING_ORDER = "missing_order"
    DUPLICATE_DEDUCTION = "duplicate_deduction"
    UNCOMPENSATED_CANCEL_AFTER_PREP = "uncompensated_cancel_after_prep"


class Discrepancy(Model):
    """Ground-truth answer key entry. The reconciler must never read this."""

    key_id: str
    kind: DiscrepancyKind
    platform: str
    branch_id: str
    order_id: str
    expected_amount: Decimal
    actual_amount: Decimal
    loss_inr: Decimal  # what the restaurant is out of pocket (positive)
    note: str


class SynthWeek(Model):
    seed: int
    week_start: date
    week_end: date
    orders: tuple[Order, ...]
    payouts: tuple[PayoutStatement, ...]
    answer_key: tuple[Discrepancy, ...]
