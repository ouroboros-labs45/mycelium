"""Cricket driver: India men's international fixtures (hand-curated in data/drivers/cricket.json).

value = match start hour in IST (19.0 night T20I, 14.0 day/night ODI), 0.0 when there is no match that day.
Days outside the checked fixture window report 0.0 with real=False.
"""

from __future__ import annotations

from datetime import date, timedelta

from mycelium.contracts import DriverKind, DriverValue

from .cache import load_json

DRIVER = "cricket.ind_match"


class CricketFeed:
    def __init__(self, directory=None):
        self.directory = directory

    def get(self, driver: str, location: str, start: date, end: date) -> list[DriverValue]:
        if driver != DRIVER:
            return []
        data = load_json("cricket.json", self.directory)
        cov = (date.fromisoformat(data["coverage_start"]), date.fromisoformat(data["coverage_end"])) if data else None
        by_day = {m["date"]: m for m in (data or {}).get("matches", [])}
        out, d = [], start
        while d <= end:
            m = by_day.get(d.isoformat())
            if m:
                dv = dict(value=m["start_hour_ist"], real=m["real"], source_ref=f"{m['label']} at {m['venue']}: {m['source']}")
            elif cov and cov[0] <= d <= cov[1]:
                dv = dict(value=0.0, real=True, source_ref=f"no India men's international listed (fixtures checked {cov[0]}..{cov[1]})")
            else:
                dv = dict(value=0.0, real=False, source_ref="outside checked fixture window: assumed no match, not verified")
            out.append(DriverValue(driver=DRIVER, kind=DriverKind.CRICKET, location=location, day=d,
                                   unit="start_hour_ist", **dv))
            d += timedelta(days=1)
        return out
