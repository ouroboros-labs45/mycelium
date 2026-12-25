"""Ground-truth demand process parameters. Deliberately NOT the world engine's: different functional form
(log-linear negative binomial, per-day-of-week table, log-rain, quadratic temperature) and different numbers.
Never import mycelium.world from here."""

# outlet -> log-linear intercept expressed as portions/day on an average (Mon-Thu) day
LEVEL = {"hyd-banjara": 505.0, "hyd-gachibowli": 505.0, "hyd-tolichowki": 365.0, "hyd-kondapur": 345.0,
         "dubai-karama": 315.0}
DEFAULT_LEVEL = 380.0

# day-of-week multipliers, Monday=0 ... Sunday=6
DOW = {"hyderabad": (0.93, 0.90, 0.94, 0.98, 1.12, 1.30, 1.38),
       "dubai": (0.92, 0.95, 0.97, 1.00, 1.18, 1.28, 1.12)}

BETA_LOG_RAIN = -0.060  # x ln(1 + rain_mm)
BETA_TEMP_QUAD = -0.0009  # x (tmax - 29)^2
TEMP_OPT_C = 29.0
FEAST, PARTY, HOLIDAY_WEEKDAY, RAMADAN = 0.20, 0.10, -0.04, 0.12  # additive in log space
CRICKET_NIGHT, CRICKET_DAY_NIGHT = 0.06, 0.02  # evening start (>=17h IST), afternoon start
NB_DISPERSION = 55.0  # NB size r: var = mu + mu^2 / r

# external shocks (probability per outlet-day, log effect)
P_PLATFORM_OUTAGE, EFFECT_PLATFORM_OUTAGE = 0.04, -0.22
P_LOCAL_EVENT, EFFECT_LOCAL_EVENT = 0.03, 0.18
HEAVY_RAIN_MM, EFFECT_HEAVY_RAIN = 8.0, -0.10

PORTION_KG = 0.43


# ======================================================================================================
# decision_type 'price.change'. A DIFFERENT process from the world engine's constant-elasticity segment
# model: two customer pools (app browsers vs regulars), a competitor REFERENCE price, a tolerance band
# (price noticed only above it), a steeper cliff beyond a kink, and a capped, weaker response to cuts.
# Separate numbers on purpose; the Referee should be able to catch the sim being wrong.
# ======================================================================================================
# order is the price.change item_index convention (index into this tuple); a test checks it against the sim's
PRICE_ITEMS = ("chicken_dum", "mutton_dum", "veg_biryani", "double_ka_meetha", "mirchi_ka_salan")
# id -> (menu price INR, reference price INR = what comparable listings nearby charge, mix of biryani volume or
#        attach rate for sides, is_side, rice_kg, onion_kg, other_inr per portion)
PRICE_ITEM = {
    "chicken_dum": (329.0, 322.0, 0.55, False, 0.14, 0.11, 74.0),
    "mutton_dum": (449.0, 459.0, 0.27, False, 0.14, 0.11, 158.0),
    "veg_biryani": (279.0, 272.0, 0.18, False, 0.15, 0.13, 41.0),
    "double_ka_meetha": (119.0, 118.0, 0.26, True, 0.0, 0.0, 37.0),
    "mirchi_ka_salan": (79.0, 82.0, 0.32, True, 0.0, 0.06, 22.0),
}
# pool: (share of demand, tolerance above reference (log), slope beyond it, kink above reference (log),
#        extra slope beyond the kink, gain per log-point below the band, cap on that gain (log-points))
PRICE_POOLS = {
    "app_browsers": (0.68, 0.030, 2.6, 0.12, 1.2, 1.5, 0.12),
    "regulars": (0.32, 0.100, 1.0, 0.22, 1.6, 0.5, 0.10),
}
BAND_BELOW_REF = 0.02  # priced this far under the reference before customers notice a bargain
PROMO_TOLERANCE_CUT = 0.02  # a rival promo narrows the app pool's tolerance band by this much
PROMO_APP_DEMAND_MULT = 0.93  # ...and takes this share of the app pool
P_COMPETITOR_PROMO = 0.06  # per outlet-day (forced on by knob competitor_promo=1)
SIGMA_ITEM_MIX = 0.06  # daily wobble of an item's share of the day
DEFAULT_ONION_INR_KG, DEFAULT_RICE_INR_KG = 24.0, 50.0  # only if the mandi feed has no row
MAX_ABS_PRICE_DELTA_PCT = 30.0
