"""World Engine v0 parameters for decision_type 'prep.quantity'.

Every number here is a MODELLED ESTIMATE of a synthetic company ("Dum & Co. Biryani"), not fitted to real
sales. They are listed in `Prediction.assumptions` on every run. The ground truth (mycelium.groundtruth) has
its own, different parameters on purpose: the Referee must be able to find where this model is wrong.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Segment:
    name: str
    share: float  # share of an average weekday's base volume
    dine_in: float  # fraction of the segment that eats in (rest is delivery/takeaway)
    weekend: float
    holiday: float  # public holiday on a weekday (not applied on weekends)
    feast: float
    party: float
    cricket: float  # multiplier at full evening exposure
    ramadan: float


SEGMENTS = (
    Segment("families", 0.26, 0.75, weekend=2.10, holiday=1.20, feast=1.15, party=1.05, cricket=0.90, ramadan=0.90),
    Segment("students", 0.18, 0.35, weekend=0.95, holiday=0.90, feast=0.95, party=1.05, cricket=1.10, ramadan=0.90),
    Segment("office_lunch", 0.30, 0.45, weekend=0.35, holiday=0.25, feast=1.00, party=0.95, cricket=1.00, ramadan=0.55),
    Segment("late_night", 0.26, 0.30, weekend=1.60, holiday=1.05, feast=1.00, party=1.70, cricket=1.30, ramadan=1.15),
    # only exists in Ramadan (share applies to the base volume on those days)
    Segment("iftar_crowd", 0.40, 0.60, weekend=1.20, holiday=1.00, feast=1.00, party=1.00, cricket=0.90, ramadan=1.00),
)
RAMADAN_ONLY = {"iftar_crowd"}

# weekday-average biryani portions/day at each outlet (assumed)
BASE_PORTIONS = {"hyd-banjara": 520.0, "hyd-gachibowli": 480.0, "hyd-tolichowki": 400.0,
                 "hyd-kondapur": 360.0, "dubai-karama": 300.0}
DEFAULT_BASE = 400.0
CAPACITY_FACTOR = 1.35  # kitchen can make at most 1.35 x base per day (assumed)
LOCATION_TILT = {"dubai": {"students": 0.5, "families": 1.2}}  # segment share tilt per city (assumed)

# weather response
RAIN_SATURATION_MM = 15.0
RAIN_DINE_IN_LOSS = 0.30  # dine-in falls up to 30% at >=15mm
RAIN_DELIVERY_GAIN = 0.10  # delivery rises up to 10%
HOT_ABOVE_C, HOT_LOSS_PER_C = 33.0, 0.010
COOL_BELOW_C, COOL_GAIN_PER_C = 26.0, 0.006
TEMP_MULT_BOUNDS = (0.85, 1.10)

# rule agents
COMPETITOR_PROMO_DELIVERY_MULT = 0.92
SUPPLIER_DELAY_CAPACITY_MULT = 0.70

# cricket: evening exposure = clamp((start_hour_ist - 12) / 7, 0, 1); 19:00 -> 1.0, 14:00 -> 0.29, 09:30 -> 0
CRICKET_EXPOSURE_FROM_HOUR, CRICKET_EXPOSURE_SPAN = 12.0, 7.0

# uncertainty
SIGMA_COMMON = 0.07  # day-level unexplained shock
SIGMA_SEGMENT = 0.05
SIGMA_PER_ASSUMED = 0.08  # extra common sigma x (1 - real share of drivers)

# kitchen economics
PORTION_KG = 0.45
RICE_KG_PER_PORTION, ONION_KG_PER_PORTION, OTHER_INR_PER_PORTION = 0.15, 0.10, 70.0

MIN_EFFECT = 0.003  # a driver counts as "used" if it moves total demand by >= 0.3%
