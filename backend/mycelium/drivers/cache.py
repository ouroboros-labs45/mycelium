"""Where cached real driver data lives. Everything reads from the cache; only `fetch` touches the network.

Cache dir: backend/data/drivers (override with MYCELIUM_DRIVER_CACHE). Small JSON/CSV, committed so the
demo is reproducible offline.
"""

from __future__ import annotations

import json
import os
from pathlib import Path


def cache_dir() -> Path:
    env = os.environ.get("MYCELIUM_DRIVER_CACHE")
    return Path(env) if env else Path(__file__).resolve().parents[2] / "data" / "drivers"


def load_json(name: str, directory: Path | None = None) -> dict | None:
    """Read a cache file; None when it does not exist (callers then fall back to labelled assumptions)."""
    path = (directory or cache_dir()) / name
    if not path.exists():
        return None
    return json.loads(path.read_text())


def write_json(name: str, data: dict, directory: Path | None = None) -> Path:
    d = directory or cache_dir()
    d.mkdir(parents=True, exist_ok=True)
    path = d / name
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
    return path


LOCATIONS = {
    "hyderabad": {"lat": 17.385, "lon": 78.4867, "country": "IN"},
    "dubai": {"lat": 25.2048, "lon": 55.2708, "country": "AE"},
}


def location_of_outlet(outlet_id: str) -> str:
    """'hyd-banjara' -> 'hyderabad', 'dubai-karama' -> 'dubai'. Unknown ids default to hyderabad."""
    return "dubai" if outlet_id.lower().startswith("dubai") else "hyderabad"
