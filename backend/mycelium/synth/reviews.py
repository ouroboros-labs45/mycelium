"""Seeded synthetic Swiggy/Zomato customer reviews over 4 weeks for the 4 Hyderabad branches.

SYNTHETIC data only. Plants two realistic operational regressions starting in week 3:
  * hyd-gachibowli: cluster of 1-2 star late_night reviews complaining food arrived cold & late.
  * hyd-tolichowki: cluster of 1-2 star reviews complaining about less meat / small portions.

Stable branches (hyd-banjara, hyd-kondapur) stay healthy across all 4 weeks with ordinary noise.
"""

from __future__ import annotations

import hashlib
import json
import random
from collections import defaultdict
from datetime import date, datetime, time, timedelta

from pydantic import Field

from ..contracts.common import Model, Residency
from ..contracts.hivemind import MemoryItem, Modality
from .orders import IST, load_hyderabad_branches

PLATFORMS = ("swiggy", "zomato")
PLATFORM_WEIGHTS = (52, 48)
SLOTS = ("lunch", "dinner", "late_night")
SLOT_WEIGHTS = (35, 50, 15)

# Healthy baseline templates (avoid complaint keywords so stable branches stay clean)
POSITIVE_5_TEMPLATES = (
    "Best Hyderabadi dum biryani in town, aromatic rice and tender pieces.",
    "Always consistent and delicious, the salan and raita are superb.",
    "Superb flavours and generous aroma, family loved the weekend biryani.",
    "Freshly cooked dum biryani with great spice balance, worth every rupee.",
    "Authentic taste, well sealed handi and great biryani quality as always.",
    "Ordered mutton biryani for dinner, rich flavours and super satisfying.",
)

POSITIVE_4_TEMPLATES = (
    "Very tasty biryani, good spice level and decent quantity for two.",
    "Good dum biryani as usual, enjoyed the double ka meetha too.",
    "Nice fragrant rice and flavourful masala, will order again.",
    "Solid Hyderabadi biryani, reliable choice for weekend dinner.",
    "Good food overall, raita was fresh and biryani hit the spot.",
)

NEUTRAL_3_TEMPLATES = (
    "Decent biryani, nothing extraordinary today but acceptable.",
    "Average experience this time, rice was fine though spice felt mild.",
    "Okayish meal, had better biryani from this outlet earlier.",
    "Acceptable taste for a quick weekday dinner, fairly standard.",
)

# Rare background negative noise evenly spread across themes
NOISE_NEGATIVE_TEMPLATES = (
    "Container lid popped open and salan spilled in the bag, messy packaging.",
    "Delivery rider was rude and dropped the bag at the gate.",
    "Biryani tasted slightly too salty and oily today.",
    "Delivery took forever, arrived 35 mins late during dinner rush.",
    "Food was lukewarm when it reached, expected hotter biryani.",
    "Portion felt a little smaller than usual for the price.",
)

# Planted root cause 1 (hyd-gachibowli, week 3+): cold / late on late_night orders
GACHIBOWLI_PLANTED_TEMPLATES = (
    "Ordered late night biryani and it arrived completely cold and 45 mins late.",
    "Late night delivery was super late and the biryani was ice cold on arrival.",
    "Food was completely cold by the time it reached, very late delivery.",
    "Terrible late night order, delayed by 50 minutes and biryani was totally cold.",
    "Late night biryani arrived completely cold, had to reheat the whole handi.",
    "Biryani was ice cold and lukewarm on our late night order, not hot at all.",
)

# Planted root cause 2 (hyd-tolichowki, week 3+): less meat / portion complaints
TOLICHOWKI_PLANTED_TEMPLATES = (
    "Way less meat in the chicken biryani this time, tiny portion for the price.",
    "Paid for mutton dum biryani and got barely any pieces, very less meat.",
    "Small portion and skimpy meat quantity, mostly plain rice.",
    "Disappointed with the portion size, fewer pieces of chicken than before.",
    "Less chicken and small portion overall, felt cheated on quantity.",
    "Biryani had barely any meat pieces, very less quantity compared to earlier.",
)


class Review(Model):
    review_id: str
    branch_id: str
    platform: str  # swiggy | zomato
    order_id: str
    stars: int = Field(ge=1, le=5)
    text: str
    date: date
    slot: str  # lunch | dinner | late_night


def _mem_id(source_ref: str) -> str:
    return "mem_" + hashlib.sha1(source_ref.encode()).hexdigest()[:20]


def _review_id(seed: int, branch: str, day: date, idx: int) -> str:
    raw = f"rev:{seed}:{branch}:{day.isoformat()}:{idx}"
    return "rev_" + hashlib.sha1(raw.encode()).hexdigest()[:12]


def _order_id(platform: str, branch: str, day: date, seq: int) -> str:
    return f"{platform[:3].upper()}-{branch[4:7].upper()}-{day:%y%m%d}-{seq:04d}"


def _planted_rate(branch: str, week_index: int) -> float:
    """Share of reviews affected by a planted cause (0-indexed week: week 3 => index 2)."""
    if week_index < 2:
        return 0.0
    if branch in ("hyd-gachibowli", "hyd-tolichowki"):
        # Ramp from week 3 to week 4 so both week 3 and week 4 show clear WoW drops (> 0.3 stars)
        return 0.22 if week_index == 2 else 0.38
    return 0.0


