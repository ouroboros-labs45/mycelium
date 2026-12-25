"""Aggregator settlement model: per-order lines, adjustments, summary."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from .models import Adjustment, Order, PayoutLine, PayoutStatement, PayoutSummary
from .terms import COMMISSION_RATE, PG_FEE_RATE, PLATFORM_FAULT_REASONS, TCS_RATE, TDS_RATE, q2

ZERO = Decimal("0")


def taxable_value(o: Order) -> Decimal:
    return o.gross - o.discount_platform - o.discount_restaurant + o.packaging


def correct_refund_charged(o: Order) -> Decimal:
    """Restaurant-fault refunds are charged to the restaurant; platform-fault ones are not."""
    if o.refund_amount and o.refund_reason not in PLATFORM_FAULT_REASONS:
        return o.refund_amount
    return ZERO


def build_line(o: Order, *, rate: Decimal | None = None, refund_charged: Decimal | None = None) -> PayoutLine:
    rate = COMMISSION_RATE[o.platform] if rate is None else rate
    refund = correct_refund_charged(o) if refund_charged is None else refund_charged
    commission = q2(o.gross * rate)
    pg = q2(o.gross * PG_FEE_RATE[o.platform])
    tcs = q2(taxable_value(o) * TCS_RATE)
    tds = q2(taxable_value(o) * TDS_RATE)
    net = o.gross + o.packaging - commission - pg - tcs - tds - o.discount_restaurant - refund
    return PayoutLine(
        order_id=o.order_id, order_date=o.ts.date(), gross=o.gross, packaging=o.packaging,
        commission_rate=rate, commission=commission, pg_fee=pg, tcs=tcs, tds=tds,
        discount_restaurant=o.discount_restaurant, refund_charged=refund, net=net,
    )


def cancel_compensation(o: Order, share: Decimal) -> Decimal:
    return q2(o.gross * share)


def build_statement(
    platform: str, branch: str, start: date, end: date, lines: list[PayoutLine], adjustments: list[Adjustment]
) -> PayoutStatement:
    lines = sorted(lines, key=lambda l: l.order_id)
    adjustments = sorted(adjustments, key=lambda a: (a.order_id or "~", a.kind))
    s = lambda f: sum((getattr(l, f) for l in lines), ZERO)  # noqa: E731
    line_net = s("net")
    adj_total = sum((a.amount for a in adjustments), ZERO)
    summary = PayoutSummary(
        order_count=len(lines), gross=s("gross"), packaging=s("packaging"), commission=s("commission"),
        pg_fee=s("pg_fee"), tcs=s("tcs"), tds=s("tds"), discount_restaurant=s("discount_restaurant"),
        refund_charged=s("refund_charged"), line_net=line_net, adjustments_total=adj_total,
        net_payout=line_net + adj_total,
    )
    iso = start.isocalendar()
    return PayoutStatement(
        statement_id=f"PAY-{platform}-{branch}-{iso.year}W{iso.week:02d}", platform=platform, branch_id=branch,
        period_start=start, period_end=end, lines=tuple(lines), adjustments=tuple(adjustments), summary=summary,
    )
