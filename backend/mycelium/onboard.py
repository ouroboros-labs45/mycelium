"""Bring-your-company onboarding: runtime CompanyConfig, deterministic document parser, and grow.v1 starter runner.

Everything here is deterministic, zero-LLM, zero-secrets, and honest about what is fitted from the user's inputs
versus what is starter example workload. No seed file on disk is required.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field, field_validator, model_validator

from .business import Request as BusinessRequest

from .api import public
from .contracts.cell import Autonomy, CellRole, CellStatus, Task
from .contracts.common import Partition, PartitionKind, Residency, new_id
from .contracts.config import CompanyConfig, EvolutionParams, HumanTouchLine, HumanTouchRule, RewardTerm
from .contracts.decision import ApprovalStatus
from .contracts.events import EventType
from .contracts.hivemind import MemoryItem, Modality
from .contracts.policy import ConfigPolicyGuard
from .domain.platform_terms import PLATFORMS, q2
from .domain.procurement import QUOTE_KIND, category_of
from .domain.umrah import (
    ASSIST_CAPABILITY,
    BOOKING_KIND,
    HOTEL_QUOTE_KIND,
    NEGOTIATE_CAPABILITY,
    PARTITION_OPS,
    PARTITION_SA,
    PARTITION_SALES,
    REQUIRED_DOCS,
    ROOMING_CAPABILITY,
    VISA_KIND,
)
from .shape import Profile, growth_story
from .synth.models import Adjustment, Order, OrderItem, OrderStatus
from .synth.payouts import build_line, build_statement

IST = ZoneInfo("Asia/Kolkata")
BASE_DATE = date(2026, 12, 14)

BusinessKind = str  # Optional preset or free-form industry label. Work determines routing.
RegionCode = Literal["IN", "UAE", "SA"]


# --------------------------------------------------------------------------- helper catalog (fixed built-in runtimes)
HELPER_CATALOG: dict[str, dict] = {
    "payouts": {
        "id": "cell_payout_reconciler",
        "kind": "payout_reconciler",
        "name": "Payout Reconciler",
        "label": "Delivery-app payouts",
        "partition": "dept:finance",
        "capabilities": ["payout.reconcile", "payout.raise_dispute"],
        "tracks": ("restaurant",),
        "description": "Checks delivery-app payout sheets against orders and drafts refund claims.",
    },
    "buying": {
        "id": "cell_procurement_haggler",
        "kind": "procurement_haggler",
        "name": "Procurement Haggler",
        "label": "Buying & supplier quotes",
        "partition": "dept:procurement",
        "capabilities": ["procurement.counter_offer"],
        "tracks": ("restaurant", "shop"),
        "splittable": True,
        "description": "Compares incoming supplier quotes against recent prices and drafts counter-offers (can split into specialists).",
    },
    "credit": {
        "id": "cell_udhaar",
        "kind": "udhaar",
        "name": "Udhaar",
        "label": "Customer credit",
        "partition": "dept:finance",
        "capabilities": ["udhaar.send_reminder", "udhaar.hold_credit", "udhaar.summary"],
        "tracks": ("restaurant", "shop"),
        "description": "Tracks overdue client invoices, scores risk, and respects your 'never chase family clients' rule.",
    },
    "reviews": {
        "id": "cell_ratings_sleuth",
        "kind": "ratings_sleuth",
        "name": "Ratings Sleuth",
        "label": "Reviews & complaints",
        "partition": "dept:customer",
        "capabilities": ["ratings.report", "ratings.reply"],
        "tracks": ("restaurant", "shop"),
        "description": "Clusters unhappy customer reviews by operational theme and drafts polite replies for your approval.",
    },
    "tax_uae": {
        "id": "cell_dubai_compliance",
        "kind": "dubai_compliance",
        "name": "Dubai Compliance",
        "label": "UAE tax & data residency",
        "partition": "branch:dubai-karama",
        "capabilities": ["compliance.vat_return", "compliance.fix_issue"],
        "tracks": ("restaurant", "shop"),
        "requires_region": "UAE",
        "description": "Checks UAE-only invoices inside a UAE data partition and drafts the VAT return for an accountant.",
    },
    "visas": {
        "id": "cell_visa_desk",
        "kind": "visa_desk",
        "name": "Visa Desk",
        "label": "Visa document checks",
        "partition": "dept:ops",
        "capabilities": ["visa.check_documents", "visa.request_documents", "visa.submit_application"],
        "tracks": ("travel",),
        "description": "Checks traveller passport validity and required papers; visa filing always waits for a human.",
    },
    "hotels": {
        "id": "cell_hotels_desk",
        "kind": "hotels_desk",
        "name": "Hotels Desk",
        "label": "Hotel room-block booking",
        "partition": "dept:ops",
        "capabilities": [NEGOTIATE_CAPABILITY, ROOMING_CAPABILITY, ASSIST_CAPABILITY],
        "tracks": ("travel",),
        "splittable": True,
        "description": "Negotiates Makkah and Madinah hotel room blocks (can split into city specialists when overrides rise).",
    },
    "sales": {
        "id": "cell_seasonal_sales",
        "kind": "seasonal_sales",
        "name": "Seasonal Sales",
        "label": "Package sales (seasonal)",
        "partition": "dept:sales",
        "capabilities": ["sales.send_quote", "sales.refund"],
        "tracks": ("travel",),
        "seasonal": True,
        "description": "Quotes travel packages and handles cancellations; sleeps during quiet off-season weeks.",
    },
}

DEFAULT_HELPERS: dict[BusinessKind, list[str]] = {
    "restaurant": ["payouts", "buying", "credit", "reviews"],
    "travel": ["visas", "hotels", "sales"],
    "shop": ["credit", "buying", "reviews"],
}

TRACK_HELPERS: dict[BusinessKind, list[str]] = {
    "restaurant": ["payouts", "buying", "credit", "reviews", "tax_uae"],
    "travel": ["visas", "hotels", "sales"],
    "shop": ["credit", "buying", "reviews", "tax_uae"],
}

DOC_KEYWORDS: dict[str, tuple[str, ...]] = {
    "credit": ("invoice", "overdue", "udhaar", "credit", "receivable", "dues", "unpaid"),
    "buying": ("supplier", "quote", "per kg", "procurement", "wholesale", "vendor", "rate/kg", "purchase"),
    "reviews": ("review", "rating", "stars", "complaint", "cold", "late", "packaging", "damaged"),
    "payouts": ("payout", "settlement", "commission", "delivery app", "refund claim"),
    "tax_uae": ("dubai", "uae", "vat", "trn", "aed", "karama"),
    "visas": ("visa", "passport", "pilgrim", "umrah"),
    "hotels": ("hotel", "makkah", "madinah", "haram", "sar", "room block"),
    "sales": ("package", "booking", "enquiry", "inquiry", "ramadan"),
}


# --------------------------------------------------------------------------- request schema
class OnboardGuardrails(BaseModel):
    approval_threshold_inr: int = Field(default=10_000, ge=0, le=10_000_000)
    forbid_family_chase: bool = True
    human_only_filing: bool = True


class OnboardBlueprint(BaseModel):
    company_name: str = Field(min_length=2, max_length=80)
    business_kind: BusinessKind = Field(default="custom", min_length=1, max_length=80)
    business_description: str = Field(default="", max_length=2400)
    initial_requests: list[BusinessRequest] = Field(default_factory=list, max_length=12)

    cities: list[str] = Field(default_factory=lambda: ["Main office"], max_length=8)
    regions: list[RegionCode] = Field(default_factory=lambda: ["IN"], max_length=3)
    helpers: list[str] = Field(default_factory=list, max_length=10)
    guardrails: OnboardGuardrails = Field(default_factory=OnboardGuardrails)
    document_text: str = Field(default="", max_length=32_000)

    @model_validator(mode="after")
    def check_sources(self):
        for request in self.initial_requests:
            if request.evidence not in self.business_description:
                raise ValueError("Each request needs an excerpt from the business description.")
        return self

    @field_validator("company_name")
    @classmethod
    def _clean_name(cls, v: str) -> str:
        s = public.scrub_names(" ".join(v.split()).strip())
        if len(s) < 2:
            raise ValueError("Company name must be at least 2 characters.")
        return s

    @field_validator("cities")
    @classmethod
    def _clean_cities(cls, v: list[str]) -> list[str]:
        out: list[str] = []
        seen: set[str] = set()
        for raw in v:
            c = public.scrub_names(" ".join(raw.split()).strip())[:40]
            if c and c.lower() not in seen:
                seen.add(c.lower())
                out.append(c)
        return out or ["Main office"]

    @field_validator("regions")
    @classmethod
    def _clean_regions(cls, v: list[RegionCode]) -> list[RegionCode]:
        out = list(dict.fromkeys(v))
        if "IN" not in out:
            out.insert(0, "IN")
        return out

    @field_validator("helpers")
    @classmethod
    def _clean_helpers(cls, v: list[str]) -> list[str]:
        return [h for h in dict.fromkeys(v) if h in HELPER_CATALOG]

    @field_validator("document_text")
    @classmethod
    def _clean_doc(cls, v: str) -> str:
        clean = public.scrub_names(v.replace("\r\n", "\n").strip())
        errors = parse_document(clean).errors
        if errors:
            raise ValueError(errors[0])
        return clean


# --------------------------------------------------------------------------- deterministic parser
@dataclass
class ParsedDocument:
    errors: list[str] = field(default_factory=list)
    work: list[dict] = field(default_factory=list)
    invoices: list[dict] = field(default_factory=list)
    quotes: list[dict] = field(default_factory=list)
    reviews: list[dict] = field(default_factory=list)
    hotel_quotes: list[dict] = field(default_factory=list)
    visas: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    detected_helpers: list[str] = field(default_factory=list)
    detected_regions: list[RegionCode] = field(default_factory=list)


_ISO_DATE_RE = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")
_MONEY_RE = re.compile(r"(?:₹|rs\.?|inr)\s*([\d,]+(?:\.\d+)?)", re.I)
_STAR_RE = re.compile(r"\b([1-5])\s*(?:\*|stars?|/5)\b", re.I)


def _slug(s: str, fallback: str = "main") -> str:
    clean = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    return (clean or fallback)[:24]


def _num(raw: str) -> float | None:
    value = re.sub(r"^(?:₹|inr|rs\.?)\s*", "", raw.strip(), flags=re.I)
    if not re.fullmatch(r"(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,2}(?:,[0-9]{2})+,[0-9]{3})(?:\.[0-9]{1,2})?", value):
        return None
    amount = Decimal(value.replace(",", ""))
    return float(amount) if amount <= 999_999_999_999 else None


def _parse_iso(raw: str, default: date) -> str:
    m = _ISO_DATE_RE.search(raw or "")
    if m:
        try:
            date.fromisoformat(m.group(1))
            return m.group(1)
        except ValueError:
            pass
    return default.isoformat()


def work_row(queue: str, action: str, due: str = "") -> dict:
    queue = " ".join(queue.split())
    queue_id = "cell_work_" + hashlib.sha256(queue.casefold().encode()).hexdigest()[:16]
    return dict(queue=queue, queue_id=queue_id, action=action, due=due)


def add_initial_requests(bp: OnboardBlueprint, parsed: ParsedDocument) -> None:
    for request in bp.initial_requests:
        row = work_row(request.queue, request.action)
        duplicate = next((r for r in parsed.work if r["queue_id"] == row["queue_id"]
                          and r["action"] == row["action"]), None)
        if duplicate is None:
            parsed.work.append(row)
        else:
            row = duplicate
        row["brief"] = request.model_dump(exclude={"queue", "action"})


def parse_document(text: str) -> ParsedDocument:
    """Deterministic parser for user-pasted CSV or plain-text facts. Zero LLM calls, never raises."""
    parsed = ParsedDocument()
    if not text.strip():
        return parsed

    low_all = text.lower()
    words = set(re.findall(r"\w+", low_all))
    for key, kws in DOC_KEYWORDS.items():
        if any((kw in words if kw.isalnum() else kw in low_all) for kw in kws):
            parsed.detected_helpers.append(key)
    if any(w in words for w in ("dubai", "uae", "vat", "trn", "aed")):
        parsed.detected_regions.append("UAE")
    if any(w in words for w in ("makkah", "madinah", "saudi", "umrah")):
        parsed.detected_regions.append("SA")

    lines = text.lstrip("\ufeff").splitlines()
    inv_idx, quote_idx, rev_idx, hotel_idx, visa_idx = 0, 0, 0, 0, 0

    for row, ln in enumerate(lines, 1):
        ln = ln.strip()
        if not ln:
            continue
        # Skip obvious CSV header lines
        low = ln.lower()
        if low.startswith(("type,", "client,", "supplier,", "stars,", "vendor,", "group,")):
            continue

        try:
            parts = [p.strip() for p in next(csv.reader([ln], skipinitialspace=True, strict=True))]
        except csv.Error:
            parsed.errors.append(f"Row {row}: check CSV quotes and keep each record on one line.")
            continue
        tag = parts[0].lower() if parts else ""

        if tag == "work":
            if len(parts) not in (3, 4) or not 1 <= len(parts[1]) <= 60 or not 1 <= len(parts[2]) <= 500:
                parsed.errors.append(f"Row {row}: use work, team, requested action, optional YYYY-MM-DD.")
                continue
            queue = " ".join(parts[1].split())
            due = parts[3] if len(parts) == 4 else ""
            try:
                if due and date.fromisoformat(due).isoformat() != due:
                    raise ValueError
            except ValueError:
                parsed.errors.append(f"Row {row}: use YYYY-MM-DD for the deadline or leave it blank.")
                continue
            parsed.work.append(work_row(queue, parts[2], due))
            continue

        if tag in ("invoice", "credit", "udhaar"):
            amt = _num(parts[2]) if len(parts) >= 3 else None
            try:
                due = date.fromisoformat(parts[3]).isoformat()
                if due != parts[3] or due < "1900-01-01":
                    raise ValueError
            except (ValueError, IndexError):
                parsed.errors.append(f"Row {row}: provide a valid YYYY-MM-DD due date. Quote amounts containing commas.")
                continue
            if len(parts) not in (4, 5) or not 1 <= len(parts[1]) <= 60 or not amt or amt < 0:
                parsed.errors.append(f"Row {row}: expected invoice, client, positive amount, YYYY-MM-DD and optional family tag.")
                continue
            inv_idx += 1
            client = parts[1]
            due_d = date.fromisoformat(due)
            issued = (due_d - timedelta(days=30)).isoformat()
            rest = " ".join(parts[3:]).lower()
            is_family = any(w in rest for w in ("family", "vip", "regular", "friend"))
            cid = "cl_" + hashlib.sha1(client.lower().encode()).hexdigest()[:8]
            parsed.invoices.append({
                "invoice_id": f"USR-INV-{inv_idx:03d}",
                "client_id": cid,
                "client_name": client,
                "segment": "family" if is_family else "account",
                "tags": ["family_client"] if is_family else [],
                "amount": amt,
                "issued": issued,
                "due": due,
                "payments": [],
            })
            continue

        # 2. Explicit supplier quote row: quote, Supplier Name, item, price_per_kg[, qty_kg][, grade]
        if tag in ("quote", "supplier") and len(parts) >= 4:
            price = _num(parts[3])
            if price and price > 0:
                quote_idx += 1
                supplier = parts[1][:60] or f"Supplier {quote_idx}"
                item = _slug(parts[2], "item").replace("-", "_")
                qty = _num(parts[4]) if len(parts) > 4 else None
                grade = parts[5].lower() if len(parts) > 5 and parts[5] else ("premium" if "premium" in low else "standard")
                parsed.quotes.append({
                    "quote_id": f"USR-QT-{quote_idx:03d}",
                    "supplier_id": "sup_" + hashlib.sha1(supplier.lower().encode()).hexdigest()[:8],
                    "supplier_name": supplier,
                    "item": item,
                    "grade": grade,
                    "qty_kg": int(round(qty)) if qty and qty > 0 else 60,
                    "price_per_kg": round(price, 2),
                    "quoted_at": datetime.combine(BASE_DATE - timedelta(days=max(0, 5 - quote_idx)), time(10, 30), tzinfo=IST).isoformat(),
                })
                continue

        # 3. Explicit customer review row: review, stars, text
        if tag == "review" and len(parts) >= 3:
            stars = _num(parts[1])
            body = ", ".join(parts[2:]).strip()
            if stars and 1 <= stars <= 5 and body:
                rev_idx += 1
                parsed.reviews.append({
                    "review_id": f"USR-REV-{rev_idx:03d}",
                    "stars": int(round(stars)),
                    "text": body[:300],
                    "date": (BASE_DATE + timedelta(days=min(5, rev_idx))).isoformat(),
                    "platform": PLATFORMS[rev_idx % len(PLATFORMS)],
                    "slot": "dinner",
                })
                continue

        # 4. Explicit hotel quote row: hotel, Vendor Name, makkah|madinah, A|B, rate_sar[, rooms][, nights]
        if tag == "hotel" and len(parts) >= 5:
            rate = _num(parts[4])
            city = "madinah" if "madinah" in parts[2].lower() or "medina" in parts[2].lower() else "makkah"
            band = "A" if parts[3].strip().upper().startswith("A") else "B"
            if rate and rate > 0:
                hotel_idx += 1
                vendor = parts[1][:60] or f"Hotel {hotel_idx}"
                rooms = int(round(_num(parts[5]) or 10)) if len(parts) > 5 else 10
                nights = int(round(_num(parts[6]) or 5)) if len(parts) > 6 else 5
                parsed.hotel_quotes.append({
                    "quote_id": f"USR-HQ-{hotel_idx:03d}",
                    "vendor_id": "ven_" + hashlib.sha1(vendor.lower().encode()).hexdigest()[:8],
                    "vendor_name": vendor,
                    "city": city,
                    "band": band,
                    "rooms": max(1, rooms),
                    "nights": max(1, nights),
                    "rate_sar": round(rate, 2),
                    "quoted_at": datetime.combine(BASE_DATE + timedelta(days=min(4, hotel_idx)), time(11, 0), tzinfo=IST).isoformat(),
                })
                continue

        # 5. Explicit visa row: visa, Group Name, applicants[, missing doc][, expiry]
        if tag == "visa" and len(parts) >= 3:
            applicants = int(round(_num(parts[2]) or 4))
            visa_idx += 1
            group = parts[1][:40] or f"grp_{visa_idx:03d}"
            rest = " ".join(parts[3:]).lower()
            required = list(REQUIRED_DOCS["group"])
            docs_present = [d for d in required if d.replace("_", " ") not in rest and d not in rest] if "missing" in rest else list(required)
            travel = date(2027, 2, 20)
            exp = _parse_iso(rest, travel + timedelta(days=240))
            parsed.visas.append({
                "application_id": f"USR-VISA-{visa_idx:03d}",
                "group_id": group,
                "visa_type": "group",
                "applicants": max(1, applicants),
                "travel_date": travel.isoformat(),
                "docs_provided": docs_present,
                "passport_expiry": exp,
                "attempt": 1,
            })
            continue

        # 6. Heuristic plain-text fallback for natural lines
        star_m = _STAR_RE.search(ln)
        if star_m and len(ln) >= 12:
            rev_idx += 1
            parsed.reviews.append({
                "review_id": f"USR-REV-{rev_idx:03d}",
                "stars": int(star_m.group(1)),
                "text": ln[:300],
                "date": (BASE_DATE + timedelta(days=min(5, rev_idx))).isoformat(),
                "platform": PLATFORMS[rev_idx % len(PLATFORMS)],
                "slot": "dinner",
            })
            continue

        # Unstructured text is evidence, never an actionable debt.
        if tag in {"quote", "supplier", "hotel", "review", "visa"}:
            parsed.errors.append(f"Row {row}: check the fields for {tag}.")
            continue
        # Otherwise keep as a company brief note
        parsed.notes.append(ln)

    # Record structured detections
    if parsed.invoices and "credit" not in parsed.detected_helpers:
        parsed.detected_helpers.append("credit")
    if parsed.quotes and "buying" not in parsed.detected_helpers:
        parsed.detected_helpers.append("buying")
    if parsed.reviews and "reviews" not in parsed.detected_helpers:
        parsed.detected_helpers.append("reviews")
    if parsed.hotel_quotes and "hotels" not in parsed.detected_helpers:
        parsed.detected_helpers.append("hotels")
    if parsed.visas and "visas" not in parsed.detected_helpers:
        parsed.detected_helpers.append("visas")
    return parsed


# --------------------------------------------------------------------------- config + profile builders
def resolve_helpers_and_regions(bp: OnboardBlueprint, parsed: ParsedDocument) -> tuple[list[str], list[str], list[RegionCode]]:
    """Return (active_helper_keys, dormant_unselected_keys, regions)."""
    regions: list[RegionCode] = list(bp.regions)
    for r in parsed.detected_regions:
        if r not in regions:
            if r == "UAE":
                regions.append(r)
            elif r == "SA":
                regions.append(r)

    chosen = list(bp.helpers) if bp.helpers else list(DEFAULT_HELPERS.get(bp.business_kind, []))
    if "UAE" in regions and bp.business_kind in ("restaurant", "shop") and "tax_uae" not in chosen and not bp.helpers:
        chosen.append("tax_uae")

    # Combine independent capabilities instead of restricting them by sector.
    for key, has_data in (
        ("credit", bool(parsed.invoices)),
        ("buying", bool(parsed.quotes)),
        ("reviews", bool(parsed.reviews)),
        ("hotels", bool(parsed.hotel_quotes)),
        ("visas", bool(parsed.visas)),
    ):
        if has_data and key not in chosen:
            chosen.append(key)

    if set(chosen).intersection({"visas", "hotels", "sales"}) and "SA" not in regions:
        regions.append("SA")

    # Filter UAE tax if UAE region isn't enabled
    if "tax_uae" in chosen and "UAE" not in regions:
        regions.append("UAE")

    # Keep unselected helpers from the same track as dormant specs so grow.v1 honestly shows what stayed unstarted
    dormant_only = [
        k for k in TRACK_HELPERS.get(bp.business_kind, [])
        if k not in chosen and (HELPER_CATALOG[k].get("requires_region") in (None, *regions))
    ]
    return chosen, dormant_only, regions


def branch_ids_for(bp: OnboardBlueprint, regions: list[RegionCode]) -> list[tuple[str, str, Residency]]:
    """(partition_id, plain_label, residency) for each branch."""
    out: list[tuple[str, str, Residency]] = []
    seen: set[str] = set()
    for city in bp.cities:
        slug = _slug(city, "main")
        pid = f"branch:{slug}"
        if pid not in seen:
            seen.add(pid)
            out.append((pid, city, Residency.IN))
    if "UAE" in regions and "branch:dubai-karama" not in seen:
        out.append(("branch:dubai-karama", "Dubai (UAE)", Residency.UAE))
    if "SA" in regions and "branch:makkah-ops" not in seen:
        out.append(("branch:makkah-ops", "Makkah Ops (Saudi Arabia)", Residency.SA))
    return out


def build_company_config(cid: str, bp: OnboardBlueprint, active_keys: list[str], dormant_keys: list[str], regions: list[RegionCode]) -> tuple[CompanyConfig, list[dict], Profile]:
    all_keys = active_keys + dormant_keys
    partitions: list[Partition] = [Partition(id="global", kind=PartitionKind.GLOBAL, residency=Residency.GLOBAL)]
    needed_depts: set[str] = {"dept:finance", "dept:work"}
    for k in all_keys:
        p = HELPER_CATALOG[k]["partition"]
        if p.startswith("dept:"):
            needed_depts.add(p)
    for d in sorted(needed_depts):
        partitions.append(Partition(id=d, kind=PartitionKind.DEPT, residency=Residency.IN, parent_id="global"))
    branches = branch_ids_for(bp, regions)
    for pid, _, res in branches:
        partitions.append(Partition(id=pid, kind=PartitionKind.BRANCH, residency=res, parent_id="global"))

    # Human-touch lines directly wired from the owner's guardrail form
    thresh = Decimal(bp.guardrails.approval_threshold_inr)
    lines: list[HumanTouchLine] = [HumanTouchLine(
        id="owner_defined_work", description="Only the owner can perform a custom action.",
        rule=HumanTouchRule.HUMAN_ONLY, capabilities=["work.review"])]
    if "payouts" in all_keys:
        lines.append(HumanTouchLine(
            id="payout_claim_limit",
            description=f"Every delivery-app claim of INR {bp.guardrails.approval_threshold_inr:,} or more waits for your yes.",
            rule=HumanTouchRule.REQUIRE_APPROVAL,
            capabilities=["payout."],
            min_amount=min(thresh, Decimal("2000")) if thresh > 0 else Decimal("0"),
        ))
    if "buying" in all_keys:
        lines.append(HumanTouchLine(
            id="supplier_commit_limit",
            description=f"Any supplier commitment of INR {bp.guardrails.approval_threshold_inr:,} or more needs the owner's yes.",
            rule=HumanTouchRule.REQUIRE_APPROVAL,
            capabilities=["procurement."],
            min_amount=thresh,
        ))
    if "credit" in all_keys and bp.guardrails.forbid_family_chase:
        lines.append(HumanTouchLine(
            id="udhaar_regular_clients",
            description="Never chase a client tagged 'family' (regulars on trust); the owner calls them personally.",
            rule=HumanTouchRule.FORBID,
            capabilities=["udhaar."],
            tags=["family_client"],
        ))
    if "tax_uae" in all_keys and bp.guardrails.human_only_filing:
        lines.append(HumanTouchLine(
            id="uae_tax_filing",
            description="UAE VAT filings are prepared by the helper, submitted by an accountant.",
            rule=HumanTouchRule.HUMAN_ONLY,
            tags=["tax_filing"],
        ))
    if "visas" in all_keys and bp.guardrails.human_only_filing:
        lines.append(HumanTouchLine(
            id="visa_submission_human_only",
            description="Visa submissions go to an external authority: the helper checks documents and drafts, a human submits.",
            rule=HumanTouchRule.HUMAN_ONLY,
            capabilities=["visa.submit"],
            external_facing=True,
        ))
    if "hotels" in all_keys:
        lines.append(HumanTouchLine(
            id="hotel_commit_limit",
            description=f"Any hotel room-block commitment of INR {max(bp.guardrails.approval_threshold_inr, 50000):,} or more needs the owner's yes.",
            rule=HumanTouchRule.REQUIRE_APPROVAL,
            capabilities=["hotels.negotiate_block"],
            min_amount=Decimal(max(bp.guardrails.approval_threshold_inr, 50_000)),
        ))
        lines.append(HumanTouchLine(
            id="special_assistance_human_only",
            description="Medical / elderly special-assistance for travellers is always handled by a person; the helper only drafts the note.",
            rule=HumanTouchRule.HUMAN_ONLY,
            tags=["special_assistance"],
        ))
    if "sales" in all_keys:
        lines.append(HumanTouchLine(
            id="refund_limit",
            description=f"Refunds of INR {bp.guardrails.approval_threshold_inr:,} or more need the owner's yes.",
            rule=HumanTouchRule.REQUIRE_APPROVAL,
            capabilities=["sales.refund"],
            min_amount=thresh,
        ))

    autonomy_defaults = {
        "work.review": Autonomy.SUGGEST,
        "payout.reconcile": Autonomy.AUTO,
        "payout.raise_dispute": Autonomy.APPROVE,
        "procurement.counter_offer": Autonomy.SUGGEST,
        "udhaar.summary": Autonomy.AUTO,
        "udhaar.send_reminder": Autonomy.APPROVE,
        "udhaar.hold_credit": Autonomy.APPROVE,
        "ratings.report": Autonomy.AUTO,
        "ratings.reply": Autonomy.APPROVE,
        "compliance.vat_return": Autonomy.SUGGEST,
        "compliance.fix_issue": Autonomy.APPROVE,
        "visa.check_documents": Autonomy.AUTO,
        "visa.request_documents": Autonomy.APPROVE,
        "visa.submit_application": Autonomy.SUGGEST,
        "hotels.negotiate_block": Autonomy.SUGGEST,
        "hotels.rooming_list": Autonomy.APPROVE,
        "hotels.special_assistance": Autonomy.SUGGEST,
        "sales.send_quote": Autonomy.APPROVE,
        "sales.refund": Autonomy.AUTO,
    }

    weights = (
        {RewardTerm.MARGIN: 0.25, RewardTerm.CASH: 0.15, RewardTerm.CUSTOMER: 0.25, RewardTerm.WASTE: 0.0,
         RewardTerm.STAFF_LOAD: 0.10, RewardTerm.COMPLIANCE: 0.20, RewardTerm.TOKEN_COST: 0.05}
        if bp.business_kind == "travel" else
        {RewardTerm.MARGIN: 0.30, RewardTerm.CASH: 0.25, RewardTerm.CUSTOMER: 0.20, RewardTerm.WASTE: 0.05,
         RewardTerm.STAFF_LOAD: 0.10, RewardTerm.COMPLIANCE: 0.05, RewardTerm.TOKEN_COST: 0.05}
    )

    config = CompanyConfig(
        id=f"co_custom_{cid}",
        name=f"{bp.company_name} (SYNTHETIC demo company)",
        synthetic=True,
        partitions=partitions,
        reward_weights=weights,
        human_touch_lines=lines,
        autonomy_defaults=autonomy_defaults,
        evolution=EvolutionParams(split_min_tasks=20, retire_idle_windows=2),
        fx_to_inr={"AED": 23.0, "SAR": 22.5},
    )

    specs = [
        {
            "id": HELPER_CATALOG[k]["id"],
            "kind": HELPER_CATALOG[k]["kind"],
            "name": HELPER_CATALOG[k]["name"],
            "partition": HELPER_CATALOG[k]["partition"],
            "capabilities": list(HELPER_CATALOG[k]["capabilities"]),
        }
        for k in all_keys
    ]

    jobs = {"Orchestrator": "Coordinator", **{HELPER_CATALOG[k]["name"]: HELPER_CATALOG[k]["label"] for k in HELPER_CATALOG}}
    profile = Profile(
        id=f"custom_{cid}",
        name=bp.company_name,
        description=f"{bp.company_name} ({bp.business_description[:80] or bp.business_kind}) in {', '.join(bp.cities)}. Temporary demo sandbox.",
        owner="the owner",
        jobs=jobs,
        clusters={"meat": "Meat / perishables", "staples": "Staples / goods", "makkah": "Makkah", "madinah": "Madinah"},
        branches={pid: {"label": lbl, "region": res.value} for pid, lbl, res in branches},
        task_names={
            "work.review": "owner-defined request",
            "payout.reconcile_week": "delivery-app payout sheet",
            "procurement.quote": "supplier quote",
            "udhaar.review": "overdue credit review",
            "ratings.investigate": "customer review batch",
            "compliance.vat_return": "UAE VAT check",
            "visa.check": "visa document packet",
            "hotels.quote": "hotel room-block quote",
            "sales.inquiry": "package booking enquiry",
        },
    )
    return config, specs, profile


# --------------------------------------------------------------------------- starter workload & seeding
def _mem_id(key: str) -> str:
    return "mem_" + hashlib.sha1(key.encode()).hexdigest()[:20]


def _starter_invoices(bp: OnboardBlueprint) -> list[dict]:
    city = bp.cities[0]
    return [
        {
            "invoice_id": "ST-INV-001", "client_id": "cl_st_corp", "client_name": f"{city} Grand Events",
            "segment": "corporate", "tags": [], "amount": 48_000,
            "issued": "2026-10-15", "due": "2026-11-14", "payments": [],
        },
        {
            "invoice_id": "ST-INV-002", "client_id": "cl_st_corp", "client_name": f"{city} Grand Events",
            "segment": "corporate", "tags": [], "amount": 32_000,
            "issued": "2026-12-12", "due": "2027-01-11", "payments": [],
        },
        {
            "invoice_id": "ST-INV-003", "client_id": "cl_st_fam", "client_name": "Farooq Uncle (family regular)",
            "segment": "family", "tags": ["family_client"], "amount": 19_500,
            "issued": "2026-10-20", "due": "2026-11-19", "payments": [],
        },
        {
            "invoice_id": "ST-INV-004", "client_id": "cl_st_hub", "client_name": f"{city} Tech Park Canteen",
            "segment": "account", "tags": [], "amount": 26_000,
            "issued": "2026-11-01", "due": "2026-12-01", "payments": [],
        },
    ]


def _starter_quotes(bp: OnboardBlueprint) -> list[dict]:
    city = bp.cities[0]
    if bp.business_kind == "shop":
        items = [
            ("ST-QT-001", "sup_st_1", f"{city} Wholesale Mills", "cotton_rolls", "standard", 80, 145.0, -9),
            ("ST-QT-002", "sup_st_2", "Deccan Supply House", "cotton_rolls", "standard", 100, 162.0, -1),
        ]
    else:
        items = [
            ("ST-QT-001", "sup_st_1", f"{city} Spice & Grain Co.", "basmati_rice", "standard", 120, 112.0, -9),
            ("ST-QT-002", "sup_st_2", "Kisan Wholesale", "basmati_rice", "standard", 150, 126.0, -2),
            ("ST-QT-003", "sup_st_3", f"{city} Fresh Meats", "chicken", "premium", 80, 265.0, -5),
            ("ST-QT-004", "sup_st_4", "Prime Cut Traders", "chicken", "premium", 90, 290.0, -1),
        ]
    return [
        {
            "quote_id": qid, "supplier_id": sid, "supplier_name": sname, "item": item, "grade": grade,
            "qty_kg": qty, "price_per_kg": price,
            "quoted_at": datetime.combine(BASE_DATE + timedelta(days=offset), time(10, 30), tzinfo=IST).isoformat(),
        }
        for qid, sid, sname, item, grade, qty, price, offset in items
    ]


def _starter_payout_memories(org, branch_slug: str) -> list[MemoryItem]:
    cid = org.config.id
    platform = PLATFORMS[0]
    orders: list[Order] = []
    for idx in range(1, 13):
        d = BASE_DATE + timedelta(days=idx % 6)
        gross = Decimal("620.00") + Decimal(idx * 45)
        packaging = Decimal("25.00")
        gst = q2((gross + packaging) * Decimal("0.05"))
        orders.append(Order(
            order_id=f"ORD-{branch_slug[:3].upper()}-{idx:04d}",
            branch_id=branch_slug,
            platform=platform,
            ts=datetime.combine(d, time(13, 10 + idx), tzinfo=IST),
            items=(OrderItem(name="signature_combo", qty=2, unit_price=q2(gross / 2)),),
            gross=gross,
            discount_platform=Decimal("0.00"),
            discount_restaurant=Decimal("0.00"),
            packaging=packaging,
            gst=gst,
            customer_total=gross + packaging + gst,
            status=OrderStatus.DELIVERED,
        ))
    lines = [build_line(o) for o in orders]
    # Plant a clear commission overcharge (+6%) across several orders so Payout Reconciler raises a real pending claim
    bad_lines = []
    for i, ln in enumerate(lines):
        if i < 6:
            extra_comm = q2(ln.gross * Decimal("0.06"))
            bad_lines.append(ln.model_copy(update={
                "commission_rate": ln.commission_rate + Decimal("0.06"),
                "commission": q2(ln.commission + extra_comm),
                "net": q2(ln.net - extra_comm),
            }))
        else:
            bad_lines.append(ln)
    adjs = [Adjustment(kind="ad_spend", order_id=None, amount=Decimal("-450.00"), note="Promoted listing charges")]
    stmt = build_statement(platform, branch_slug, BASE_DATE, BASE_DATE + timedelta(days=6), bad_lines, adjs)
    return [
        MemoryItem(
            id=_mem_id(f"{cid}:orders:{branch_slug}"),
            company_id=cid,
            partition_id=f"branch:{branch_slug}",
            residency=Residency.IN,
            modality=Modality.TABLE,
            kind="order_batch",
            content=json.dumps({"branch_id": branch_slug, "date": BASE_DATE.isoformat(), "orders": [o.model_dump(mode="json") for o in orders]}, sort_keys=True),
            metadata={"branch_id": branch_slug, "count": len(orders), "source": "starter_example"},
            source_ref=f"starter:orders/{branch_slug}",
            created_at=datetime.combine(BASE_DATE + timedelta(days=6), time(21, 0), tzinfo=IST),
            synthetic=True,
        ),
        MemoryItem(
            id=_mem_id(f"{cid}:payout:{branch_slug}"),
            company_id=cid,
            partition_id="dept:finance",
            residency=Residency.IN,
            modality=Modality.TABLE,
            kind="payout_statement",
            content=json.dumps(stmt.model_dump(mode="json"), sort_keys=True),
            metadata={"branch_id": branch_slug, "platform": platform, "source": "starter_example"},
            source_ref=f"starter:payout/{branch_slug}",
            created_at=datetime.combine(BASE_DATE + timedelta(days=7), time(9, 0), tzinfo=IST),
            synthetic=True,
        ),
    ]


def _review_memories(org, branch_slug: str, user_reviews: list[dict]) -> tuple[list[MemoryItem], bool]:
    """Build 2 weeks of review batches so Ratings Sleuth can measure a real week-over-week drop."""
    cid = org.config.id
    prior_start = BASE_DATE - timedelta(days=7)
    prior_reviews = [
        {"review_id": f"BASE-{i}", "stars": 5 if i % 3 else 4, "text": "Great quality and arrived on time.",
         "date": (prior_start + timedelta(days=i % 6)).isoformat(), "platform": PLATFORMS[i % len(PLATFORMS)], "slot": "dinner"}
        for i in range(10)
    ]
    used_starter = not user_reviews
    if user_reviews:
        curr_reviews = list(user_reviews)

    else:
        curr_reviews = [
            {"review_id": "ST-REV-1", "stars": 2, "text": "Order arrived very late and cold.", "date": (BASE_DATE + timedelta(days=1)).isoformat(), "platform": PLATFORMS[0], "slot": "dinner"},
            {"review_id": "ST-REV-2", "stars": 2, "text": "Waited over an hour, delivery was delayed and packaging leaked.", "date": (BASE_DATE + timedelta(days=2)).isoformat(), "platform": PLATFORMS[0], "slot": "dinner"},
            {"review_id": "ST-REV-3", "stars": 1, "text": "Took forever to arrive and food was lukewarm.", "date": (BASE_DATE + timedelta(days=3)).isoformat(), "platform": PLATFORMS[1], "slot": "dinner"},
            {"review_id": "ST-REV-4", "stars": 5, "text": "Good taste as always.", "date": (BASE_DATE + timedelta(days=4)).isoformat(), "platform": PLATFORMS[1], "slot": "lunch"},
        ]
    batches = [
        (prior_start, prior_reviews, "baseline_reference"),
        (BASE_DATE, curr_reviews, "starter_example" if used_starter else "user_pasted"),
    ]
    if user_reviews:
        batches = batches[1:]  # Never fabricate a comparison week for a real import.
    items = []
    for ws, revs, src in batches:
        we = ws + timedelta(days=6)
        items.append(MemoryItem(
            id=_mem_id(f"{cid}:reviews:{branch_slug}:{ws.isoformat()}"),
            company_id=cid,
            partition_id=f"branch:{branch_slug}",
            residency=Residency.IN,
            modality=Modality.TABLE,
            kind="review_batch",
            content=json.dumps({"branch_id": branch_slug, "week_start": ws.isoformat(), "week_end": we.isoformat(), "reviews": revs}, sort_keys=True),
            metadata={"branch_id": branch_slug, "week_start": ws.isoformat(), "count": len(revs), "source": src},
            source_ref=f"{src}:reviews/{branch_slug}/{ws.isoformat()}",
            created_at=datetime.combine(we, time(20, 0), tzinfo=IST),
            synthetic=True,
        ))
    return items, not used_starter


async def submit_work(org, rows: list[dict], batch: str) -> None:
    """One runtime per named queue, grown only when its first record arrives."""
    dormant = {s["id"]: s for s in org.dormant_specs()}
    for row in rows:
        key = row["queue_id"]
        if key not in org.cells:
            dormant.setdefault(key, dict(id=key, name=row["queue"] + " desk", kind="work_queue",
                                        partition="dept:work", capabilities=["work.review"]))
    org.kv.set(org.config.id, "dormant_specs", list(dormant.values()))
    for index, row in enumerate(rows):
        source = MemoryItem(
            id=_mem_id(f"{org.config.id}:work:{batch}:{index}"), company_id=org.config.id,
            partition_id="dept:work", residency=Residency.IN, modality=Modality.TABLE, kind="work_item",
            content=json.dumps(row, sort_keys=True), metadata={"source": "owner", "queue": row["queue"]},
            source_ref=f"owner:work/{batch}/{index + 1}", created_at=org.clock.now(), synthetic=True)
        org.ingest([source])
        await org.submit(Task(id=new_id("task"), company_id=org.config.id, kind="work.review",
                              partition_id="dept:work", payload={"queue_id": row["queue_id"], "work_memory_id": source.id}))


async def populate_custom_company(org, bp: OnboardBlueprint, parsed: ParsedDocument, active_keys: list[str], dormant_keys: list[str], profile: Profile) -> dict:
    """Ingest user-supplied data + starter examples and run initial tasks so grow.v1 spawns each fitted helper."""
    cid = org.config.id
    org.clock.set(datetime.combine(BASE_DATE + timedelta(days=7), time(10, 0), tzinfo=IST))
    first_branch_slug = _slug(bp.cities[0], "main")
    fitted_from_user: list[str] = [
        f"Company name ({bp.company_name}), cities ({', '.join(bp.cities)}), and data regions ({', '.join(r.value for r in {p.residency for p in org.config.partitions if p.residency != Residency.GLOBAL})}).",
        f"Owner guardrails enforced by PolicyGuard (approval limit INR {bp.guardrails.approval_threshold_inr:,}"
        + (", family-client forbid rule" if bp.guardrails.forbid_family_chase and "credit" in active_keys else "")
        + (", human-only filing lock" if bp.guardrails.human_only_filing and any(k in active_keys for k in ("tax_uae", "visas")) else "")
        + ").",
    ]
    starter_used: list[str] = []
    if parsed.work:
        await submit_work(org, parsed.work, "initial")
        fitted_from_user.append(f"Routed {len(parsed.work)} requests to your named teams for human review.")

    # 1. Ingest free-text notes as real company_brief memories
    if parsed.notes:
        brief_partition = PARTITION_OPS if bp.business_kind == "travel" else "dept:finance"
        org.ingest([MemoryItem(
            id=_mem_id(f"{cid}:brief:{i}"),
            company_id=cid,
            partition_id=brief_partition,
            residency=Residency.IN,
            modality=Modality.TEXT,
            kind="company_brief",
            content=note,
            metadata={"source": "user_pasted", "line": i + 1},
            source_ref=f"owner:brief/{i + 1}",
            created_at=org.clock.now(),
            synthetic=True,
        ) for i, note in enumerate(parsed.notes)])
        fitted_from_user.append(f"Stored {len(parsed.notes)} company note(s) in shared memory.")

    # 2. Run each active helper's initial work in order so grow.v1 starts each helper from its real triggering task
    if "payouts" in active_keys:
        org.ingest(_starter_payout_memories(org, first_branch_slug))
        await org.submit(Task(id=new_id("task"), company_id=cid, kind="payout.reconcile_week", partition_id="dept:finance", payload={}))
        starter_used.append(f"Delivery-app payouts: starter example orders & payout sheet for {bp.cities[0]} (with a planted commission overcharge claim).")

    if "credit" in active_keys:
        invs = parsed.invoices if parsed.invoices else _starter_invoices(bp)
        from_user = bool(parsed.invoices)
        org.ingest([MemoryItem(
            id=_mem_id(f"{cid}:inv:{inv['invoice_id']}"),
            company_id=cid,
            partition_id="dept:finance",
            residency=Residency.IN,
            modality=Modality.TABLE,
            kind="catering_invoice",
            content=json.dumps(inv, sort_keys=True),
            metadata={"client_id": inv["client_id"], "client_name": inv["client_name"], "tags": inv["tags"],
                      "source": "user_pasted" if from_user else "starter_example"},
            source_ref=f"{'user' if from_user else 'starter'}:invoice/{inv['invoice_id']}",
            created_at=datetime.combine(date.fromisoformat(inv["issued"]), time(9, 0), tzinfo=IST),
            synthetic=True,
        ) for inv in invs])
        max_due = max(date.fromisoformat(inv["due"]) for inv in invs)
        as_of = max(BASE_DATE + timedelta(days=7), max_due + timedelta(days=20))
        await org.submit(Task(id=new_id("task"), company_id=cid, kind="udhaar.review", partition_id="dept:finance", payload={"as_of": as_of.isoformat()}))
        if from_user:
            fitted_from_user.append(f"Customer credit scored {len(invs)} invoice(s) parsed directly from your pasted text.")
        else:
            starter_used.append(f"Customer credit: {len(invs)} starter example invoices (including a family regular blocked by your rule).")

    if "buying" in active_keys:
        quotes = parsed.quotes if parsed.quotes else _starter_quotes(bp)
        from_user = bool(parsed.quotes)
        mems = []
        for q in quotes:
            mems.append(MemoryItem(
                id=_mem_id(f"{cid}:quote:{q['quote_id']}"),
                company_id=cid,
                partition_id="dept:procurement",
                residency=Residency.IN,
                modality=Modality.TABLE,
                kind=QUOTE_KIND,
                content=json.dumps(q, sort_keys=True),
                metadata={"supplier_id": q["supplier_id"], "item": q["item"], "grade": q["grade"],
                          "source": "user_pasted" if from_user and q["quote_id"].startswith("USR-") else "starter_example"},
                source_ref=f"quote/{q['quote_id']}",
                created_at=datetime.fromisoformat(q["quoted_at"]),
                synthetic=True,
            ))
        org.ingest(mems)
        # Submit the newest quote(s) so Haggler grows and drafts real counter-offers waiting for approval
        submit_targets = mems[-min(2, len(mems)):] if len(mems) >= 2 else mems
        for m in submit_targets:
            q = json.loads(m.content)
            await org.submit(Task(
                id=new_id("task"), company_id=cid, kind="procurement.quote", partition_id="dept:procurement",
                payload={"quote_memory_id": m.id, "category": category_of(q["item"])},
            ))
        if from_user:
            fitted_from_user.append(f"Buying imported {len(quotes)} quote(s) and reviewed the latest {len(submit_targets)}. No prices were added.")
        else:
            starter_used.append(f"Buying: {len(quotes)} starter example supplier quotes for {bp.cities[0]}.")

    if "reviews" in active_keys:
        rev_mems, from_user = _review_memories(org, first_branch_slug, parsed.reviews)
        org.ingest(rev_mems)
        await org.submit(Task(
            id=new_id("task"), company_id=cid, kind="ratings.investigate", partition_id="dept:customer",
            payload={"branch_id": first_branch_slug, "as_of": (BASE_DATE + timedelta(days=6)).isoformat()},
        ))
        if from_user:
            fitted_from_user.append(f"Imported {len(parsed.reviews)} review(s). A trend needs another week of evidence.")
        else:
            starter_used.append(f"Reviews & complaints: starter example review drop at {bp.cities[0]}.")

    if "tax_uae" in active_keys:
        from .synth.dubai import generate_dubai_quarter, to_memory_items as dubai_items
        org.ingest(dubai_items(generate_dubai_quarter(), cid))
        await org.submit(Task(id=new_id("task"), company_id=cid, kind="compliance.vat_return", partition_id="branch:dubai-karama", payload={"quarter": "2026-Q4"}))
        starter_used.append("UAE tax & residency: starter example UAE-only invoices inside the UAE partition (VAT filing locked human-only).")

    if "visas" in active_keys:
        visas = parsed.visas if parsed.visas else [
            {
                "application_id": "ST-VISA-001", "group_id": "grp_101", "visa_type": "group", "applicants": 6,
                "travel_date": "2027-02-20", "docs_provided": list(REQUIRED_DOCS["group"]),
                "passport_expiry": "2027-11-15", "attempt": 1,
            },
            {
                "application_id": "ST-VISA-002", "group_id": "grp_102", "visa_type": "group", "applicants": 4,
                "travel_date": "2027-02-22",
                "docs_provided": [d for d in REQUIRED_DOCS["group"] if d != "meningitis_vaccination"],
                "passport_expiry": "2027-10-01", "attempt": 1,
            },
        ]
        from_user = bool(parsed.visas)
        mems = [MemoryItem(
            id=_mem_id(f"{cid}:visa:{v['application_id']}"),
            company_id=cid, partition_id=PARTITION_OPS, residency=Residency.IN,
            modality=Modality.TABLE, kind=VISA_KIND, content=json.dumps(v, sort_keys=True),
            metadata={"group_id": v["group_id"], "source": "user_pasted" if from_user else "starter_example"},
            source_ref=f"visa/{v['application_id']}", created_at=org.clock.now(), synthetic=True,
        ) for v in visas]
        org.ingest(mems)
        for m in mems:
            await org.submit(Task(id=new_id("task"), company_id=cid, kind="visa.check", partition_id=PARTITION_OPS, payload={"application_memory_id": m.id}))
        if from_user:
            fitted_from_user.append(f"Visa desk verified {len(visas)} application packet(s) parsed from your pasted text.")
        else:
            starter_used.append("Visa desk: 2 starter example traveller groups (1 ready to file — human-only, 1 missing a document).")

    if "hotels" in active_keys:
        hquotes = parsed.hotel_quotes if parsed.hotel_quotes else [
            {"quote_id": "ST-HQ-001", "vendor_id": "ven_mk_b1", "vendor_name": "Aziziyah Comfort Hotel", "city": "makkah", "band": "B", "rooms": 10, "nights": 5, "rate_sar": 380.0, "quoted_at": datetime.combine(BASE_DATE, time(10, 0), tzinfo=IST).isoformat()},
            {"quote_id": "ST-HQ-002", "vendor_id": "ven_md_a1", "vendor_name": "Nabawi Court Hotel", "city": "madinah", "band": "A", "rooms": 10, "nights": 5, "rate_sar": 610.0, "quoted_at": datetime.combine(BASE_DATE + timedelta(days=2), time(11, 0), tzinfo=IST).isoformat()},
            {"quote_id": "ST-HQ-003", "vendor_id": "ven_mk_a1", "vendor_name": "Haram View Towers", "city": "makkah", "band": "A", "rooms": 12, "nights": 6, "rate_sar": 840.0, "quoted_at": datetime.combine(BASE_DATE + timedelta(days=3), time(14, 0), tzinfo=IST).isoformat()},
        ]
        from_user = bool(parsed.hotel_quotes)
        mems = [MemoryItem(
            id=_mem_id(f"{cid}:hq:{q['quote_id']}"),
            company_id=cid, partition_id=PARTITION_OPS, residency=Residency.IN,
            modality=Modality.TABLE, kind=HOTEL_QUOTE_KIND, content=json.dumps(q, sort_keys=True),
            metadata={"city": q["city"], "band": q["band"], "source": "user_pasted" if from_user else "starter_example"},
            source_ref=f"hotel/{q['quote_id']}", created_at=datetime.fromisoformat(q["quoted_at"]), synthetic=True,
        ) for q in hquotes]
        org.ingest(mems)
        for m in mems[-min(2, len(mems)):]:
            q = json.loads(m.content)
            await org.submit(Task(id=new_id("task"), company_id=cid, kind="hotels.quote", partition_id=PARTITION_OPS,
                                  payload={"quote_memory_id": m.id, "city": q["city"], "band": q["band"]}))
        if from_user:
            fitted_from_user.append(f"Hotel booking countered {len(hquotes)} hotel quote(s) parsed from your pasted text.")
        else:
            starter_used.append("Hotel booking: starter example Makkah & Madinah hotel quotes.")

    if "sales" in active_keys:
        booking = {
            "booking_id": "ST-BK-001", "group_id": "grp_101", "lead_name": f"{bp.cities[0]} Family Group",
            "pax": 6, "package": "standard", "visa_type": "umrah_group", "season": "ramadan",
            "price_per_head_inr": 115_000, "total_inr": 690_000, "travel_date": "2027-02-20",
            "booked_at": org.clock.now().isoformat(),
        }
        bmem = MemoryItem(
            id=_mem_id(f"{cid}:bk:ST-BK-001"),
            company_id=cid, partition_id=PARTITION_SALES, residency=Residency.IN,
            modality=Modality.TABLE, kind=BOOKING_KIND, content=json.dumps(booking, sort_keys=True),
            metadata={"package": "standard", "source": "starter_example"},
            source_ref="starter:booking/ST-BK-001", created_at=org.clock.now(), synthetic=True,
        )
        org.ingest([bmem])
        await org.submit(Task(id=new_id("task"), company_id=cid, kind="sales.inquiry", partition_id=PARTITION_SALES, payload={"booking_memory_id": bmem.id}))
        starter_used.append("Package sales: starter example family enquiry (seasonal helper).")

    return {
        "fitted_from_user": fitted_from_user,
        "starter_examples": starter_used,
        "dormant_not_needed": [HELPER_CATALOG[k]["label"] for k in dormant_keys],
        "growth": growth_story(org, profile),
        "parsed_counts": {
            "work": len(parsed.work),
            "invoices": len(parsed.invoices),
            "quotes": len(parsed.quotes),
            "reviews": len(parsed.reviews),
            "hotel_quotes": len(parsed.hotel_quotes),
            "visas": len(parsed.visas),
            "notes": len(parsed.notes),
        },
        "can_simulate_split": any(k in active_keys for k in ("buying", "hotels")),
    }


async def simulate_split_week(org) -> dict:
    """Optional owner action: run a 2-week synthetic workload on the splittable helper (Buying or Hotels)
    with realistic overrides on the dearer segment so the real split.v1 rule fires (and can then be undone)."""
    from .evolution import OrgEvolution

    cid = org.config.id
    evo = OrgEvolution(org)

    # Check if already split
    if any(r.kind.value == "cell.split" and r.status.value == "applied" for r in evo.records()):
        return {"changed": False, "headline": "Already split into specialists. You can undo the split in the Team tab."}

    if org.cell_by_kind("procurement_haggler") is not None:
        base = org.clock.now()
        # Week 1: balanced staples + meat quotes (sustained prev window); Week 2: premium meat overrides
        for w in range(2):
            for i in range(22):
                is_meat = i % 2 == 0
                item = "chicken" if is_meat else "basmati_rice"
                grade = "premium" if (is_meat and w == 1) else "standard"
                price = 285.0 if grade == "premium" else (210.0 if is_meat else 118.0)
                t = base + timedelta(days=w * 7 + (i % 6), hours=9 + (i % 8), minutes=i)
                org.clock.set(t)
                q = {
                    "quote_id": f"SIM-W{w}-{i:02d}", "supplier_id": f"sup_sim_{i % 4}",
                    "supplier_name": f"Sim Supplier {(i % 4) + 1}", "item": item, "grade": grade,
                    "qty_kg": 70, "price_per_kg": price, "quoted_at": t.isoformat(),
                }
                mid = _mem_id(f"{cid}:simq:{q['quote_id']}")
                org.ingest([MemoryItem(
                    id=mid, company_id=cid, partition_id="dept:procurement", residency=Residency.IN,
                    modality=Modality.TABLE, kind=QUOTE_KIND, content=json.dumps(q, sort_keys=True),
                    metadata={"item": item, "grade": grade, "source": "simulated_week"},
                    source_ref=f"sim:quote/{q['quote_id']}", created_at=t, synthetic=True,
                )])
                recs = await org.submit(Task(id=new_id("task"), company_id=cid, kind="procurement.quote",
                                             partition_id="dept:procurement", payload={"quote_memory_id": mid, "category": category_of(item)}))
                for r in recs:
                    if r.approval_status.value == "pending":
                        if w == 1 and is_meat:
                            await org.reject(r.id, by="owner", reason="Counter is too low for premium grade meat.")
                        else:
                            await org.approve(r.id, by="owner")
            org.clock.set(base + timedelta(days=(w + 1) * 7))
            records = await evo.run_window(org.clock.now())
            split = next((r for r in records if r.kind.value == "cell.split" and r.status.value == "applied"), None)
            if split is not None:
                return {"changed": True, "record_id": split.id,
                        "headline": "Buying split into Meat / perishables and Staples specialists.",
                        "detail": split.reason}
        return {"changed": False, "headline": "Simulated 2 weeks ran, but override thresholds were not crossed."}

    if org.cell_by_kind("hotels_desk") is not None:
        base = org.clock.now()
        for w in range(2):
            for i in range(22):
                city = "madinah" if i % 2 == 0 else "makkah"
                band = "A" if w == 1 else "B"
                rate = 610.0 if (city == "madinah" and band == "A") else (840.0 if band == "A" else 380.0)
                t = base + timedelta(days=w * 7 + (i % 6), hours=9 + (i % 8), minutes=i)
                org.clock.set(t)
                q = {
                    "quote_id": f"SIM-HQ-W{w}-{i:02d}", "vendor_id": f"ven_sim_{city}_{band}",
                    "vendor_name": f"{city.title()} Band-{band} Hotel", "city": city, "band": band,
                    "rooms": 10, "nights": 5, "rate_sar": rate, "quoted_at": t.isoformat(),
                }
                mid = _mem_id(f"{cid}:simhq:{q['quote_id']}")
                org.ingest([MemoryItem(
                    id=mid, company_id=cid, partition_id=PARTITION_OPS, residency=Residency.IN,
                    modality=Modality.TABLE, kind=HOTEL_QUOTE_KIND, content=json.dumps(q, sort_keys=True),
                    metadata={"city": city, "band": band, "source": "simulated_week"},
                    source_ref=f"sim:hq/{q['quote_id']}", created_at=t, synthetic=True,
                )])
                recs = await org.submit(Task(id=new_id("task"), company_id=cid, kind="hotels.quote",
                                             partition_id=PARTITION_OPS, payload={"quote_memory_id": mid, "city": city, "band": band}))
                for r in recs:
                    if r.approval_status.value == "pending":
                        if w == 1 and city == "madinah":
                            await org.reject(r.id, by="owner", reason="Counter is too low for Band A near the Haram.")
                        else:
                            await org.approve(r.id, by="owner")
            org.clock.set(base + timedelta(days=(w + 1) * 7))
            records = await evo.run_window(org.clock.now())
            split = next((r for r in records if r.kind.value == "cell.split" and r.status.value == "applied"), None)
            if split is not None:
                return {"changed": True, "record_id": split.id,
                        "headline": "Hotels Desk split into Makkah and Madinah specialists.",
                        "detail": split.reason}
        return {"changed": False, "headline": "Simulated 2 weeks ran, but override thresholds were not crossed."}

    return {"changed": False, "headline": "No splittable helper (Buying or Hotels) is active in this company."}


def company_stats(org) -> dict:
    """Live monitoring summary read straight from the organism's ledger, cells, and event log."""
    cid = org.config.id
    rows = org.db.execute("SELECT status, COUNT(*) n FROM decisions WHERE company_id=? GROUP BY status", (cid,)).fetchall()
    counts = {r["status"]: r["n"] for r in rows}

    # Sum money found or at stake ONLY where helpers computed an explicit amount (never invented)
    money_inr = 0.0
    for rec in org.ledger.list(cid, limit=1000):
        if rec.approval_status in (ApprovalStatus.REJECTED, ApprovalStatus.DENIED):
            continue
        amt = rec.proposed_action.amount
        if amt is None:
            continue
        val = float(amt.amount)
        if amt.currency.value != "INR":
            val *= float(org.config.fx_to_inr.get(amt.currency.value, 1.0))
        money_inr += val

    active_helpers = [c for c in org.cells.values() if c.status == CellStatus.ACTIVE and c.role != CellRole.ORCHESTRATOR]
    paused_helpers = [c for c in org.cells.values() if c.status == CellStatus.HIBERNATING and c.role != CellRole.ORCHESTRATOR]

    last_row = org.db.execute(
        "SELECT seq, sim_time, type FROM events WHERE company_id=? ORDER BY seq DESC LIMIT 1",
        (cid,),
    ).fetchone()

    return {
        "helpers_active": len(active_helpers),
        "helpers_paused": len(paused_helpers),
        "helper_names": [c.name for c in active_helpers],
        "paused_names": [c.name for c in paused_helpers],
        "pending": counts.get(ApprovalStatus.PENDING.value, 0),
        "approved": counts.get(ApprovalStatus.APPROVED.value, 0) + counts.get(ApprovalStatus.EXECUTED.value, 0) + counts.get(ApprovalStatus.AUTO.value, 0),
        "rejected": counts.get(ApprovalStatus.REJECTED.value, 0),
        "denied": counts.get(ApprovalStatus.DENIED.value, 0),
        "decisions_total": sum(counts.values()),
        "money_at_stake_inr": round(money_inr, 2),
        "last_event_seq": int(last_row["seq"]) if last_row else 0,
        "last_activity_at": last_row["sim_time"] if last_row else org.clock.now().isoformat(),
    }