def generate_reviews(
    seed: int = 42,
    start_date: date = date(2026, 11, 30),
    weeks: int = 4,
    branches: list[str] | None = None,
    per_branch_week: int = 100,
) -> list[Review]:
    """Generate deterministic Swiggy/Zomato reviews across Hyderabad branches for ``weeks`` weeks."""
    rng = random.Random(f"reviews:{seed}:{start_date.isoformat()}:{weeks}:{per_branch_week}")
    branch_list = list(branches) if branches is not None else load_hyderabad_branches()
    out: list[Review] = []

    for week_idx in range(weeks):
        week_start = start_date + timedelta(days=7 * week_idx)
        for branch in branch_list:
            planted_rate = _planted_rate(branch, week_idx)
            planted_count = round(per_branch_week * planted_rate)
            healthy_count = per_branch_week - planted_count

            for n in range(1, healthy_count + 1):
                day = week_start + timedelta(days=rng.randrange(7))
                platform = rng.choices(PLATFORMS, weights=PLATFORM_WEIGHTS)[0]
                slot = rng.choices(SLOTS, weights=SLOT_WEIGHTS)[0]
                stars = rng.choices((5, 4, 3, 2, 1), weights=(55, 37, 6, 1.5, 0.5))[0]
                if stars == 5:
                    text = rng.choice(POSITIVE_5_TEMPLATES)
                elif stars == 4:
                    text = rng.choice(POSITIVE_4_TEMPLATES)
                elif stars == 3:
                    text = rng.choice(NEUTRAL_3_TEMPLATES)
                else:
                    text = rng.choice(NOISE_NEGATIVE_TEMPLATES)
                seq = rng.randint(1, 350)
                out.append(Review(
                    review_id=_review_id(seed, branch, day, week_idx * 1000 + n),
                    branch_id=branch,
                    platform=platform,
                    order_id=_order_id(platform, branch, day, seq),
                    stars=stars,
                    text=text,
                    date=day,
                    slot=slot,
                ))

            for k in range(1, planted_count + 1):
                day = week_start + timedelta(days=rng.randrange(7))
                platform = rng.choices(PLATFORMS, weights=PLATFORM_WEIGHTS)[0]
                stars = rng.choices((1, 2), weights=(60, 40))[0]
                if branch == "hyd-gachibowli":
                    slot = "late_night"
                    text = rng.choice(GACHIBOWLI_PLANTED_TEMPLATES)
                else:
                    slot = rng.choices(("lunch", "dinner"), weights=(45, 55))[0]
                    text = rng.choice(TOLICHOWKI_PLANTED_TEMPLATES)
                seq = rng.randint(351, 500)
                out.append(Review(
                    review_id=_review_id(seed, branch, day, week_idx * 1000 + healthy_count + k),
                    branch_id=branch,
                    platform=platform,
                    order_id=_order_id(platform, branch, day, seq),
                    stars=stars,
                    text=text,
                    date=day,
                    slot=slot,
                ))

    out.sort(key=lambda r: (r.branch_id, r.date, r.review_id))
    return out


def to_memory_items(
    reviews: list[Review],
    company_id: str,
    *,
    start_date: date | None = None,
) -> list[MemoryItem]:
    """Pack reviews into one ``review_batch`` TABLE MemoryItem per (branch, week)."""
    if not reviews:
        return []
    base = start_date or min(r.date for r in reviews)
    grouped: dict[tuple[str, int, date], list[Review]] = defaultdict(list)
    for r in reviews:
        week_idx = (r.date - base).days // 7
        week_start = base + timedelta(days=7 * week_idx)
        grouped[(r.branch_id, week_idx, week_start)].append(r)

    items: list[MemoryItem] = []
    for (branch, week_idx, week_start), batch in sorted(grouped.items()):
        week_end = week_start + timedelta(days=6)
        avg_rating = round(sum(r.stars for r in batch) / len(batch), 3)
        ref = f"synthetic:reviews/{week_start.isoformat()}/{branch}"
        payload = {
            "branch_id": branch,
            "week_index": week_idx + 1,
            "week_start": week_start.isoformat(),
            "week_end": week_end.isoformat(),
            "review_count": len(batch),
            "avg_rating": avg_rating,
            "reviews": [r.model_dump(mode="json") for r in batch],
        }
        items.append(MemoryItem(
            id=_mem_id(ref),
            company_id=company_id,
            partition_id=f"branch:{branch}",
            residency=Residency.IN,
            modality=Modality.TABLE,
            kind="review_batch",
            content=json.dumps(payload, sort_keys=True),
            metadata={
                "branch_id": branch,
                "week_index": week_idx + 1,
                "week_start": week_start.isoformat(),
                "week_end": week_end.isoformat(),
                "review_count": len(batch),
                "avg_rating": avg_rating,
            },
            source_ref=ref,
            created_at=datetime.combine(week_end, time(23, 59, 59), tzinfo=IST),
            synthetic=True,
        ))
    return items


__all__ = ["Review", "generate_reviews", "to_memory_items"]
