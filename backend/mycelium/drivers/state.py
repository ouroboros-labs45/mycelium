"""build_state_snapshot: the sim's starting state, assembled from the cached real drivers."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

from mycelium.contracts import CompanyConfig, PartitionKind, StateSnapshot

from . import ALL_DRIVERS, CompositeFeed
from .cache import location_of_outlet

IST = timezone(timedelta(hours=5, minutes=30))


def outlet_ids(company: CompanyConfig) -> list[str]:
    """Outlet ids = branch partitions without the 'branch:' prefix (e.g. 'hyd-banjara', 'dubai-karama')."""
    return [p.id.split(":", 1)[1] for p in company.partitions if p.kind is PartitionKind.BRANCH]


def build_state_snapshot(company: CompanyConfig, day: date, horizon_days: int = 7, feed=None) -> StateSnapshot:
    """State as of 00:00 IST on `day`, with drivers for day .. day+horizon_days-1 for every outlet city.

    Per-outlet state flags the rule agents read: `competitor_promo`, `supplier_delay` (both default False,
    set True for what-ifs). `feed` defaults to the forecast series of the offline cache.
    """
    feed = feed or CompositeFeed("forecast")
    end = day + timedelta(days=max(horizon_days, 1) - 1)
    outlets, cities = {}, set()
    for oid in outlet_ids(company):
        city = location_of_outlet(oid)
        cities.add(city)
        outlets[oid] = {"location": city, "currency": "AED" if city == "dubai" else "INR",
                        "competitor_promo": False, "supplier_delay": False}
    drivers = [v for city in sorted(cities) for name in ALL_DRIVERS for v in feed.get(name, city, day, end)]
    return StateSnapshot(company_id=company.id, sim_time=datetime.combine(day, time(0, 0), tzinfo=IST),
                         outlets=outlets, drivers=drivers)
