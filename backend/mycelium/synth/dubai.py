"""SYNTHETIC Q4 2026 (Oct–Dec) sales, refunds, purchase invoices and weekly GLOBAL aggregates for Dubai Karama.

Deterministic from ``seed``. All monetary values are in AED (exact Decimal arithmetic, serialized to 2 d.p.
strings in UAE-resident TABLE records; numeric floats in allowlisted GLOBAL aggregates).

Planted compliance issues (4 total, kept in ``DubaiQuarter.planted_issues`` — never written to Hivemind):
  1. Two purchase invoices missing a supplier TRN (making their input VAT non-recoverable).
  2. One standard-rated refund issued without a tax credit note (output VAT adjustment blocked).
  3. One weekly platform statement whose reported gross/VAT sales disagree with our recorded channel sales.

Memory layout emitted by ``to_memory_items(quarter, company_id)``:
  * ``kind="dubai_sales_batch"`` (13 weekly TABLE items, ``branch:dubai-karama``, ``Residency.UAE``)
  * ``kind="purchase_invoice"``  (TABLE items, ``branch:dubai-karama``, ``Residency.UAE``)
  * ``kind="aggregate"``         (13 weekly TABLE items, ``branch:dubai-karama``, ``Residency.GLOBAL``,
                                  validated with ``validate_global_aggregate`` — numeric-only, zero PII)
"""

from __future__ import annotations

import hashlib
import json
import random
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from ..contracts.common import Residency
from ..contracts.hivemind import AGGREGATE_KIND, MemoryItem, Modality, validate_global_aggregate
from ..domain.uae_vat import (
    CENT,
    CHANNELS,
    CURRENCY,
    DEFAULT_QUARTER,
    OUTLET_ID,
    PARTITION,
    PLATFORM_CHANNELS,
    PURCHASE_INVOICE_KIND,
    SALES_BATCH_KIND,
    VAT_RATE,
    q2,
    quarter_bounds,
)

D = Decimal
DUBAI_TZ = ZoneInfo("Asia/Dubai")

# Fictional UAE suppliers (name, 15-digit synthetic TRN, category, typical net range in AED).
SUPPLIERS: list[tuple[str, str, str, tuple[int, int]]] = [
    ("Al Quoz Heritage Meats LLC", "100234567800003", "meat", (2400, 3800)),
    ("Jebel Ali Basmati Trading", "100345678900003", "rice", (1600, 2600)),
    ("Al Aweer Fresh Produce Est", "100456789100003", "produce", (900, 1500)),
    ("Dubai Dairy & Ghee Co", "100567891200003", "dairy", (850, 1400)),
    ("Emirates Kitchen Gas & Utilities", "100678912300003", "utilities", (1100, 1700)),
    ("Al Karama Fresh Spice Traders", "100789123400003", "spices", (750, 1250)),
    ("Deira Eco Packaging LLC", "100891234500003", "packaging", (600, 1050)),
]

CHANNEL_WEIGHTS = (0.35, 0.25, 0.15, 0.25)  # talabat, deliveroo, careem, direct


def _week_windows(start: date, end: date) -> list[tuple[int, date, date]]:
    """Split a quarter into 13 consecutive weekly windows (week 13 absorbs the trailing day(s))."""
    windows: list[tuple[int, date, date]] = []
    cur = start
    for idx in range(1, 14):
        w_end = end if idx == 13 else min(end, cur + timedelta(days=6))
        windows.append((idx, cur, w_end))
        cur = w_end + timedelta(days=1)
    return windows


def _mem_id(source_ref: str) -> str:
    return "mem_" + hashlib.sha1(source_ref.encode()).hexdigest()[:20]


@dataclass
class DubaiSaleLine:
    order_id: str
    date: str
    channel: str
    tax_treatment: str  # "standard" | "zero_rated" | "exempt"
    description: str
    net_aed: str
    vat_rate: str
    vat_aed: str
    gross_aed: str


@dataclass
class DubaiRefund:
    refund_id: str
    order_id: str
    date: str
    channel: str
    tax_treatment: str
    net_aed: str
    vat_aed: str
    gross_aed: str
    credit_note_id: str | None
    reason: str


