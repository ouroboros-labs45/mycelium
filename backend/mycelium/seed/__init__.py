"""Synthetic seed companies (clearly labelled synthetic in the UI).

The same engine runs any business: pick one with MYCELIUM_SEED (default "biryani").
"""

import os
from importlib.resources import files
from pathlib import Path

from mycelium.contracts import CompanyConfig

SEEDS: dict[str, str] = {"biryani": "company.json", "umrah": "umrah.json"}
DEFAULT_SEED = "biryani"
_SKIP = {"company.json", "umrah.json"}


def _extra_dir() -> Path | None:
    d = os.environ.get("MYCELIUM_SEED_DIR")
    return Path(d) if d else None


def discover() -> dict[str, Path | None]:
    """name -> external file (None = packaged). A business added by config only is a ``<name>.json`` company file in
    seed/ (or in MYCELIUM_SEED_DIR) with a profile ``profiles/<name>.json`` beside it; no registry edit."""
    found: dict[str, Path | None] = {k: None for k in SEEDS}
    folders = [Path(str(files(__package__)))] + ([_extra_dir()] if _extra_dir() else [])
    for folder in folders:
        for f in sorted(folder.glob("*.json")):
            if f.name not in _SKIP and (folder / "profiles" / f.name).is_file():
                found[f.stem] = None if folder == folders[0] else f
    return found


def seed_names() -> list[str]:
    return list(discover())


def profile_text(name: str) -> str | None:
    """The raw profile JSON for a business (packaged, or from MYCELIUM_SEED_DIR), if there is one."""
    for folder in [_extra_dir(), Path(str(files(__package__)))]:
        if folder and (folder / "profiles" / f"{name}.json").is_file():
            return (folder / "profiles" / f"{name}.json").read_text()
    return None


def declared(company_id: str) -> tuple[str, dict] | None:
    """(business name, profile dict) of the business whose company file has this id, if it has a profile."""
    import json
    for name in discover():
        text = profile_text(name)
        if text and load_company(name).id == company_id:
            return name, json.loads(text)
    return None


def load_company(name: str | None = None) -> CompanyConfig:
    name = name or os.environ.get("MYCELIUM_SEED", DEFAULT_SEED)
    if name in SEEDS:
        return CompanyConfig.model_validate_json(files(__package__).joinpath(SEEDS[name]).read_text())
    found = discover()
    if name not in found:
        raise ValueError(f"unknown seed {name!r}; choose one of {sorted(found)}")
    path = found[name] or Path(str(files(__package__))) / f"{name}.json"
    return CompanyConfig.model_validate_json(path.read_text())
