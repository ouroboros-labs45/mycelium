"""SYNTHETIC data for "Noor Umrah Tours" (company co_umrah_demo): ten weeks around Ramadan 2027.

Everything here is made up and labelled synthetic. Calendar facts and numbers are ASSUMED for the demo:
Ramadan 2027 ~ 8 Feb to 9 Mar, Eid 10 Mar, Hajj blackout ~ 25 Apr to 12 Jun (no Umrah visas issued).

The shape the demo is about:
  * bookings ramp up before and during Ramadan, drop near zero after Eid, and only a couple of
    early-bird bookings for the next season arrive in the last week (the seasonal cell wakes up for them);
  * visa applications trail the bookings; about a quarter have a planted document problem (kept in
    ``UmrahDataset.visa_issues`` for tests, never in the memory the visa cell reads);
  * hotel room-block quotes: the four "band B" vendors (300-800 m from the Haram) quote the same fair rate
    in Makkah and Madinah, so a generalist that compares across cities does fine at first. From week 2 the
    four "band A" vendors (under 300 m) start quoting, and their fair rate is very different (Makkah is much
    dearer than Madinah). The generalist keeps countering them against band-B prices, the owner keeps
    overriding it, and that is what makes the evolution engine SPLIT it into a Makkah and a Madinah cell;
  * the Saudi side (vendor master data and rooming manifests with pilgrim names, passport numbers and
    medical needs) lives in ``branch:makkah-ops`` with Residency.SA.

FAIR_SAR is the market's (and the owner's) idea of a fair SAR per room-night. The hotels cell never sees it.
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
from ..domain.umrah import (BOOKING_KIND, CANCELLATION_KIND, HOTEL_QUOTE_KIND, PACKAGES, PARTITION_OPS,
                            PARTITION_SA, PARTITION_SALES, PASSPORT_MIN_VALIDITY_DAYS, PRICE_PER_HEAD_INR,
                            REQUIRED_DOCS, ROOMING_KIND, SAUDI_VENDOR_KIND, SEASON_MULTIPLIER, VISA_KIND)

IST = ZoneInfo("Asia/Kolkata")
START = date(2027, 1, 25)  # a Monday
WEEKS = 10
RAMADAN_START, RAMADAN_END = date(2027, 2, 8), date(2027, 3, 9)
EID = date(2027, 3, 10)
HAJJ_BLACKOUT_START = date(2027, 4, 25)
BOOKINGS_PER_WEEK: tuple[int, ...] = (8, 14, 22, 26, 30, 34, 8, 0, 0, 2)
# days of the week (0 = Monday) on which bookings can arrive; after Eid it is just Mon-Tue of week 6,
# and in the last week two early-bird bookings on Wed-Thu.
BOOKING_DAYS: dict[int, tuple[int, ...]] = {6: (0, 1), 9: (2, 3)}
PREMIUM_FROM_WEEK = 2  # band-A hotels start quoting

# ASSUMED fair SAR per room-night by (city, distance band).
FAIR_SAR: dict[tuple[str, str], float] = {
    ("makkah", "B"): 380.0, ("madinah", "B"): 380.0,
    ("makkah", "A"): 820.0, ("madinah", "A"): 590.0,
}

# vendor id -> (name, city, band, quotes per week). Fictional.
VENDORS: dict[str, tuple[str, str, str, int]] = {
    "ven_mk_a1": ("Al Noor Gate Suites", "makkah", "A", 6),
    "ven_mk_a2": ("Haram View Towers", "makkah", "A", 6),
    "ven_mk_b1": ("Aziziyah Comfort Hotel", "makkah", "B", 6),
    "ven_mk_b2": ("Jarwal Palace Inn", "makkah", "B", 6),
    "ven_md_a1": ("Nabawi Court Hotel", "madinah", "A", 6),
    "ven_md_a2": ("Green Dome Residency", "madinah", "A", 6),
    "ven_md_b1": ("Quba Road Hotel", "madinah", "B", 6),
    "ven_md_b2": ("Anbariyah Suites", "madinah", "B", 6),
}
PREMIUM_VENDORS = {v for v, d in VENDORS.items() if d[2] == "A"}
TRICKLE_FROM_WEEK = 7  # after Eid every vendor still quotes once a week, so the hotel desk never goes idle

_FIRST = ("Mohammed", "Abdul", "Syed", "Imran", "Farhan", "Zaheer", "Nadeem", "Salman", "Irfan", "Rehan",
          "Ayesha", "Fatima", "Zainab", "Nusrat", "Rukhsana", "Saba", "Sameera", "Hina", "Shabana", "Tahera")
_LAST = ("Khan", "Hussain", "Siddiqui", "Qureshi", "Ahmed", "Baig", "Ali", "Shaikh", "Pasha", "Mirza")
_NEEDS = ("wheelchair", "diabetic_meals", "oxygen_support", "cardiac_monitoring", "walking_aid")


def _mid(ref: str) -> str:
    return "mem_" + hashlib.sha1(ref.encode()).hexdigest()[:20]


def _at(day: date, rng: random.Random, start_hour: int = 9, end_hour: int = 19) -> datetime:
    return datetime.combine(day, time(rng.randrange(start_hour, end_hour), rng.randrange(60)), tzinfo=IST)


def season_of(day: date) -> str:
    if day < RAMADAN_START:
        return "pre_ramadan"
    if day <= RAMADAN_END:
        return "ramadan"
    if day < START + timedelta(weeks=9):
        return "post_eid"
    return "early_bird_post_hajj"


def week_start(index: int) -> date:
    return START + timedelta(weeks=index)


@dataclass(frozen=True)
class Booking:
    booking_id: str
    group_id: str
    lead_name: str
    pax: int
    package: str
    visa_type: str
    season: str
    price_per_head_inr: int
    total_inr: int
    travel_date: str
    booked_at: str  # ISO datetime, IST


@dataclass(frozen=True)
class Cancellation:
    cancellation_id: str
    booking_id: str
    requested_at: str
    refund_inr: int
    reason: str


@dataclass(frozen=True)
class VisaApplication:
    application_id: str
    booking_id: str
    group_id: str
    visa_type: str
    attempt: int
    applicants: int
    docs_provided: list[str]
    passport_expiry: str  # earliest passport expiry in the group
    travel_date: str
    submitted_at: str
    supersedes: str | None = None  # application_id of the earlier attempt


@dataclass(frozen=True)
class HotelQuote:
    quote_id: str
    vendor_id: str
    vendor_name: str
    city: str
    band: str
    rate_sar: float
    rooms: int
    nights: int
    quoted_at: str


@dataclass
class UmrahDataset:
    seed: int
    bookings: list[Booking] = field(default_factory=list)
    cancellations: list[Cancellation] = field(default_factory=list)
    visas: list[VisaApplication] = field(default_factory=list)
    quotes: list[HotelQuote] = field(default_factory=list)
    visa_issues: dict[str, str] = field(default_factory=dict)  # application_id -> planted issue (ground truth)
    manifests: list[dict] = field(default_factory=list)
    saudi_vendors: list[dict] = field(default_factory=list)


def _visa_type_and_pax(rng: random.Random) -> tuple[str, int]:
    r = rng.random()
    if r < 0.45:
        return "umrah_evisa", rng.choice((1, 2))
    if r < 0.80:
        return "family", rng.randrange(3, 7)
    return "group", rng.randrange(10, 26)


def _make_bookings(rng: random.Random) -> list[Booking]:
    out: list[Booking] = []
    n = 0
    for w, count in enumerate(BOOKINGS_PER_WEEK):
        days = BOOKING_DAYS.get(w, tuple(range(7)))
        for _ in range(count):
            day = week_start(w) + timedelta(days=rng.choice(days))
            at = _at(day, rng)
            visa_type, pax = _visa_type_and_pax(rng)
            package = rng.choices(PACKAGES, weights=(4, 4, 2))[0]
            season = season_of(day)
            per_head = round(PRICE_PER_HEAD_INR[package] * SEASON_MULTIPLIER[season] / 500) * 500
            travel = min(day + timedelta(days=rng.randrange(21, 51)), HAJJ_BLACKOUT_START - timedelta(days=1))
            if season == "early_bird_post_hajj":
                travel = date(2027, 6, 20) + timedelta(days=rng.randrange(0, 20))  # after the blackout
            n += 1
            out.append(Booking(
                booking_id=f"bk_{n:03d}", group_id=f"grp_{n:03d}",
                lead_name=f"{rng.choice(_FIRST)} {rng.choice(_LAST)}", pax=pax, package=package,
                visa_type=visa_type, season=season, price_per_head_inr=per_head, total_inr=per_head * pax,
                travel_date=travel.isoformat(), booked_at=at.isoformat()))
    out.sort(key=lambda b: (b.booked_at, b.booking_id))
    return out


def _make_cancellations(rng: random.Random, bookings: list[Booking]) -> list[Cancellation]:
    out: list[Cancellation] = []
    for b in bookings:
        day = datetime.fromisoformat(b.booked_at).date()
        if not (week_start(3) <= day < week_start(6)) or rng.random() > 0.10:
            continue
        at = datetime.fromisoformat(b.booked_at) + timedelta(days=rng.choice((1, 2)), hours=rng.randrange(1, 5))
        frac = rng.choice((0.1, 0.5, 0.8))
        out.append(Cancellation(f"cx_{b.booking_id[3:]}", b.booking_id, at.isoformat(),
                                int(b.total_inr * frac), rng.choice(("family emergency", "visa delay", "date change"))))
    # keep the demo honest: at least one refund that needs the owner (>= INR 25k) and one that does not
    by_id = {b.booking_id: b for b in bookings}
    if out and not any(c.refund_inr >= 25_000 for c in out):
        c = out[0]
        out[0] = Cancellation(c.cancellation_id, c.booking_id, c.requested_at,
                              int(by_id[c.booking_id].total_inr * 0.8), c.reason)
    if len(out) > 1 and not any(c.refund_inr < 25_000 for c in out):
        c = out[-1]
        out[-1] = Cancellation(c.cancellation_id, c.booking_id, c.requested_at, 9_000, c.reason)
    out.sort(key=lambda c: (c.requested_at, c.cancellation_id))
    return out


def _make_visas(rng: random.Random, bookings: list[Booking]) -> tuple[list[VisaApplication], dict[str, str]]:
    apps: list[VisaApplication] = []
    issues: dict[str, str] = {}
    for b in bookings:
        booked = datetime.fromisoformat(b.booked_at)
        travel = date.fromisoformat(b.travel_date)
        required = list(REQUIRED_DOCS[b.visa_type])
        good_expiry = travel + timedelta(days=rng.randrange(PASSPORT_MIN_VALIDITY_DAYS + 40, 1400))
        sub = booked + timedelta(days=rng.randrange(1, 9), hours=rng.randrange(0, 5))
        aid = f"va_{b.booking_id[3:]}_1"
        docs, expiry, planted = list(required), good_expiry, None
        roll = rng.random()
        if roll < 0.14:
            missing = rng.choice(required[2:] or required)
            docs = [d for d in required if d != missing]
            planted = f"missing_doc:{missing}"
        elif roll < 0.26:
            expiry = travel + timedelta(days=rng.randrange(40, PASSPORT_MIN_VALIDITY_DAYS - 20))
            planted = "passport_validity"
        apps.append(VisaApplication(aid, b.booking_id, b.group_id, b.visa_type, 1, b.pax, docs, expiry.isoformat(),
                                    b.travel_date, sub.isoformat()))
        if planted:
            issues[aid] = planted
            # the client sorts it out and the application comes back a few days later
            sub2 = sub + timedelta(days=rng.randrange(2, 5), hours=rng.randrange(0, 6))
            apps.append(VisaApplication(f"va_{b.booking_id[3:]}_2", b.booking_id, b.group_id, b.visa_type, 2,
                                        b.pax, list(required), good_expiry.isoformat(), b.travel_date,
                                        sub2.isoformat(), supersedes=aid))
    apps.sort(key=lambda a: (a.submitted_at, a.application_id))
    return apps, issues


def _make_quotes(seed: int) -> list[HotelQuote]:
    out: list[HotelQuote] = []
    for w in range(WEEKS):
        ws = week_start(w)
        rng = random.Random(f"{seed}:hotels:{w}")
        for vid, (name, city, band, per_week) in VENDORS.items():
            if vid in PREMIUM_VENDORS and w < PREMIUM_FROM_WEEK:
                continue
            n_quotes = 1 if w >= TRICKLE_FROM_WEEK else per_week
            fair = FAIR_SAR[(city, band)]
            for n in range(n_quotes):
                day = ws + timedelta(days=rng.randrange(7))
                at = _at(day, rng, 8, 20)
                rate = round(fair * rng.uniform(0.98, 1.12), 1)  # hotels open above fair
                qid = "hq_" + hashlib.sha1(f"{seed}:{w}:{vid}:{n}".encode()).hexdigest()[:12]
                out.append(HotelQuote(qid, vid, name, city, band, rate, rng.randrange(10, 21),
                                      rng.choice((4, 5, 7, 10)), at.isoformat()))
    out.sort(key=lambda q: (q.quoted_at, q.quote_id))
    return out


def _make_saudi(rng: random.Random) -> tuple[list[dict], list[dict]]:
    vendors = [{"vendor_id": vid, "name": name, "city": city, "band": band,
                "commercial_registration": f"SYN-CR-{1010000000 + i * 7919}", "contact": f"+966-SYN-{100 + i}"}
               for i, (vid, (name, city, band, _)) in enumerate(VENDORS.items())]
    vendors += [{"vendor_id": "ven_tr_1", "name": "Haramain Coach Co.", "city": "makkah", "band": "-",
                 "commercial_registration": "SYN-CR-1010099001", "contact": "+966-SYN-201"},
                {"vendor_id": "ven_tr_2", "name": "Madinah Ziyarat Transport", "city": "madinah", "band": "-",
                 "commercial_registration": "SYN-CR-1010099002", "contact": "+966-SYN-202"}]
    manifests = []
    for i, (hotel, n_pilgrims) in enumerate((("ven_mk_a1", 14), ("ven_mk_b1", 12), ("ven_mk_a2", 10)), start=1):
        pilgrims = []
        for p in range(n_pilgrims):
            age = rng.choice((29, 34, 41, 47, 55, 62, 68, 71, 76, 80)) if p else 77
            needs = [rng.choice(_NEEDS)] if (age >= 70 or p % 9 == 4) else []
            pilgrims.append({"name": f"{rng.choice(_FIRST)} {rng.choice(_LAST)}", "age": age,
                             "passport_no": f"SYN{rng.randrange(1_000_000, 9_999_999)}", "needs": needs,
                             "family_id": f"fam_{i}_{p // 3}"})
        manifests.append({"manifest_id": f"man_{i}", "group_id": f"grp_{i:03d}", "city": "makkah", "hotel_id": hotel,
                          "arrival": (START + timedelta(days=20 + i * 7)).isoformat(), "pilgrims": pilgrims})
    return vendors, manifests


def generate_umrah(seed: int = 2027) -> UmrahDataset:
    rng = random.Random(f"{seed}:umrah")
    ds = UmrahDataset(seed=seed)
    ds.bookings = _make_bookings(rng)
    ds.cancellations = _make_cancellations(rng, ds.bookings)
    ds.visas, ds.visa_issues = _make_visas(rng, ds.bookings)
    ds.quotes = _make_quotes(seed)
    ds.saudi_vendors, ds.manifests = _make_saudi(rng)
    return ds


# ---- memory items ---------------------------------------------------------------------------------------

def _item(ref: str, partition: str, residency: Residency, kind: str, content: dict, company_id: str,
          created: datetime, meta: dict, supersedes: str | None = None) -> MemoryItem:
    return MemoryItem(id=_mid(ref), company_id=company_id, partition_id=partition, residency=residency,
                      modality=Modality.TABLE, kind=kind, content=json.dumps(content, sort_keys=True),
                      metadata=meta, source_ref=ref, created_at=created, supersedes_id=supersedes, synthetic=True)


def booking_item(b: Booking, company_id: str) -> MemoryItem:
    return _item(f"synthetic:umrah_booking/{b.booking_id}", PARTITION_SALES, Residency.IN, BOOKING_KIND, asdict(b),
                 company_id, datetime.fromisoformat(b.booked_at),
                 {"package": b.package, "season": b.season, "visa_type": b.visa_type})


def cancellation_item(c: Cancellation, company_id: str) -> MemoryItem:
    return _item(f"synthetic:umrah_cancellation/{c.cancellation_id}", PARTITION_SALES, Residency.IN,
                 CANCELLATION_KIND, asdict(c), company_id, datetime.fromisoformat(c.requested_at),
                 {"booking_id": c.booking_id})


def visa_item(a: VisaApplication, company_id: str) -> MemoryItem:
    sup = _mid(f"synthetic:visa_application/{a.supersedes}") if a.supersedes else None
    return _item(f"synthetic:visa_application/{a.application_id}", PARTITION_OPS, Residency.IN, VISA_KIND, asdict(a),
                 company_id, datetime.fromisoformat(a.submitted_at),
                 {"visa_type": a.visa_type, "attempt": a.attempt, "booking_id": a.booking_id}, supersedes=sup)


def quote_item(q: HotelQuote, company_id: str) -> MemoryItem:
    return _item(f"synthetic:hotel_quote/{q.quote_id}", PARTITION_OPS, Residency.IN, HOTEL_QUOTE_KIND, asdict(q),
                 company_id, datetime.fromisoformat(q.quoted_at),
                 {"city": q.city, "band": q.band, "vendor_id": q.vendor_id})


def manifest_item(m: dict, company_id: str) -> MemoryItem:
    return _item(f"synthetic:rooming_manifest/{m['manifest_id']}", PARTITION_SA, Residency.SA, ROOMING_KIND, m,
                 company_id, datetime.combine(START, time(8, 0), tzinfo=IST), {"city": m["city"], "group_id": m["group_id"]})


def saudi_vendor_item(v: dict, company_id: str) -> MemoryItem:
    return _item(f"synthetic:saudi_vendor/{v['vendor_id']}", PARTITION_SA, Residency.SA, SAUDI_VENDOR_KIND, v,
                 company_id, datetime.combine(START, time(8, 0), tzinfo=IST), {"city": v["city"]})


def to_memory_items(ds: UmrahDataset, company_id: str, *, stream: bool = False) -> list[MemoryItem]:
    """The whole dataset as memories. By default only the standing data (Saudi vendor master + rooming
    manifests); the weekly streams (bookings, visas, quotes) are ingested as the scenario reaches them.
    ``stream=True`` returns everything."""
    items = [saudi_vendor_item(v, company_id) for v in ds.saudi_vendors]
    items += [manifest_item(m, company_id) for m in ds.manifests]
    if stream:
        items += [booking_item(b, company_id) for b in ds.bookings]
        items += [cancellation_item(c, company_id) for c in ds.cancellations]
        items += [visa_item(a, company_id) for a in ds.visas]
        items += [quote_item(q, company_id) for q in ds.quotes]
    return items