@dataclass
class PlatformStatementSummary:
    statement_id: str
    channel: str
    period_start: str
    period_end: str
    reported_order_count: int
    reported_net_aed: str
    reported_vat_aed: str
    reported_gross_aed: str


@dataclass
class DubaiSalesBatch:
    batch_id: str
    outlet_id: str
    quarter: str
    week_index: int
    period_start: str
    period_end: str
    currency: str
    orders: list[DubaiSaleLine] = field(default_factory=list)
    refunds: list[DubaiRefund] = field(default_factory=list)
    platform_statements: list[PlatformStatementSummary] = field(default_factory=list)
    waste_kg: float = 0.0
    avg_rating: float = 4.6


@dataclass
class PurchaseInvoice:
    invoice_id: str
    outlet_id: str
    quarter: str
    date: str
    supplier_name: str
    supplier_trn: str | None
    category: str
    currency: str
    net_aed: str
    vat_rate: str
    vat_aed: str
    gross_aed: str
    description: str


@dataclass
class PlantedIssue:
    issue_type: str  # "missing_supplier_trn" | "refund_missing_credit_note" | "platform_statement_mismatch"
    ref_id: str
    description: str
    vat_impact_aed: str


@dataclass
class DubaiQuarter:
    seed: int
    quarter: str
    outlet_id: str
    sales_batches: list[DubaiSalesBatch]
    purchase_invoices: list[PurchaseInvoice]
    planted_issues: list[PlantedIssue]


def _make_sale(order_id: str, day: date, channel: str, treatment: str, description: str, net: Decimal) -> DubaiSaleLine:
    net = q2(net)
    rate = VAT_RATE if treatment == "standard" else D("0.00")
    vat = q2(net * rate)
    gross = q2(net + vat)
    return DubaiSaleLine(
        order_id=order_id,
        date=day.isoformat(),
        channel=channel,
        tax_treatment=treatment,
        description=description,
        net_aed=str(net),
        vat_rate=str(rate),
        vat_aed=str(vat),
        gross_aed=str(gross),
    )


