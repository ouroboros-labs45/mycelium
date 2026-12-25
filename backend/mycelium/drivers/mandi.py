"""Mandi prices (Agmarknet via data.gov.in).

data.gov.in requires an API key (checked 2026-12-22: HTTP 400 'Authorization field missing' without one).
So: `fetch_agmarknet()` only runs when env DATA_GOV_IN_KEY is set (never commit a key) and appends rows to
data/drivers/mandi_hyderabad.csv. `MandiFeed` serves real=True prices from that CSV; with no CSV row for a
day it serves ASSUMED prices (real=False, labelled). Dubai has no Agmarknet analogue: no rows (caller assumes).
"""

from __future__ import annotations

import csv
import json
import os
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta

from mycelium.contracts import DriverKind, DriverValue

from .cache import cache_dir

RESOURCE = "9ef84268-d588-465a-a308-a864a43d0070"  # "Current Daily Price of Various Commodities from Various Markets (Mandi)"
URL = f"https://api.data.gov.in/resource/{RESOURCE}"
CSV_NAME = "mandi_hyderabad.csv"
FIELDS = ["date", "commodity", "market", "modal_inr_per_quintal", "source_ref"]
COMMODITY = {"agmarknet.onion": "Onion", "agmarknet.rice": "Rice"}
MAX_STALE_DAYS = 7
# ASSUMED placeholders (INR/kg), NOT sourced. Replaced by real rows once DATA_GOV_IN_KEY has been used.
ASSUMED_INR_PER_KG = {"agmarknet.onion": 25.0, "agmarknet.rice": 48.0}


def parse_agmarknet(payload: dict, retrieved: date) -> list[dict]:
    """data.gov.in JSON -> CSV rows. arrival_date is dd/mm/yyyy, prices are INR per quintal."""
    rows = []
    for r in payload.get("records", []):
        try:
            day = datetime.strptime(r["arrival_date"], "%d/%m/%Y").date()
            modal = float(r["modal_price"])
        except (KeyError, ValueError):
            continue
        rows.append({"date": day.isoformat(), "commodity": r["commodity"], "market": r.get("market", ""),
                     "modal_inr_per_quintal": modal,
                     "source_ref": f"data.gov.in/resource/{RESOURCE} (Agmarknet, Govt. of India, OGDL), retrieved {retrieved}"})
    return rows


def fetch_agmarknet(today: date | None = None, directory=None) -> int | None:
    """Network. Returns rows appended, or None when DATA_GOV_IN_KEY is not set (nothing is fetched)."""
    key = os.environ.get("DATA_GOV_IN_KEY")
    if not key:
        return None
    today = today or date.today()
    added = 0
    path = (directory or cache_dir()) / CSV_NAME
    have = {(r["date"], r["commodity"], r["market"]) for r in _read(path)}
    path.parent.mkdir(parents=True, exist_ok=True)
    for commodity in COMMODITY.values():
        q = urllib.parse.urlencode({"api-key": key, "format": "json", "limit": 50,
                                    "filters[state]": "Telangana", "filters[commodity]": commodity})
        with urllib.request.urlopen(f"{URL}?{q}", timeout=30) as resp:  # noqa: S310
            rows = [r for r in parse_agmarknet(json.loads(resp.read()), today)
                    if (r["date"], r["commodity"], r["market"]) not in have]
        new = not path.exists()
        with path.open("a", newline="") as f:
            w = csv.DictWriter(f, FIELDS)
            if new:
                w.writeheader()
            w.writerows(rows)
        added += len(rows)
    return added


def _read(path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


class MandiFeed:
    def __init__(self, directory=None):
        self.directory = directory

    def get(self, driver: str, location: str, start: date, end: date) -> list[DriverValue]:
        if driver not in COMMODITY or location != "hyderabad":
            return []
        commodity = COMMODITY[driver]
        rows = sorted((r for r in _read((self.directory or cache_dir()) / CSV_NAME)
                       if r["commodity"].lower().startswith(commodity.lower())), key=lambda r: r["date"])
        out, d = [], start
        while d <= end:
            prior = [r for r in rows if date.fromisoformat(r["date"]) <= d
                     and (d - date.fromisoformat(r["date"])).days <= MAX_STALE_DAYS]
            if prior:
                r = prior[-1]
                out.append(DriverValue(driver=driver, kind=DriverKind.MANDI_PRICE, location=location, day=d,
                                       value=round(float(r["modal_inr_per_quintal"]) / 100, 2), unit="INR/kg",
                                       real=True, source_ref=f"{r['source_ref']}; market {r['market']}, price date {r['date']}"))
            else:
                out.append(DriverValue(driver=driver, kind=DriverKind.MANDI_PRICE, location=location, day=d,
                                       value=ASSUMED_INR_PER_KG[driver], unit="INR/kg", real=False,
                                       source_ref="ASSUMED placeholder, not sourced (Agmarknet needs DATA_GOV_IN_KEY; "
                                                  "run `python -m mycelium.drivers.fetch agmarknet`)"))
            d += timedelta(days=1)
        return out
