"""Calendar drivers: weekday/weekend, festivals + holidays, Ramadan. Hand-curated in data/drivers/calendar.json.

Each festival carries its own source note and `real` flag. Days outside the curated coverage window are
reported as value 0 with real=False (we do not know), never as a confident 'nothing happening'.
"""

from __future__ import annotations

from datetime import date, timedelta

from mycelium.contracts import DriverKind, DriverValue

from .cache import load_json

# driver name -> festival `effect` it reports
EFFECT_DRIVERS = {"calendar.feast": "feast", "calendar.party": "party", "calendar.holiday": "holiday"}
DRIVERS = {"calendar.weekend", "calendar.public_holiday", "ramadan.day", *EFFECT_DRIVERS}


class CalendarFeed:
    def __init__(self, directory=None):
        self.directory = directory

    def get(self, driver: str, location: str, start: date, end: date) -> list[DriverValue]:
        if driver not in DRIVERS:
            return []
        out, d = [], start
        data = load_json("calendar.json", self.directory) or {}
        cov = (date.fromisoformat(data["coverage_start"]), date.fromisoformat(data["coverage_end"])) if data else None
        while d <= end:
            out.append(self._one(driver, location, d, data, cov))
            d += timedelta(days=1)
        return out

    def _one(self, driver, location, d: date, data: dict, cov) -> DriverValue:
        def dv(value, unit, real, ref, kind=DriverKind.FESTIVAL):
            return DriverValue(driver=driver, kind=kind, location=location, day=d, value=float(value), unit=unit,
                               real=real, source_ref=ref)

        if driver == "calendar.weekend":  # pure arithmetic on the date; Sat/Sun in both India and the UAE since 2022
            return dv(d.weekday() >= 5, "flag", True, "computed from the date (Sat/Sun)")
        in_cov = bool(cov) and cov[0] <= d <= cov[1]
        miss = "outside curated calendar coverage: assumed nothing, not verified"
        if driver == "ramadan.day":
            for r in (data or {}).get("ramadan", []):
                if r["location"] == location and r["start"] <= d.isoformat() <= r["end"]:
                    return dv(1, "flag", r["real"], r["source"], DriverKind.RAMADAN)
            return dv(0, "flag", in_cov, "no Ramadan window covers this day" if in_cov else miss, DriverKind.RAMADAN)
        hits = [f for f in (data or {}).get("festivals", [])
                if f["date"] == d.isoformat() and location in f["locations"]]
        if driver == "calendar.public_holiday":
            hits = [f for f in hits if f["public_holiday"]]
        else:
            hits = [f for f in hits if f["effect"] == EFFECT_DRIVERS[driver]]
        if hits:
            f = hits[0]
            return dv(1, "flag", f["real"], f"{f['name']}: {f['source']}")
        return dv(0, "flag", in_cov, "no festival/holiday listed for this day" if in_cov else miss)