async def refit_custom_company(
    org,
    cid_short: str,
    old_bp: OnboardBlueprint,
    new_bp: OnboardBlueprint,
    extra_document_text: str,
    prior_fitted: dict,
) -> tuple[Profile, dict, dict]:
    """Update a running custom company in place: merge partitions/guardrails, grow newly needed helpers,
    pause removed ones (recorded in evolution log, undoable), and ingest any newly added paperwork."""
    from .evolution import OrgEvolution

    extra_clean = public.scrub_names((extra_document_text or "").replace("\r\n", "\n").strip())
    parsed_extra = parse_document(extra_clean)
    # Include earlier work when re-fitting an open-ended company. Only submit new rows below.
    context = parse_document(new_bp.document_text) if new_bp.business_kind not in DEFAULT_HELPERS else parsed_extra
    active_keys, dormant_keys, regions = resolve_helpers_and_regions(new_bp, context)

    new_cfg, new_specs, new_profile = build_company_config(cid_short, new_bp, active_keys, dormant_keys, regions)
    # Preserve all existing partitions so older memories/cells stay valid, then append any new ones
    existing_parts = {p.id: p for p in org.config.partitions}
    for p in new_cfg.partitions:
        existing_parts.setdefault(p.id, p)
    merged_parts = list(existing_parts.values())
    merged_cfg = new_cfg.model_copy(update={"id": org.config.id, "partitions": merged_parts})

    org.config = merged_cfg
    org.guard = ConfigPolicyGuard(merged_cfg)
    if hasattr(org.hivemind, "partitions"):
        org.hivemind.partitions = {p.id: p for p in merged_parts}

    org.clock.advance(minutes=1)  # keep update/refit records strictly after prior grow/decision timestamps
    evo = OrgEvolution(org)
    key_by_cell_id = {v["id"]: k for k, v in HELPER_CATALOG.items()}
    key_by_kind = {v["kind"]: k for k, v in HELPER_CATALOG.items()}

    # 1. Pause active worker cells whose helper key was removed
    paused: list[str] = []
    for cell_id, cell in list(org.cells.items()):
        if cell.role == CellRole.ORCHESTRATOR or cell.status != CellStatus.ACTIVE:
            continue
        k = key_by_cell_id.get(cell_id) or key_by_kind.get(org.runtimes[cell_id].kind)
        if k and k not in active_keys:
            evo.pause_cell(cell_id, by="owner", reason=f"Company updated: {HELPER_CATALOG[k]['label']} paused as no longer selected.")
            paused.append(HELPER_CATALOG[k]["label"])

    # 2. Wake sleeping cells whose helper key was re-selected
    woken: list[str] = []
    for cell_id, cell in list(org.cells.items()):
        if cell.role == CellRole.ORCHESTRATOR or cell.status != CellStatus.HIBERNATING:
            continue
        k = key_by_cell_id.get(cell_id) or key_by_kind.get(org.runtimes[cell_id].kind)
        if k and k in active_keys:
            evo.wake(cell_id, "owner.refit")
            woken.append(HELPER_CATALOG[k]["label"])

    # 3. Ensure dormant_specs contains specs for any helper not yet instantiated in org.cells
    current_dormant = {s["id"]: s for s in org.dormant_specs()}
    for spec in new_specs:
        if spec["id"] not in org.cells:
            current_dormant[spec["id"]] = spec
    org.kv.set(org.config.id, "dormant_specs", list(current_dormant.values()))

    # 4. Determine which helpers need tasks run now: newly added ones OR ones with newly added paperwork
    existing_cell_ids = set(org.cells.keys())
    newly_added_keys = [k for k in active_keys if HELPER_CATALOG[k]["id"] not in existing_cell_ids]

    org.clock.advance(minutes=5)
    cid = org.config.id
    first_branch_slug = _slug(new_bp.cities[0], "main")
    stamp = hashlib.sha1(f"{org.clock.now().isoformat()}:{extra_clean[:120]}".encode()).hexdigest()[:6]

    grown_before = {r.id for r in evo.records() if r.kind.value == "cell.grown"}
    if parsed_extra.work:
        await submit_work(org, parsed_extra.work, stamp)

    # Store any newly added notes
    if parsed_extra.notes:
        brief_partition = PARTITION_OPS if new_bp.business_kind == "travel" else "dept:finance"
        org.ingest([MemoryItem(
            id=_mem_id(f"{cid}:brief:{stamp}:{i}"),
            company_id=cid, partition_id=brief_partition, residency=Residency.IN,
            modality=Modality.TEXT, kind="company_brief", content=note,
            metadata={"source": "user_added", "line": i + 1},
            source_ref=f"owner:brief/{stamp}/{i + 1}", created_at=org.clock.now(), synthetic=True,
        ) for i, note in enumerate(parsed_extra.notes)])


    # Trigger newly added helpers and/or newly pasted paperwork
    if "payouts" in newly_added_keys:
        org.ingest(_starter_payout_memories(org, first_branch_slug))
        await org.submit(Task(id=new_id("task"), company_id=cid, kind="payout.reconcile_week", partition_id="dept:finance", payload={}))

    if "credit" in newly_added_keys or ("credit" in active_keys and parsed_extra.invoices):
        invs = parsed_extra.invoices if parsed_extra.invoices else _starter_invoices(new_bp)
        from_user = bool(parsed_extra.invoices)
        org.ingest([MemoryItem(
            id=_mem_id(f"{cid}:inv:{stamp}:{inv['invoice_id']}"),
            company_id=cid, partition_id="dept:finance", residency=Residency.IN,
            modality=Modality.TABLE, kind="catering_invoice", content=json.dumps(inv, sort_keys=True),
            metadata={"client_id": inv["client_id"], "client_name": inv["client_name"], "tags": inv["tags"],
                      "source": "user_added" if from_user else "starter_example"},
            source_ref=f"{'user' if from_user else 'starter'}:invoice/{stamp}/{inv['invoice_id']}",
            created_at=datetime.combine(date.fromisoformat(inv["issued"]), time(9, 0), tzinfo=IST), synthetic=True,
        ) for inv in invs])
        max_due = max(date.fromisoformat(inv["due"]) for inv in invs)
        as_of = max(BASE_DATE + timedelta(days=7), max_due + timedelta(days=20))
        await org.submit(Task(id=new_id("task"), company_id=cid, kind="udhaar.review", partition_id="dept:finance", payload={"as_of": as_of.isoformat()}))

    if "buying" in newly_added_keys or ("buying" in active_keys and parsed_extra.quotes):
        quotes = parsed_extra.quotes if parsed_extra.quotes else _starter_quotes(new_bp)
        from_user = bool(parsed_extra.quotes)
        mems = [MemoryItem(
            id=_mem_id(f"{cid}:quote:{stamp}:{q['quote_id']}"),
            company_id=cid, partition_id="dept:procurement", residency=Residency.IN,
            modality=Modality.TABLE, kind=QUOTE_KIND, content=json.dumps(q, sort_keys=True),
            metadata={"supplier_id": q["supplier_id"], "item": q["item"], "grade": q["grade"],
                      "source": "user_added" if from_user else "starter_example"},
            source_ref=f"quote/{stamp}/{q['quote_id']}", created_at=datetime.fromisoformat(q["quoted_at"]), synthetic=True,
        ) for q in quotes]
        org.ingest(mems)
        for m in mems[-min(2, len(mems)):]:
            q = json.loads(m.content)
            await org.submit(Task(id=new_id("task"), company_id=cid, kind="procurement.quote", partition_id="dept:procurement",
                                  payload={"quote_memory_id": m.id, "category": category_of(q["item"])}))

    if "reviews" in newly_added_keys or ("reviews" in active_keys and parsed_extra.reviews):
        rev_mems, _ = _review_memories(org, first_branch_slug, parsed_extra.reviews)
        # Ensure fresh memory ids when adding new reviews on top of existing ones
        if parsed_extra.reviews:
            rev_mems = [m.model_copy(update={"id": _mem_id(f"{m.id}:{stamp}")}) for m in rev_mems]
        org.ingest(rev_mems)
        await org.submit(Task(id=new_id("task"), company_id=cid, kind="ratings.investigate", partition_id="dept:customer",
                              payload={"branch_id": first_branch_slug, "as_of": (BASE_DATE + timedelta(days=6)).isoformat()}))

    if "tax_uae" in newly_added_keys:
        from .synth.dubai import generate_dubai_quarter, to_memory_items as dubai_items
        org.ingest(dubai_items(generate_dubai_quarter(), cid))
        await org.submit(Task(id=new_id("task"), company_id=cid, kind="compliance.vat_return", partition_id="branch:dubai-karama", payload={"quarter": "2026-Q4"}))

    if "visas" in newly_added_keys or ("visas" in active_keys and parsed_extra.visas):
        visas = parsed_extra.visas if parsed_extra.visas else [
            {"application_id": "ST-VISA-001", "group_id": "grp_101", "visa_type": "group", "applicants": 6,
             "travel_date": "2027-02-20", "docs_provided": list(REQUIRED_DOCS["group"]), "passport_expiry": "2027-11-15", "attempt": 1},
        ]
        mems = [MemoryItem(
            id=_mem_id(f"{cid}:visa:{stamp}:{v['application_id']}"),
            company_id=cid, partition_id=PARTITION_OPS, residency=Residency.IN,
            modality=Modality.TABLE, kind=VISA_KIND, content=json.dumps(v, sort_keys=True),
            metadata={"group_id": v["group_id"], "source": "user_added" if parsed_extra.visas else "starter_example"},
            source_ref=f"visa/{stamp}/{v['application_id']}", created_at=org.clock.now(), synthetic=True,
        ) for v in visas]
        org.ingest(mems)
        for m in mems:
            await org.submit(Task(id=new_id("task"), company_id=cid, kind="visa.check", partition_id=PARTITION_OPS, payload={"application_memory_id": m.id}))

    if "hotels" in newly_added_keys or ("hotels" in active_keys and parsed_extra.hotel_quotes):
        hquotes = parsed_extra.hotel_quotes if parsed_extra.hotel_quotes else [
            {"quote_id": "ST-HQ-001", "vendor_id": "ven_mk_b1", "vendor_name": "Aziziyah Comfort Hotel", "city": "makkah", "band": "B",
             "rooms": 10, "nights": 5, "rate_sar": 380.0, "quoted_at": datetime.combine(BASE_DATE, time(10, 0), tzinfo=IST).isoformat()},
            {"quote_id": "ST-HQ-002", "vendor_id": "ven_md_a1", "vendor_name": "Nabawi Court Hotel", "city": "madinah", "band": "A",
             "rooms": 10, "nights": 5, "rate_sar": 610.0, "quoted_at": datetime.combine(BASE_DATE + timedelta(days=2), time(11, 0), tzinfo=IST).isoformat()},
        ]
        mems = [MemoryItem(
            id=_mem_id(f"{cid}:hq:{stamp}:{q['quote_id']}"),
            company_id=cid, partition_id=PARTITION_OPS, residency=Residency.IN,
            modality=Modality.TABLE, kind=HOTEL_QUOTE_KIND, content=json.dumps(q, sort_keys=True),
            metadata={"city": q["city"], "band": q["band"], "source": "user_added" if parsed_extra.hotel_quotes else "starter_example"},
            source_ref=f"hotel/{stamp}/{q['quote_id']}", created_at=datetime.fromisoformat(q["quoted_at"]), synthetic=True,
        ) for q in hquotes]
        org.ingest(mems)
        for m in mems[-min(2, len(mems)):]:
            q = json.loads(m.content)
            await org.submit(Task(id=new_id("task"), company_id=cid, kind="hotels.quote", partition_id=PARTITION_OPS,
                                  payload={"quote_memory_id": m.id, "city": q["city"], "band": q["band"]}))

    if "sales" in newly_added_keys:
        booking = {
            "booking_id": f"ST-BK-{stamp}", "group_id": "grp_101", "lead_name": f"{new_bp.cities[0]} Family Group",
            "pax": 6, "package": "standard", "visa_type": "group", "season": "ramadan",
            "price_per_head_inr": 115_000, "total_inr": 690_000, "travel_date": "2027-02-20", "booked_at": org.clock.now().isoformat(),
        }
        bmem = MemoryItem(
            id=_mem_id(f"{cid}:bk:{stamp}"), company_id=cid, partition_id=PARTITION_SALES, residency=Residency.IN,
            modality=Modality.TABLE, kind=BOOKING_KIND, content=json.dumps(booking, sort_keys=True),
            metadata={"package": "standard", "source": "starter_example"}, source_ref=f"starter:booking/{stamp}",
            created_at=org.clock.now(), synthetic=True,
        )
        org.ingest([bmem])
        await org.submit(Task(id=new_id("task"), company_id=cid, kind="sales.inquiry", partition_id=PARTITION_SALES, payload={"booking_memory_id": bmem.id}))

    grown_after = [r for r in evo.records() if r.kind.value == "cell.grown" and r.id not in grown_before]
    grown_labels = [new_profile.job(org.cells[r.subject_cell_ids[0]].name) for r in grown_after if r.subject_cell_ids and r.subject_cell_ids[0] in org.cells]

    config_changed = (
        old_bp.company_name != new_bp.company_name
        or old_bp.business_description != new_bp.business_description
        or old_bp.cities != new_bp.cities
        or old_bp.regions != new_bp.regions
        or old_bp.guardrails != new_bp.guardrails
    )
    if config_changed:
        orch = org.cell_by_kind("orchestrator")
        org.emit(EventType.CONTROL_CHANGED, orch.id if orch else None, {
            "capability": "company.settings",
            "by": "owner",
            "reason": f"Updated company settings for {new_bp.company_name} (cities: {', '.join(new_bp.cities)}; approval limit INR {new_bp.guardrails.approval_threshold_inr:,}).",
        })

    updated_fitted = {
        **prior_fitted,
        "dormant_not_needed": [HELPER_CATALOG[k]["label"] for k in dormant_keys],
        "growth": growth_story(org, new_profile),
        "can_simulate_split": any(k in active_keys for k in ("buying", "hotels")),
    }
    refit = {
        "grown": grown_labels,
        "paused": paused,
        "woken": woken,
        "config_changed": config_changed,
        "paperwork_added": {
            "work": len(parsed_extra.work),
            "invoices": len(parsed_extra.invoices),
            "quotes": len(parsed_extra.quotes),
            "reviews": len(parsed_extra.reviews),
            "hotel_quotes": len(parsed_extra.hotel_quotes),
            "visas": len(parsed_extra.visas),
            "notes": len(parsed_extra.notes),
        },
    }
    return new_profile, updated_fitted, refit