def generate_dubai_quarter(seed: int = 2026, quarter: str = DEFAULT_QUARTER) -> DubaiQuarter:
    """Generate one seeded synthetic quarter of Dubai Karama activity with 4 planted compliance issues."""
    start, end = quarter_bounds(quarter)
    rng = random.Random(f"{seed}:dubai:{quarter}")
    windows = _week_windows(start, end)

    sales_batches: list[DubaiSalesBatch] = []
    purchase_invoices: list[PurchaseInvoice] = []
    planted_issues: list[PlantedIssue] = []

    order_seq = 0
    refund_seq = 0
    cn_seq = 0
    inv_seq = 0

    # Weeks where we include special tax-treatment lines and refunds.
    zero_rated_weeks = {2, 6, 10, 12}
    exempt_weeks = {4, 11}
    normal_refund_weeks = {2, 4, 7, 10, 12}
    planted_no_cn_week = 5
    planted_mismatch_week = 9

    for w_idx, w_start, w_end in windows:
        span = (w_end - w_start).days + 1
        batch_id = f"dxb_batch_{quarter.lower().replace('-', '_')}_w{w_idx:02d}"
        orders: list[DubaiSaleLine] = []
        refunds: list[DubaiRefund] = []

        # Guarantee every channel appears at least once every week, plus ~36-44 total standard orders/week.
        n_orders = rng.randint(36, 44)
        chosen_channels = list(CHANNELS) + rng.choices(CHANNELS, weights=CHANNEL_WEIGHTS, k=n_orders - len(CHANNELS))
        rng.shuffle(chosen_channels)

        for ch in chosen_channels:
            order_seq += 1
            day = w_start + timedelta(days=rng.randrange(span))
            # Standard-rated 5% VAT dine-in / delivery biryani orders (AED 45 - 195 net).
            net = D(str(round(rng.uniform(45.0, 195.0), 2)))
            orders.append(_make_sale(
                order_id=f"DXB-ORD-{order_seq:05d}",
                day=day,
                channel=ch,
                treatment="standard",
                description=f"{ch.title()} biryani & kebab order",
                net=net,
            ))

        # A few zero-rated supplies (e.g. export catering dispatched outside UAE GCC zone).
        if w_idx in zero_rated_weeks:
            order_seq += 1
            day = w_start + timedelta(days=min(2, span - 1))
            net = D(str(round(rng.uniform(420.0, 780.0), 2)))
            orders.append(_make_sale(
                order_id=f"DXB-ORD-{order_seq:05d}",
                day=day,
                channel="direct",
                treatment="zero_rated",
                description="Export catering supply (zero-rated 0% VAT)",
                net=net,
            ))

        # A few exempt lines (e.g. residential staff accommodation sub-lease recovery).
        if w_idx in exempt_weeks:
            order_seq += 1
            day = w_start + timedelta(days=min(4, span - 1))
            net = D("650.00") if w_idx == 4 else D("700.00")
            orders.append(_make_sale(
                order_id=f"DXB-ORD-{order_seq:05d}",
                day=day,
                channel="direct",
                treatment="exempt",
                description="Residential staff housing sub-lease recovery (exempt)",
                net=net,
            ))

        orders.sort(key=lambda o: (o.date, o.order_id))

        # Normal refund with valid credit note.
        if w_idx in normal_refund_weeks:
            candidate = next(o for o in orders if o.tax_treatment == "standard" and o.channel in PLATFORM_CHANNELS)
            refund_seq += 1
            cn_seq += 1
            refunds.append(DubaiRefund(
                refund_id=f"DXB-REF-{refund_seq:04d}",
                order_id=candidate.order_id,
                date=candidate.date,
                channel=candidate.channel,
                tax_treatment="standard",
                net_aed=candidate.net_aed,
                vat_aed=candidate.vat_aed,
                gross_aed=candidate.gross_aed,
                credit_note_id=f"CN-DXB-{quarter[:4]}-{cn_seq:04d}",
                reason="order_quality_issue",
            ))

        # Planted issue: refund WITHOUT a tax credit note (Week 5, talabat).
        if w_idx == planted_no_cn_week:
            candidate = next(o for o in orders if o.tax_treatment == "standard" and o.channel == "talabat")
            refund_seq += 1
            ref_id = f"DXB-REF-{refund_seq:04d}"
            refunds.append(DubaiRefund(
                refund_id=ref_id,
                order_id=candidate.order_id,
                date=candidate.date,
                channel="talabat",
                tax_treatment="standard",
                net_aed=candidate.net_aed,
                vat_aed=candidate.vat_aed,
                gross_aed=candidate.gross_aed,
                credit_note_id=None,
                reason="missing_item_refund_uncredited",
            ))
            planted_issues.append(PlantedIssue(
                issue_type="refund_missing_credit_note",
                ref_id=ref_id,
                description=f"Refund {ref_id} on {candidate.order_id} (talabat) has no tax credit note",
                vat_impact_aed=candidate.vat_aed,
            ))

        # Platform weekly settlement summaries (talabat, deliveroo, careem).
        statements: list[PlatformStatementSummary] = []
        for ch in PLATFORM_CHANNELS:
            ch_orders = [o for o in orders if o.channel == ch]
            rec_net = q2(sum((D(o.net_aed) for o in ch_orders), D("0.00")))
            rec_vat = q2(sum((D(o.vat_aed) for o in ch_orders), D("0.00")))
            rec_gross = q2(sum((D(o.gross_aed) for o in ch_orders), D("0.00")))
            rep_count = len(ch_orders)
            rep_net, rep_vat, rep_gross = rec_net, rec_vat, rec_gross
            stmt_id = f"STMT-{ch.upper()}-{quarter.replace('-', '')}-W{w_idx:02d}"

            # Planted issue: Deliveroo statement reports AED 400 net / AED 20 VAT more than our recorded sales.
            if w_idx == planted_mismatch_week and ch == "deliveroo":
                delta_net = D("400.00")
                delta_vat = q2(delta_net * VAT_RATE)  # 20.00
                delta_gross = q2(delta_net + delta_vat)  # 420.00
                rep_count += 3
                rep_net = q2(rec_net + delta_net)
                rep_vat = q2(rec_vat + delta_vat)
                rep_gross = q2(rec_gross + delta_gross)
                planted_issues.append(PlantedIssue(
                    issue_type="platform_statement_mismatch",
                    ref_id=stmt_id,
                    description=(f"Deliveroo statement {stmt_id} reports AED {rep_gross} gross vs "
                                 f"AED {rec_gross} recorded (+AED {delta_gross}, VAT +AED {delta_vat})"),
                    vat_impact_aed=str(delta_vat),
                ))

            statements.append(PlatformStatementSummary(
                statement_id=stmt_id,
                channel=ch,
                period_start=w_start.isoformat(),
                period_end=w_end.isoformat(),
                reported_order_count=rep_count,
                reported_net_aed=str(rep_net),
                reported_vat_aed=str(rep_vat),
                reported_gross_aed=str(rep_gross),
            ))

        waste_kg = round(rng.uniform(11.0, 22.0), 1)
        avg_rating = round(rng.uniform(4.4, 4.9), 2)
        sales_batches.append(DubaiSalesBatch(
            batch_id=batch_id,
            outlet_id=OUTLET_ID,
            quarter=quarter,
            week_index=w_idx,
            period_start=w_start.isoformat(),
            period_end=w_end.isoformat(),
            currency=CURRENCY,
            orders=orders,
            refunds=refunds,
            platform_statements=statements,
            waste_kg=waste_kg,
            avg_rating=avg_rating,
        ))

        # Two supplier purchase invoices per week (26 total across the quarter).
        picked = rng.sample(SUPPLIERS, 2)
        # Ensure deterministic planted missing-TRN invoices in Week 3 (spices) and Week 8 (packaging).
        if w_idx == 3:
            picked = [SUPPLIERS[0], SUPPLIERS[5]]  # Al Karama Fresh Spice Traders -> missing TRN
        elif w_idx == 8:
            picked = [SUPPLIERS[1], SUPPLIERS[6]]  # Deira Eco Packaging LLC -> missing TRN

        for sup_name, sup_trn, cat, (lo, hi) in picked:
            inv_seq += 1
            inv_id = f"DXB-PINV-{quarter[:4]}-{inv_seq:04d}"
            inv_day = w_start + timedelta(days=rng.randrange(span))
            net = q2(D(str(round(rng.uniform(lo, hi), 2))))
            vat = q2(net * VAT_RATE)
            gross = q2(net + vat)

            missing_trn = (w_idx == 3 and cat == "spices") or (w_idx == 8 and cat == "packaging")
            effective_trn = None if missing_trn else sup_trn
            if missing_trn:
                planted_issues.append(PlantedIssue(
                    issue_type="missing_supplier_trn",
                    ref_id=inv_id,
                    description=f"Purchase invoice {inv_id} from {sup_name} is missing a supplier TRN",
                    vat_impact_aed=str(vat),
                ))

            purchase_invoices.append(PurchaseInvoice(
                invoice_id=inv_id,
                outlet_id=OUTLET_ID,
                quarter=quarter,
                date=inv_day.isoformat(),
                supplier_name=sup_name,
                supplier_trn=effective_trn,
                category=cat,
                currency=CURRENCY,
                net_aed=str(net),
                vat_rate=str(VAT_RATE),
                vat_aed=str(vat),
                gross_aed=str(gross),
                description=f"Weekly {cat} supply — {sup_name}",
            ))

    purchase_invoices.sort(key=lambda i: (i.date, i.invoice_id))
    return DubaiQuarter(
        seed=seed,
        quarter=quarter,
        outlet_id=OUTLET_ID,
        sales_batches=sales_batches,
        purchase_invoices=purchase_invoices,
        planted_issues=planted_issues,
    )


