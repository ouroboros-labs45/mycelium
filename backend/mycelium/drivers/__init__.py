"""Real-driver feeds (weather, calendar, cricket, mandi) served from a small committed cache."""

from __future__ import annotations

from datetime import date

from mycelium.contracts import DriverValue

from .calendar import CalendarFeed
from .calendar import DRIVERS as CALENDAR_DRIVERS
from .cricket import DRIVER as CRICKET_DRIVER
from .cricket import CricketFeed
from .mandi import COMMODITY as MANDI_DRIVERS
from .mandi import MandiFeed
from .weather import DRIVERS as WEATHER_DRIVERS
from .weather import WeatherFeed

ALL_DRIVERS = sorted({*WEATHER_DRIVERS, *CALENDAR_DRIVERS, CRICKET_DRIVER, *MANDI_DRIVERS})


class CompositeFeed:
    """DriverFeed routing a driver name to the feed that serves it. Offline: reads the cache only."""

    def __init__(self, series: str = "forecast", directory=None):
        self.feeds = [WeatherFeed(series, directory), CalendarFeed(directory), CricketFeed(directory), MandiFeed(directory)]

    def get(self, driver: str, location: str, start: date, end: date) -> list[DriverValue]:
        for f in self.feeds:
            rows = f.get(driver, location, start, end)
            if rows:
                return rows
        return []


__all__ = ["ALL_DRIVERS", "CompositeFeed", "WeatherFeed", "CalendarFeed", "CricketFeed", "MandiFeed"]
