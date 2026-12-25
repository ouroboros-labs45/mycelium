"""Umrah-operator domain facts shared by the synthetic feed (synth/umrah.py), the cells and the demo.

Nothing here is a price a cell may peek at: the fair hotel rates live in synth/ (the market) and demo/ (the
owner's judgement); the cells only ever see quotes. All numbers are ASSUMED and SYNTHETIC.
"""

from __future__ import annotations

# ---- memory kinds -------------------------------------------------------------------------------------------
BOOKING_KIND = "umrah_booking"  # dept:sales (IN)
CANCELLATION_KIND = "umrah_cancellation"  # dept:sales (IN)
VISA_KIND = "visa_application"  # dept:ops (IN)
HOTEL_QUOTE_KIND = "hotel_rate_quote"  # dept:ops (IN): the offers Noor negotiates (commercial, not personal)
SAUDI_VENDOR_KIND = "saudi_vendor_record"  # branch:makkah-ops (SA): vendor master data held in the Kingdom
ROOMING_KIND = "rooming_manifest"  # branch:makkah-ops (SA): pilgrim names/passports/medical needs

PARTITION_SALES, PARTITION_OPS, PARTITION_SA = "dept:sales", "dept:ops", "branch:makkah-ops"

# ---- visa ---------------------------------------------------------------------------------------------------
VISA_TYPES: tuple[str, ...] = ("umrah_evisa", "group", "family")
REQUIRED_DOCS: dict[str, tuple[str, ...]] = {
    "umrah_evisa": ("passport_scan", "photo", "meningitis_vaccination"),
    "group": ("passport_scan", "photo", "meningitis_vaccination", "group_manifest", "operator_letter"),
    "family": ("passport_scan", "photo", "meningitis_vaccination", "family_booklet", "guardian_consent"),
}
PASSPORT_MIN_VALIDITY_DAYS = 180  # Saudi rule of thumb: >= 6 months beyond travel (ASSUMED for the demo)

# ---- hotels -------------------------------------------------------------------------------------------------
CITIES: tuple[str, ...] = ("makkah", "madinah")
BANDS: tuple[str, ...] = ("A", "B")  # distance band to the Haram: A = under 300 m, B = 300-800 m
BAND_LABEL = {"A": "under 300 m from the Haram", "B": "300-800 m from the Haram"}
SAR_TO_INR = 22.5  # ASSUMED
NEGOTIATE_CAPABILITY = "hotels.negotiate_block"
ROOMING_CAPABILITY = "hotels.rooming_list"
ASSIST_CAPABILITY = "hotels.special_assistance"
COUNTER_DECISION_TYPE = "hotels.rate_counter"

# ---- sales --------------------------------------------------------------------------------------------------
PACKAGES: tuple[str, ...] = ("economy", "standard", "premium")
PRICE_PER_HEAD_INR = {"economy": 78_000, "standard": 98_000, "premium": 135_000}  # ASSUMED base, before season
SEASON_MULTIPLIER = {"pre_ramadan": 1.10, "ramadan": 1.25, "post_eid": 0.90, "early_bird_post_hajj": 0.95}
