"""Plain-language profile of one business: the words the front page uses for its helpers, work and branches.

A profile is data (``seed/profiles/<id>.json``), never code. A business without one still works: helpers keep
their engine names and the description falls back to the company name. Nothing here invents numbers; the
profile only says what to call things and how to phrase the one case the front page highlights.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from importlib.resources import files

from ..contracts import CompanyConfig


@dataclass(frozen=True)
class Profile:
    id: str
    name: str
    description: str
    owner: str = "the owner"
    jobs: dict[str, str] = field(default_factory=dict)  # engine cell name -> plain job name
    clusters: dict[str, str] = field(default_factory=dict)  # engine cluster label -> plain label
    branches: dict[str, dict[str, str]] = field(default_factory=dict)  # partition id -> {label, region}
    task_names: dict[str, str] = field(default_factory=dict)  # task kind -> plain phrase
    case: dict[str, str] = field(default_factory=dict)  # headline-case wording and parameter names

    def job(self, cell_name: str) -> str:
        return self.jobs.get(cell_name, cell_name)

    def cluster(self, label: str) -> str:
        return self.clusters.get(label, label.replace("_", " ").title())

    def branch(self, partition: str) -> dict[str, str]:
        return self.branches.get(partition) or {"label": "that branch", "region": "that region"}


def load_profile(business_id: str, config: CompanyConfig) -> Profile:
    path = files("mycelium.seed").joinpath("profiles", f"{business_id}.json")
    plain_name = config.name.replace(" (SYNTHETIC demo company)", "")
    if not path.is_file():
        return Profile(id=business_id, name=plain_name, description=f"{plain_name}. Synthetic demo company.")
    raw = json.loads(path.read_text())
    return Profile(id=business_id, name=raw.get("name", plain_name), description=raw.get("description", plain_name),
                   owner=raw.get("owner", "the owner"), jobs=raw.get("jobs", {}), clusters=raw.get("clusters", {}),
                   branches=raw.get("branches", {}), task_names=raw.get("task_names", {}), case=raw.get("case", {}))
