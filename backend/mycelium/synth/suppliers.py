"""SYNTHETIC supplier quote feed for the Procurement Haggler (seeded, deterministic).

The market: a handful of Hyderabad suppliers quote staples (rice, onion, oil) and meat (chicken, mutton).
From ``premium_from_week`` on, premium-grade meat suppliers start quoting too. That is the structural
change the demo is about: a generalist haggler that ignores grade starts countering premium mutton at
standard-grade prices, the owner keeps overriding it, and the evolution engine splits the cell.

FAIR_PRICE is the market's (and the owner's) idea of a fair INR/kg. It is ASSUMED, roughly in line with
Hyderabad wholesale levels in late 2026, and is never visible to the Haggler cell (only quotes are).
"""

from __future__ import annotations

import hashlib
import json
import random
from dataclasses import asdict, dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from ..contracts.common import Residency
from ..contracts.hivemind import MemoryItem, Modality
from ..domain.procurement import ITEM_CATEGORY, QUOTE_KIND

IST = ZoneInfo("Asia/Kolkata")

# ASSUMED fair INR/kg by (item, grade).
FAIR_PRICE: dict[tuple[str, str], float] = {
    ("basmati_rice", "standard"): 105.0,
    ("onion", "standard"): 32.0,
    ("sunflower_oil", "standard"): 140.0,
    ("chicken", "standard"): 220.0,
    ("chicken", "premium"): 270.0,
    ("mutton", "standard"): 720.0,
    ("mutton", "premium"): 860.0,
}

# supplier id -> (display name, item, grade, quotes per week, typical qty kg). Names are fictional.
SUPPLIERS: dict[str, tuple[str, str, str, int, int]] = {
    "sup_charminar_rice": ("Charminar Rice Traders", "basmati_rice", "standard", 4, 400),
    "sup_begum_bazar_rice": ("Begum Bazar Grains", "basmati_rice", "standard", 4, 350),
    "sup_bowenpally_onion": ("Bowenpally Onion Co.", "onion", "standard", 5, 300),
    "sup_malakpet_onion": ("Malakpet Vegetable Mandi Agent", "onion", "standard", 4, 250),
    "sup_deccan_oil": ("Deccan Oils", "sunflower_oil", "standard", 4, 120),
    "sup_kukatpally_oil": ("Kukatpally Edible Oils", "sunflower_oil", "standard", 3, 100),
    "sup_chengicherla_chicken": ("Chengicherla Poultry", "chicken", "standard", 5, 180),
    "sup_shamshabad_chicken": ("Shamshabad Broilers", "chicken", "standard", 4, 150),
    "sup_jiyaguda_mutton": ("Jiyaguda Mutton Market", "mutton", "standard", 5, 90),
    "sup_old_city_mutton": ("Old City Meat Suppliers", "mutton", "standard", 4, 80),
    # premium grade, onboarded later
    "sup_telangana_country_chicken": ("Telangana Country Chicken (natu kodi)", "chicken", "premium", 5, 120),
    "sup_deccani_lamb": ("Deccani Lamb Co. (young lamb, premium)", "mutton", "premium", 6, 70),
}
PREMIUM_SUPPLIERS = {s for s, v in SUPPLIERS.items() if v[2] == "premium"}


@dataclass(frozen=True)
class SupplierQuote:
    quote_id: str
    supplier_id: str
    supplier_name: str
    item: str
    grade: str
    category: str
    price_per_kg: float
    qty_kg: int
    quoted_at: str  # ISO datetime, IST

    def total_inr(self) -> float:
        return round(self.price_per_kg * self.qty_kg, 2)


def generate_quotes(seed: int, week_start: date, week_index: int, premium_from_week: int = 1) -> list[SupplierQuote]:
    """One week of quotes, sorted by time. ``week_index`` counts from 0; premium suppliers quote from
    ``premium_from_week`` on."""
    rng = random.Random(f"{seed}:{week_start.isoformat()}:{week_index}")
    quotes: list[SupplierQuote] = []
    for sid, (name, item, grade, per_week, qty) in SUPPLIERS.items():
        if sid in PREMIUM_SUPPLIERS and week_index < premium_from_week:
            continue
        fair = FAIR_PRICE[(item, grade)]
        for n in range(per_week):
            day = week_start + timedelta(days=rng.randrange(7))
            ts = datetime.combine(day, time(rng.randrange(7, 19), rng.randrange(60)), tzinfo=IST)
            price = round(fair * rng.uniform(0.98, 1.12), 1)  # suppliers open above fair
            q = round(qty * rng.uniform(0.8, 1.2))
            qid = "q_" + hashlib.sha1(f"{seed}:{week_index}:{sid}:{n}".encode()).hexdigest()[:12]
            quotes.append(SupplierQuote(qid, sid, name, item, grade, ITEM_CATEGORY[item], price, q, ts.isoformat()))
    quotes.sort(key=lambda q: (q.quoted_at, q.quote_id))
    return quotes


def quote_memory_item(q: SupplierQuote, company_id: str) -> MemoryItem:
    ref = f"synthetic:supplier_quote/{q.quote_id}"
    return MemoryItem(
        id="mem_" + hashlib.sha1(ref.encode()).hexdigest()[:20], company_id=company_id,
        partition_id="dept:procurement", residency=Residency.IN, modality=Modality.TABLE, kind=QUOTE_KIND,
        content=json.dumps(asdict(q), sort_keys=True),
        metadata={"item": q.item, "grade": q.grade, "category": q.category, "supplier_id": q.supplier_id},
        source_ref=ref, created_at=datetime.fromisoformat(q.quoted_at), synthetic=True)
