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
