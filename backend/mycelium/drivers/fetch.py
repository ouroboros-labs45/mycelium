"""Refresh the driver cache from the network: `python -m mycelium.drivers.fetch [weather|agmarknet|all]`.

Only this module (and the fetch_* functions it calls) touches the network; every feed reads the cache.
"""

from __future__ import annotations

import sys

from .cache import LOCATIONS
from .mandi import fetch_agmarknet
from .weather import fetch_weather


def main(argv: list[str]) -> int:
    what = argv[1] if len(argv) > 1 else "all"
    if what in ("weather", "all"):
        for loc in LOCATIONS:
            d = fetch_weather(loc)
            print(f"weather {loc}: {len(d['observed'])} observed days, {len(d['forecast'])} forecast days")
    if what in ("agmarknet", "all"):
        n = fetch_agmarknet()
        print("agmarknet: DATA_GOV_IN_KEY not set, skipped (prices stay assumed)" if n is None else f"agmarknet: +{n} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
