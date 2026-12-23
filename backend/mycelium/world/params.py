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


# ======================================================================================================
# decision_type 'price.change'. EVERY number below is ASSUMED (no sales history exists to fit elasticities
# on) and is echoed into SimulationResult.assumptions. Constant-elasticity response: q = q0 * (1+d)^eps.
# ======================================================================================================
@dataclass(frozen=True)
class MenuItem:
    id: str
    label: str  # the name on the synthetic menu (mirrors mycelium.synth.orders.MENU; a test guards drift)
    price_inr: float
    share: float  # of Hyderabad biryani volume (biryani group) OR attach rate per biryani portion (sides)
    group: str  # "biryani" items substitute for each other; "side" items do not
    elasticity_mult: float  # item factor on every segment elasticity
    rice_kg: float
    onion_kg: float
    other_inr: float  # protein, spices, packaging... per portion (chicken keeps the prep model's 70)
    why: str


# the knob is numeric (SimDecision.knobs is dict[str, float]): item is passed as the index into this tuple
ITEMS = (
    MenuItem("chicken_dum", "Chicken Dum Biryani", 329.0, 0.52, "biryani", 1.00, 0.15, 0.10, 70.0,
             "the default order and the price anchor of the menu: reference elasticity"),
    MenuItem("mutton_dum", "Mutton Dum Biryani", 449.0, 0.28, "biryani", 0.85, 0.15, 0.10, 150.0,
             "premium, occasion-led buyers: a little less price-sensitive; mutton costs ~2x chicken"),
    MenuItem("veg_biryani", "Veg Dum Biryani", 279.0, 0.20, "biryani", 1.10, 0.15, 0.12, 38.0,
             "cheapest rice dish, students and lunch crowd: a little more sensitive"),
    MenuItem("double_ka_meetha", "Double Ka Meetha", 119.0, 0.30, "side", 1.30, 0.0, 0.0, 34.0,
             "impulse add-on: easy to skip, so the most elastic item"),
    MenuItem("mirchi_ka_salan", "Mirchi Ka Salan", 79.0, 0.28, "side", 1.20, 0.0, 0.05, 20.0,
             "side order: easy to skip when the bill goes up"),
)
ITEM_IDS = tuple(i.id for i in ITEMS)

# own-price elasticity of demand by segment for the reference item (chicken_dum), at the baseline price
SEGMENT_ELASTICITY = {
    "students": -2.0,  # pocket-money buyers, compare Swiggy/Zomato listings, switch dish or place readily
    "families": -1.1,  # sit-down meals, price matters but occasion matters more
    "late_night": -1.0,  # cravings after a match/party: moderate
    "office_lunch": -0.5,  # employer-subsidised / habitual lunch, sticky
    "iftar_crowd": -0.4,  # fixed-time breaking-of-fast meal: low sensitivity, and only exists in Ramadan
}
# on feast / Ramadan days buyers are less price-sensitive (multiplies |elasticity|; students unchanged)
FESTIVAL_ELASTICITY_MULT = {"families": 0.80, "iftar_crowd": 0.70, "late_night": 0.90}
DELIVERY_ELASTICITY_MULT = 1.20  # the app shows rivals one swipe away: delivery customers compare more
PROMO_DELIVERY_ELASTICITY_MULT = 1.25  # with a competitor promo live, delivery customers switch more readily
RECAPTURE_SHARE = 0.30  # share of an item's lost (gained) portions that move to (come from) the other biryanis
SIGMA_ELASTICITY = 0.25  # sd of the per-run multiplier on elasticities: nobody knows them, so runs disagree
ASSUMED_ELASTICITY_CONFIDENCE = 0.80  # confidence x0.8: elasticities are assumed, not fitted
EXTRAPOLATION_PENALTY = 0.50  # confidence x (1 - 0.5 * (|delta|/30)^1.5): bigger moves leave what we can judge
MAX_ABS_PRICE_DELTA_PCT = 30.0


# ======================================================================================================
# calibration (see world/calibration.py, docs/research/calibration.md)
# ======================================================================================================
# "v0.1" = outlet bias + weekday effect. "v0.2" adds a location x weekday effect (Dubai and Hyderabad run different
# weekly shapes: the engine's weekend flag is Sat/Sun everywhere). v0.1 stays the default so it is reproducible;
# pass version="v0.2" to fit_calibration / use make_calibration to opt in.
CALIBRATION_VERSION = "v0.1"
CALIBRATION_VERSIONS = ("v0.1", "v0.2", "v0.3")
K_LOCATION_WEEKDAY = 20.0  # pseudo-observations pulling a location x weekday effect toward 0 (min validation MAE of {5,10,20,40})

# v0.3: the ENGINE's weekend is local. Derived from the location's country (drivers.cache.LOCATIONS, the same config the
# seed's branch residency IN/UAE mirrors), not from outlet ids. Mon=0 .. Sun=6. UAE private sector / restaurants peak Fri+Sat.
# Opt-in: SegmentDemandWorld(local_weekend=True); the default engine keeps Sat/Sun everywhere (v0.1/v0.2 reproducible).
WEEKEND_DAYS_BY_COUNTRY = {"IN": (5, 6), "AE": (4, 5)}
DEFAULT_WEEKEND_DAYS = (5, 6)


def weekend_days(location: str) -> tuple[int, ...]:
    from mycelium.drivers.cache import LOCATIONS  # late: params stays import-light
    return WEEKEND_DAYS_BY_COUNTRY.get(LOCATIONS.get(location, {}).get("country", ""), DEFAULT_WEEKEND_DAYS)