def _batch_aggregate_row(batch: DubaiSalesBatch) -> dict:
    """Allowlisted numeric-only weekly aggregate for GLOBAL visibility (no PII, no raw invoices)."""
    gross_sales = sum((D(o.net_aed) for o in batch.orders), D("0.00"))
    refunds_net = sum((D(r.net_aed) for r in batch.refunds), D("0.00"))
    net_revenue = q2(gross_sales - refunds_net)
    return {
        "period_start": batch.period_start,
        "period_end": batch.period_end,
        "outlet_id": batch.outlet_id,
        "revenue": float(net_revenue),
        "order_count": len(batch.orders),
        "waste": float(batch.waste_kg),
        "avg_rating": float(batch.avg_rating),
        "currency": batch.currency,
    }


def to_memory_items(quarter: DubaiQuarter, company_id: str) -> list[MemoryItem]:
    """Convert a synthetic Dubai quarter into Hivemind MemoryItems (never includes planted_issues).

    Writes:
      * ``dubai_sales_batch`` (one per week, partition ``branch:dubai-karama``, ``Residency.UAE``)
      * ``purchase_invoice``  (one per invoice, partition ``branch:dubai-karama``, ``Residency.UAE``)
      * ``aggregate``         (one per week, partition ``branch:dubai-karama``, ``Residency.GLOBAL``)
    """
    items: list[MemoryItem] = []

    for batch in quarter.sales_batches:
        end_dt = datetime.combine(date.fromisoformat(batch.period_end), time(23, 59, 59), tzinfo=DUBAI_TZ)
        sales_ref = f"synthetic:dubai_sales_batch/{batch.batch_id}"
        items.append(MemoryItem(
            id=_mem_id(sales_ref),
            company_id=company_id,
            partition_id=PARTITION,
            residency=Residency.UAE,
            modality=Modality.TABLE,
            kind=SALES_BATCH_KIND,
            content=json.dumps(asdict(batch), sort_keys=True),
            metadata={
                "outlet_id": batch.outlet_id,
                "quarter": batch.quarter,
                "week_index": batch.week_index,
                "period_start": batch.period_start,
                "period_end": batch.period_end,
                "order_count": len(batch.orders),
                "currency": batch.currency,
            },
            source_ref=sales_ref,
            created_at=end_dt,
            synthetic=True,
        ))

        agg_ref = f"synthetic:dubai_aggregate/{batch.batch_id}"
        agg_row = _batch_aggregate_row(batch)
        agg_item = MemoryItem(
            id=_mem_id(agg_ref),
            company_id=company_id,
            partition_id=PARTITION,
            residency=Residency.GLOBAL,
            modality=Modality.TABLE,
            kind=AGGREGATE_KIND,
            content=json.dumps(agg_row, sort_keys=True),
            metadata={
                "outlet_id": batch.outlet_id,
                "quarter": batch.quarter,
                "period_start": batch.period_start,
                "period_end": batch.period_end,
                "currency": batch.currency,
            },
            source_ref=agg_ref,
            created_at=end_dt,
            synthetic=True,
        )
        validate_global_aggregate(agg_item)
        items.append(agg_item)

    for inv in quarter.purchase_invoices:
        inv_ref = f"synthetic:purchase_invoice/{inv.invoice_id}"
        inv_dt = datetime.combine(date.fromisoformat(inv.date), time(10, 0), tzinfo=DUBAI_TZ)
        items.append(MemoryItem(
            id=_mem_id(inv_ref),
            company_id=company_id,
            partition_id=PARTITION,
            residency=Residency.UAE,
            modality=Modality.TABLE,
            kind=PURCHASE_INVOICE_KIND,
            content=json.dumps(asdict(inv), sort_keys=True),
            metadata={
                "outlet_id": inv.outlet_id,
                "quarter": inv.quarter,
                "invoice_id": inv.invoice_id,
                "supplier_name": inv.supplier_name,
                "has_trn": bool(inv.supplier_trn),
                "currency": inv.currency,
            },
            source_ref=inv_ref,
            created_at=inv_dt,
            synthetic=True,
        ))

    return items
