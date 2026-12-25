"""Weather driver: Open-Meteo (CC BY 4.0, no key). Daily max temp + precipitation.

Two series per city, both REAL data:
  observed  - archive API (ERA5-based reanalysis), what actually happened. Used by the ground truth.
  forecast  - historical-forecast API for past days (the forecast as it was issued) + the live forecast API
              for the next days. Used by the world engine: it decides on forecasts, not on hindsight.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from datetime import date, timedelta

from mycelium.contracts import DriverKind, DriverValue

from .cache import LOCATIONS, load_json, write_json

ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
HIST_FORECAST = "https://historical-forecast-api.open-meteo.com/v1/forecast"
FORECAST = "https://api.open-meteo.com/v1/forecast"
DAILY = "temperature_2m_max,precipitation_sum"
DRIVERS = {"weather.tmax_c": ("tmax", "C"), "weather.rain_mm": ("rain_mm", "mm")}


def _get(url: str, params: dict) -> dict:
    q = urllib.parse.urlencode(params)
    with urllib.request.urlopen(f"{url}?{q}", timeout=30) as r:  # noqa: S310 (fixed https endpoints)
        return json.loads(r.read())


def _rows(payload: dict) -> dict[str, dict]:
    d = payload["daily"]
    out = {}
    for day, t, p in zip(d["time"], d["temperature_2m_max"], d["precipitation_sum"]):
        if t is not None and p is not None:  # archive lags ~5 days: nulls are skipped, never invented
            out[day] = {"tmax": round(t, 1), "rain_mm": round(p, 1)}
    return out


def fetch_weather(location: str, today: date | None = None, past_days: int = 120, forecast_days: int = 7) -> dict:
    """Network. Download + write backend/data/drivers/weather_<location>.json. Returns the cache dict."""
    today = today or date.today()
    loc = LOCATIONS[location]
    base = {"latitude": loc["lat"], "longitude": loc["lon"], "daily": DAILY, "timezone": "auto"}
    start = today - timedelta(days=past_days)
    observed = _rows(_get(ARCHIVE, {**base, "start_date": start.isoformat(), "end_date": (today - timedelta(days=1)).isoformat()}))
    forecast = _rows(_get(HIST_FORECAST, {**base, "start_date": start.isoformat(), "end_date": (today - timedelta(days=1)).isoformat()}))
    forecast.update(_rows(_get(FORECAST, {**base, "forecast_days": forecast_days})))
    data = {
        "location": location, "lat": loc["lat"], "lon": loc["lon"], "retrieved": today.isoformat(),
        "sources": {
            "observed": f"Open-Meteo archive API {ARCHIVE} (CC BY 4.0), retrieved {today.isoformat()}",
            "forecast": f"Open-Meteo historical-forecast API {HIST_FORECAST} + forecast API {FORECAST} (CC BY 4.0), retrieved {today.isoformat()}",
        },
        "observed": observed, "forecast": forecast,
    }
    write_json(f"weather_{location}.json", data)
    return data


class WeatherFeed:
    """DriverFeed over the cache. series='forecast' (world engine) or 'observed' (ground truth)."""

    def __init__(self, series: str = "forecast", directory=None):
        assert series in ("forecast", "observed")
        self.series, self.directory = series, directory

    def get(self, driver: str, location: str, start: date, end: date) -> list[DriverValue]:
        if driver not in DRIVERS:
            return []
        field, unit = DRIVERS[driver]
        data = load_json(f"weather_{location}.json", self.directory)
        if not data:
            return []
        rows, src = data[self.series], data["sources"][self.series]
        out, d = [], start
        while d <= end:
            r = rows.get(d.isoformat())
            if r is not None:
                out.append(DriverValue(driver=driver, kind=DriverKind.WEATHER, location=location, day=d,
                                       value=r[field], unit=unit, real=True,
                                       source_ref=f"{src}; {self.series} series"))
            d += timedelta(days=1)
        return out
