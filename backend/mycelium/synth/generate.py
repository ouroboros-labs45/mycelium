"""generate_week: orders + payouts + planted discrepancies (answer key)."""

from __future__ import annotations

import random
from datetime import date, timedelta
from decimal import Decimal

from .models import (Adjustment, Discrepancy, DiscrepancyKind as K, Order, OrderStatus, PayoutLine,
                     SynthWeek)
from .orders import generate_orders, load_hyderabad_branches
from .payouts import ZERO, build_line, build_statement, cancel_compensation, correct_refund_charged
from .terms import CANCEL_COMPENSATION_SHARE, COMMISSION_RATE, PLATFORMS, PLATFORM_FAULT_REASONS, q2

WRONG_RATE_BUMP = Decimal("0.05")


def generate_week(seed: int, week_start: date, n_discrepancies: int | None = None) -> SynthWeek:
    """Deterministic: same (seed, week_start, n_discrepancies) gives identical output.
    n_discrepancies=None picks 8-15 from the seed; 0 gives a clean week."""
    rng = random.Random(f"orders:{seed}:{week_start.isoformat()}")
    plant_rng = random.Random(f"plant:{seed}:{week_start.isoformat()}")
    week_end = week_start + timedelta(days=6)
    branches = load_hyderabad_branches()  # Dubai (UAE) has no Swiggy/Zomato: skipped
    orders = generate_orders(rng, week_start, branches)
    by_id = {o.order_id: o for o in orders}

    lines: dict[tuple[str, str], dict[str, PayoutLine]] = {(p, b): {} for p in PLATFORMS for b in branches}
    adjs: dict[tuple[str, str], list[Adjustment]] = {k: [] for k in lines}
    for o in orders:
        if o.platform not in PLATFORMS:
            continue
        k = (o.platform, o.branch_id)
        if o.status in (OrderStatus.DELIVERED, OrderStatus.REFUNDED):
            lines[k][o.order_id] = build_line(o)
        elif o.status is OrderStatus.CANCELLED_AFTER_PREP:
            adjs[k].append(Adjustment(kind="cancel_compensation", order_id=o.order_id,
                                      amount=cancel_compensation(o, CANCEL_COMPENSATION_SHARE),
                                      note=f"Cancellation compensation - order {o.order_id}"))
    for (platform, b), a in adjs.items():  # routine, legitimate ad-spend debit
        a.append(Adjustment(kind="ad_spend", order_id=None, amount=-q2(Decimal(rng.randint(80000, 250000)) / 100),
                            note="Promoted listing charges"))

    # ---- plant discrepancies ----
    pools: dict[K, list[Order]] = {k: [] for k in K}
    for o in orders:
        if o.platform not in PLATFORMS:
            continue
        if o.status is OrderStatus.DELIVERED:
            for kind in (K.WRONG_COMMISSION_RATE, K.MISSING_ORDER, K.DUPLICATE_DEDUCTION):
                pools[kind].append(o)
        elif o.status is OrderStatus.REFUNDED and o.refund_reason in PLATFORM_FAULT_REASONS:
            pools[K.PLATFORM_FAULT_REFUND_CHARGED].append(o)
        elif o.status is OrderStatus.CANCELLED_AFTER_PREP:
            pools[K.UNCOMPENSATED_CANCEL_AFTER_PREP].append(o)
    n = plant_rng.randint(8, 15) if n_discrepancies is None else n_discrepancies
    kinds = list(K)
    plan = (kinds + [plant_rng.choice(kinds) for _ in range(max(0, n - len(kinds)))])[:n]
    used: set[str] = set()
    found: list[Discrepancy] = []

    for kind in plan:
        pool = [o for o in pools[kind] if o.order_id not in used]
        if not pool:
            continue
        o = plant_rng.choice(pool)
        used.add(o.order_id)
        k = (o.platform, o.branch_id)
        clean = lines[k][o.order_id] if o.order_id in lines[k] else None
        if kind is K.WRONG_COMMISSION_RATE:
            rate = COMMISSION_RATE[o.platform] + WRONG_RATE_BUMP
            bad = build_line(o, rate=rate)
            lines[k][o.order_id] = bad
            found.append(_d(kind, o, clean.commission, bad.commission, bad.commission - clean.commission,
                            f"commission charged at {rate} instead of {COMMISSION_RATE[o.platform]}"))
        elif kind is K.PLATFORM_FAULT_REFUND_CHARGED:
            bad = build_line(o, refund_charged=o.refund_amount)
            lines[k][o.order_id] = bad
            found.append(_d(kind, o, ZERO, o.refund_amount, o.refund_amount,
                            f"refund ({o.refund_reason}) is platform fault but was charged to restaurant"))
        elif kind is K.MISSING_ORDER:
            del lines[k][o.order_id]
            found.append(_d(kind, o, clean.net, ZERO, clean.net, "delivered order absent from payout statement"))
        elif kind is K.DUPLICATE_DEDUCTION:
            adjs[k].append(Adjustment(kind="commission_deduction", order_id=o.order_id, amount=-clean.commission,
                                      note=f"Commission - order {o.order_id}"))
            found.append(_d(kind, o, clean.commission, clean.commission * 2, clean.commission,
                            "commission deducted a second time as an adjustment"))
        else:  # uncompensated cancel after prep
            comp = cancel_compensation(o, CANCEL_COMPENSATION_SHARE)
            adjs[k] = [a for a in adjs[k] if not (a.kind == "cancel_compensation" and a.order_id == o.order_id)]
            found.append(_d(kind, o, comp, ZERO, comp, "cancelled after prep, no compensation credited"))

    found.sort(key=lambda d: (d.kind.value, d.order_id))
    key = tuple(d.model_copy(update={"key_id": f"ak_{i:02d}"}) for i, d in enumerate(found, 1))
    payouts = tuple(
        build_statement(p, b, week_start, week_end, list(lines[(p, b)].values()), adjs[(p, b)])
        for p in PLATFORMS for b in branches
    )
    return SynthWeek(seed=seed, week_start=week_start, week_end=week_end, orders=tuple(orders),
                     payouts=payouts, answer_key=key)


def _d(kind, o: Order, expected: Decimal, actual: Decimal, loss: Decimal, note: str) -> Discrepancy:
    return Discrepancy(key_id="", kind=kind, platform=o.platform, branch_id=o.branch_id, order_id=o.order_id,
                       expected_amount=expected, actual_amount=actual, loss_inr=loss, note=note)
