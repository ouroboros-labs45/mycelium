"""SYNTHETIC catering invoices for the Udhaar (catering credit) cell (seeded, deterministic).

~25 fictional corporate / wedding / family clients over 8 weeks ending 21 Dec 2026. Every client has a
payment *profile* (good, slow, worsening, bad) that decides how late and how completely they pay, so the
cell has real patterns to score: a client who used to pay in 10 days and now takes 40, partial payers,
and clients who keep ordering while an old invoice is unpaid. ~5 clients are tagged ``family_client``
(regulars on trust); the company's ``udhaar_regular_clients`` line forbids chasing them.

One MemoryItem per invoice (kind ``catering_invoice``, partition ``dept:finance``, TABLE, synthetic).
Payments are part of the invoice record (an amount ledger the client paid, with dates), so the cell only
ever needs hivemind memory. Amounts are integer INR (5k to 1.5L). Invented names; no real clients.
"""

from __future__ import annotations

import hashlib
import json
import random
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from ..contracts.common import Residency
from ..contracts.hivemind import MemoryItem, Modality

IST = ZoneInfo("Asia/Kolkata")
INVOICE_KIND = "catering_invoice"
PARTITION = "dept:finance"
FAMILY_TAG = "family_client"
DEFAULT_END = date(2026, 12, 21)
WEEKS = 8

# (name, segment, profile, tags). 25 clients; names are fictional.
CLIENTS: list[tuple[str, str, str, list[str]]] = [
    ("Nova Fintech Pvt Ltd", "corporate", "good", []),
    ("Hitech Solutions", "corporate", "good", []),
    ("Charminar Software Labs", "corporate", "slow", []),
    ("Deccan Pharma Ltd", "corporate", "good", []),
    ("Gachibowli Analytics", "corporate", "worsening", []),
    ("Banjara Realty Group", "corporate", "bad", []),
    ("Madhapur Cloud Services", "corporate", "good", []),
    ("Kondapur Logistics", "corporate", "slow", []),
    ("Secunderabad Textiles", "corporate", "worsening", []),
    ("Jubilee Hills Capital", "corporate", "good", []),
    ("Telangana Agro Foods", "corporate", "slow", []),
    ("Pearl Biotech", "corporate", "good", []),
    ("Reddy-Sharma Wedding", "wedding", "good", []),
    ("Khan-Siddiqui Nikah", "wedding", "slow", []),
    ("Iyer-Menon Reception", "wedding", "good", []),
    ("Patel-Gupta Sangeet", "wedding", "bad", []),
    ("Naidu Engagement Function", "wedding", "worsening", []),
    ("Rao-Verma Wedding", "wedding", "good", []),
    ("Fernandes-D'Souza Reception", "wedding", "slow", []),
    ("Mehta Housewarming", "family", "good", [FAMILY_TAG]),
    ("Begum Aunty (Eid dawat)", "family", "slow", [FAMILY_TAG]),
    ("Venkat Uncle Birthday", "family", "bad", [FAMILY_TAG]),
    ("Sultana Family Aqiqah", "family", "worsening", [FAMILY_TAG]),
    ("Prasad Anniversary Lunch", "family", "slow", [FAMILY_TAG]),
    ("Hafeez Catering Partner", "corporate", "good", []),
]
TERMS_DAYS = {"corporate": 15, "wedding": 7, "family": 30}
AMOUNT_RANGE = {"corporate": (15_000, 90_000), "wedding": (60_000, 150_000), "family": (5_000, 40_000)}


@dataclass
class Payment:
    paid_on: str  # ISO date
    amount: int


@dataclass
class CateringInvoice:
    invoice_id: str
    client_id: str
    client_name: str
    segment: str
    tags: list[str]
    amount: int  # INR
    issued: str  # event/invoice date, ISO
    due: str  # ISO
    payments: list[Payment] = field(default_factory=list)

    def paid_by(self, as_of: date) -> int:
        return sum(p.amount for p in self.payments if date.fromisoformat(p.paid_on) <= as_of)


def client_id(name: str) -> str:
    return "cl_" + hashlib.sha1(name.encode()).hexdigest()[:8]


