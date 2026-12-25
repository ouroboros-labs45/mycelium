"""UAE VAT domain constants and helpers shared by the Dubai synthetic feed and DubaiCompliance cell.

Public UAE FTA VAT rules (5% standard rate, 15-digit TRN format, quarter date bounds, AED rounding) and
shared Hivemind memory kind names. Nothing synthetic or answer-key related lives here.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

D = Decimal
CENT = D("0.01")
VAT_RATE = D("0.05")
MISMATCH_TOLERANCE = D("0.01")

OUTLET_ID = "dubai-karama"
PARTITION = f"branch:{OUTLET_ID}"
CURRENCY = "AED"
CHANNELS = ("talabat", "deliveroo", "careem", "direct")
PLATFORM_CHANNELS = ("talabat", "deliveroo", "careem")

SALES_BATCH_KIND = "dubai_sales_batch"
PURCHASE_INVOICE_KIND = "purchase_invoice"
DEFAULT_QUARTER = "2026-Q4"

UAE_TRN_RE = re.compile(r"^\d{15}$")

DEMO_DISCLAIMER = (
    "SIMPLIFIED DEMO — Approximate UAE FTA VAT 201 return for demonstration only; "
    "not tax or legal advice. Review and submit via a licensed UAE accountant."
)


def q2(x: Decimal) -> Decimal:
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


def is_valid_uae_trn(trn: str | None) -> bool:
    """UAE Tax Registration Number (TRN) is a 15-digit numeric string."""
    return bool(trn and UAE_TRN_RE.match(trn.strip()))


def quarter_bounds(quarter: str) -> tuple[date, date]:
    """Parse ``YYYY-Q[1-4]`` into inclusive ``(start_date, end_date)``."""
    parts = quarter.split("-Q")
    if len(parts) != 2 or not parts[0].isdigit() or parts[1] not in ("1", "2", "3", "4"):
        raise ValueError(f"invalid quarter {quarter!r}; expected YYYY-Q1..Q4")
    year, q = int(parts[0]), int(parts[1])
    start_month = 3 * (q - 1) + 1
    start = date(year, start_month, 1)
    if q == 4:
        end = date(year, 12, 31)
    else:
        end = date(year, start_month + 3, 1) - timedelta(days=1)
    return start, end
