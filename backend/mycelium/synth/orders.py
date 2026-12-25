"""Seeded order generator."""

from __future__ import annotations

import json
import random
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from .models import Order, OrderItem, OrderStatus
from .terms import GST_RATE, PLATFORM_FAULT_REASONS, RESTAURANT_FAULT_REASONS, q2

IST = timezone(timedelta(hours=5, minutes=30))
MENU = (
    ("Chicken Dum Biryani", Decimal("329"), 5),
    ("Mutton Dum Biryani", Decimal("449"), 3),
    ("Veg Dum Biryani", Decimal("279"), 2),
    ("Double Ka Meetha", Decimal("119"), 2),
    ("Mirchi Ka Salan", Decimal("79"), 2),
)
HOURS = (12, 13, 14, 19, 20, 21, 22)
HOUR_W = (3, 5, 3, 4, 7, 6, 2)
PLATFORM_W = {"swiggy": 38, "zomato": 34, "direct": 28}
AGG_STATUS = (("delivered", 93.0), ("cancelled", 2.5), ("cancelled_after_prep", 1.5), ("refunded", 3.0))
DIRECT_STATUS = (("delivered", 96.0), ("cancelled", 2.0), ("refunded", 2.0))
REFUND_REASONS = (("missing_item", 3), ("food_quality", 2), ("late_delivery", 3), ("rider_issue", 2))
assert {r for r, _ in REFUND_REASONS} == RESTAURANT_FAULT_REASONS | PLATFORM_FAULT_REASONS


def load_hyderabad_branches() -> list[str]:
    """Branch ids (without the 'branch:' prefix) of IN-residency branches in the seed company."""
    path = Path(__file__).resolve().parents[1] / "seed" / "company.json"
    parts = json.loads(path.read_text())["partitions"]
    return [p["id"].split(":", 1)[1] for p in parts if p["kind"] == "branch" and p["residency"] == "IN"]


def _pick(rng: random.Random, pairs):
    return rng.choices([p[0] for p in pairs], weights=[p[1] for p in pairs])[0]


def _make_order(rng: random.Random, branch: str, day: date, n: int) -> Order:
    platform = _pick(rng, PLATFORM_W.items())
    hour = rng.choices(HOURS, weights=HOUR_W)[0]
    ts = datetime(day.year, day.month, day.day, hour, rng.randrange(60), rng.randrange(60), tzinfo=IST)
    lines = []
    for item in rng.sample(MENU, rng.choices([1, 2, 3], weights=[4, 4, 2])[0]):
        lines.append(OrderItem(name=item[0], qty=rng.choices([1, 2, 3], weights=[6, 3, 1])[0], unit_price=item[1]))
    gross = sum((i.qty * i.unit_price for i in lines), Decimal("0"))
    disc_p = disc_r = Decimal("0")
    if platform != "direct" and rng.random() < 0.30:
        disc_p = q2(gross * Decimal(rng.randint(10, 20)) / 100)
    if rng.random() < 0.15:
        disc_r = q2(gross * Decimal(rng.randint(5, 10)) / 100)
    packaging = Decimal(rng.choice((10, 15, 20)))
    gst = q2((gross - disc_p - disc_r + packaging) * GST_RATE)
    status = OrderStatus(_pick(rng, DIRECT_STATUS if platform == "direct" else AGG_STATUS))
    reason, refund = None, Decimal("0")
    if status is OrderStatus.REFUNDED:
        reason, refund = _pick(rng, REFUND_REASONS), gross
    oid = f"{platform[:3].upper()}-{branch[4:7].upper()}-{day:%y%m%d}-{n:04d}"
    return Order(
        order_id=oid, branch_id=branch, platform=platform, ts=ts, items=tuple(lines), gross=gross,
        discount_platform=disc_p, discount_restaurant=disc_r, packaging=packaging, gst=gst,
        customer_total=gross - disc_p - disc_r + packaging + gst, status=status,
        refund_reason=reason, refund_amount=refund,
    )


def generate_orders(rng: random.Random, week_start: date, branches: list[str]) -> list[Order]:
    out: list[Order] = []
    for b in branches:
        for d in range(7):
            day = week_start + timedelta(days=d)
            lo, hi = (200, 400) if day.weekday() >= 4 else (150, 320)
            for n in range(1, rng.randint(lo, hi) + 1):
                out.append(_make_order(rng, b, day, n))
    out.sort(key=lambda o: (o.branch_id, o.ts, o.order_id))
    return out