def _late_days(profile: str, n: int, total: int, rng: random.Random) -> int | None:
    """Days after due that invoice ``n`` (0 = oldest) of ``total`` gets fully paid; None = never paid."""
    if profile == "good":
        return rng.randint(-3, 4)
    if profile == "slow":
        return rng.randint(12, 26)
    if profile == "worsening":  # starts fine, drifts later, newest invoices unpaid
        base = 2 + 9 * n
        return None if n >= total - 2 else base + rng.randint(0, 4)
    if profile == "bad":
        return rng.randint(35, 70) if n == 0 else None
    raise ValueError(profile)


def generate_catering(seed: int, end: date = DEFAULT_END, weeks: int = WEEKS) -> list[CateringInvoice]:
    """All invoices issued in the ``weeks`` weeks up to ``end`` (payments only up to ``end``)."""
    start = end - timedelta(weeks=weeks)
    out: list[CateringInvoice] = []
    for name, segment, profile, tags in CLIENTS:
        rng = random.Random(f"{seed}:catering:{name}")
        cid = client_id(name)
        n_inv = rng.randint(3, 5) if segment != "family" else rng.randint(2, 3)
        days = sorted(rng.sample(range(0, weeks * 7 - 2), n_inv))
        # clients that are behind keep ordering: make sure the newest event is recent
        if profile in ("bad", "worsening"):
            days[-1] = weeks * 7 - rng.randint(3, 10)
        for n, d in enumerate(days):
            issued = start + timedelta(days=d)
            due = issued + timedelta(days=TERMS_DAYS[segment])
            lo, hi = AMOUNT_RANGE[segment]
            amount = int(round(rng.uniform(lo, hi) / 500)) * 500
            inv = CateringInvoice(
                invoice_id="inv_" + hashlib.sha1(f"{seed}:{name}:{n}".encode()).hexdigest()[:10], client_id=cid,
                client_name=name, segment=segment, tags=list(tags), amount=amount, issued=issued.isoformat(),
                due=due.isoformat())
            if segment == "wedding":  # advance on booking
                adv = int(round(amount * rng.uniform(0.3, 0.5) / 500)) * 500
                inv.payments.append(Payment(issued.isoformat(), adv))
            else:
                adv = 0
            late = _late_days(profile, n, len(days), rng)
            if late is not None:
                pay_day = due + timedelta(days=late)
                if profile == "slow" and rng.random() < 0.5:  # slow payers often pay in two instalments
                    part = int(round((amount - adv) * 0.5 / 500)) * 500
                    first = due + timedelta(days=max(0, late - 10))
                    if first <= end:
                        inv.payments.append(Payment(first.isoformat(), part))
                    if pay_day <= end:
                        inv.payments.append(Payment(pay_day.isoformat(), amount - adv - part))
                elif pay_day <= end:
                    inv.payments.append(Payment(pay_day.isoformat(), amount - adv))
            elif profile in ("bad", "worsening") and rng.random() < 0.5:  # token part-payment, then silence
                tok = int(round((amount - adv) * 0.25 / 500)) * 500
                inv.payments.append(Payment((due + timedelta(days=3)).isoformat(), tok))
            out.append(inv)
    out.sort(key=lambda i: (i.issued, i.invoice_id))
    return out


def invoice_memory_item(inv: CateringInvoice, company_id: str) -> MemoryItem:
    ref = f"synthetic:catering_invoice/{inv.invoice_id}"
    return MemoryItem(
        id="mem_" + hashlib.sha1(ref.encode()).hexdigest()[:20], company_id=company_id, partition_id=PARTITION,
        residency=Residency.IN, modality=Modality.TABLE, kind=INVOICE_KIND,
        content=json.dumps(asdict(inv), sort_keys=True),
        metadata={"client_id": inv.client_id, "client_name": inv.client_name, "segment": inv.segment,
                  "tags": inv.tags, "amount_inr": inv.amount},
        source_ref=ref, created_at=datetime.combine(date.fromisoformat(inv.issued), time(9, 0), tzinfo=IST),
        synthetic=True)


def to_memory_items(invoices: list[CateringInvoice], company_id: str) -> list[MemoryItem]:
    return [invoice_memory_item(i, company_id) for i in invoices]
