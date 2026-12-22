"""Synthetic seed companies (clearly labelled synthetic in the UI).

The same engine runs any business: pick one with MYCELIUM_SEED (default "biryani").
"""

import os
from importlib.resources import files

from mycelium.contracts import CompanyConfig

SEEDS: dict[str, str] = {"biryani": "company.json", "umrah": "umrah.json"}
DEFAULT_SEED = "biryani"


def load_company(name: str | None = None) -> CompanyConfig:
    name = name or os.environ.get("MYCELIUM_SEED", DEFAULT_SEED)
    if name not in SEEDS:
        raise ValueError(f"unknown seed {name!r}; choose one of {sorted(SEEDS)}")
    return CompanyConfig.model_validate_json(files(__package__).joinpath(SEEDS[name]).read_text())
