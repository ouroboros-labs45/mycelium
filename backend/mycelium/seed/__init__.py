"""Synthetic seed company (clearly labelled synthetic in the UI)."""

from importlib.resources import files

from mycelium.contracts import CompanyConfig


def load_company() -> CompanyConfig:
    return CompanyConfig.model_validate_json(files(__package__).joinpath("company.json").read_text())
