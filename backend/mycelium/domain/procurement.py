"""Procurement domain facts shared by the synthetic supplier feed and the Haggler cell.

Items, their category (the task cluster the evolution engine splits on) and grades. Nothing here is a
price the Haggler may peek at: fair prices live in synth/ (the market) and demo/ (the owner's judgement).
"""

from __future__ import annotations

ITEM_CATEGORY: dict[str, str] = {
    "basmati_rice": "staples",
    "onion": "staples",
    "sunflower_oil": "staples",
    "chicken": "meat",
    "mutton": "meat",
}
GRADES: dict[str, tuple[str, ...]] = {
    "basmati_rice": ("standard",),
    "onion": ("standard",),
    "sunflower_oil": ("standard",),
    "chicken": ("standard", "premium"),
    "mutton": ("standard", "premium"),
}
CATEGORIES: tuple[str, ...] = ("staples", "meat")
QUOTE_KIND = "supplier_quote"
COUNTER_CAPABILITY = "procurement.counter_offer"
COUNTER_DECISION_TYPE = "procurement.counter_offer"


_PERISHABLE_WORDS = ("meat", "chicken", "mutton", "lamb", "fish", "prawn", "paneer", "dairy", "milk", "cream", "fresh", "produce", "fruit")


def category_of(item: str) -> str:
    if item in ITEM_CATEGORY:
        return ITEM_CATEGORY[item]
    low = item.lower()
    return "meat" if any(w in low for w in _PERISHABLE_WORDS) else "staples"
