"""Day-0 organism per seed company. Each company id has a plan (which cells exist on day 0); the engine is shared."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from ..contracts.cell import CellRole
from ..contracts.config import CompanyConfig
from ..seed import declared
from .organism import Organism

PLANS: dict = {}  # company_id -> plan(org, orch); plans for other seeds register themselves (see plan_umrah)


def plan(company_id: str):
    def deco(fn):
        PLANS[company_id] = fn
        return fn
    return deco


KV_GROW = "grow_mode"  # {"on": true}: this organism started from one cell; its other helpers are dormant specs
KV_DORMANT = "dormant_specs"


def grow_requested() -> bool:
    return os.environ.get("MYCELIUM_START_FROM_ONE", "").strip().lower() in {"1", "true", "yes", "on"}


def bootstrap(config: CompanyConfig, db_path: str | Path = ":memory:", *, sim_start: datetime | None = None,
              world=None, grow: bool | None = None, specs: list[dict] | None = None) -> Organism:
    """Open (or create) the organism. Idempotent: on restart the persisted cells are reused.
    ``grow`` (default: env MYCELIUM_START_FROM_ONE, else off): day 0 is the orchestrator alone; the other helper types
    are kept as dormant specs and the first task of their kind starts them (grow.v1). A stored organism keeps its mode.
    ``specs`` overrides the helper specs for a runtime-created company (no seed file required)."""
    org = Organism(config, db_path, sim_start=sim_start, world=world)
    if org.cell_by_kind("orchestrator") is None:
        orch = org.spawn_cell("orchestrator", name="Orchestrator", role=CellRole.ORCHESTRATOR,
                              partition_id="global", capabilities=["org.route"], cell_id="cell_orchestrator")
    else:
        orch = org.cell_by_kind("orchestrator")
    from . import plan_umrah  # noqa: F401  (registers its plan)
    stored = org.kv.get(config.id, KV_GROW, None)
    if stored is None and (grow if grow is not None else grow_requested()) and len(org.cells) == 1:
        org.kv.set(config.id, KV_GROW, {"on": True})
        org.kv.set(config.id, KV_DORMANT, specs if specs is not None else specs_for(config.id))
        stored = {"on": True}
    if stored and stored.get("on"):
        return org  # the helpers come later, one task at a time
    if specs is not None:
        spawn_specs(org, orch, specs)
    elif config.id in PLANS:
        PLANS[config.id](org, orch)
    elif (decl := declared(config.id)) is not None:  # a business added by config: its day-0 team is in its profile
        declared_plan(decl[1])(org, orch)
    else:
        _biryani(org, orch)  # historical default for a company id nobody registered
    return org


def declared_plan(profile: dict):
    """Day-0 cells from the profile's ``cells`` list: {id, kind, name, role?, partition, capabilities}."""
    def run(org: Organism, orch) -> None:
        for c in profile.get("cells", []):
            if c["id"] not in org.cells:
                org.spawn_cell(c["kind"], name=c["name"], role=CellRole(c.get("role", "worker")), partition_id=c["partition"],
                               parent_id=orch.id, cell_id=c["id"], capabilities=c["capabilities"])
    return run


BIRYANI_SPECS: list[dict] = [
    {"id": "cell_payout_reconciler", "kind": "payout_reconciler", "name": "Payout Reconciler", "partition": "dept:finance",
     "capabilities": ["payout.reconcile", "payout.raise_dispute"]},
    {"id": "cell_prep_forecaster", "kind": "prep_forecaster", "name": "Prep Forecaster", "partition": "dept:kitchen",
     "capabilities": ["prep.set_quantities"]},
    {"id": "cell_procurement_haggler", "kind": "procurement_haggler", "name": "Procurement Haggler", "partition": "dept:procurement",
     "capabilities": ["procurement.counter_offer"]},
    {"id": "cell_council", "kind": "council", "name": "Council", "role": "council", "partition": "dept:finance",
     "capabilities": ["pricing.change_price"]},
    {"id": "cell_udhaar", "kind": "udhaar", "name": "Udhaar", "partition": "dept:finance",
     "capabilities": ["udhaar.send_reminder", "udhaar.hold_credit", "udhaar.summary"]},
    {"id": "cell_ratings_sleuth", "kind": "ratings_sleuth", "name": "Ratings Sleuth", "partition": "dept:customer",
     "capabilities": ["ratings.report", "ratings.reply"]},
    {"id": "cell_dubai_compliance", "kind": "dubai_compliance", "name": "Dubai Compliance", "partition": "branch:dubai-karama",
     "capabilities": ["compliance.vat_return", "compliance.fix_issue"]},
]
SPECS: dict[str, list[dict]] = {"co_dum_pukht_demo": BIRYANI_SPECS}  # company_id -> helper specs (umrah registers its own)


def specs_for(company_id: str) -> list[dict]:
    """Every helper type a business can have: {id, kind, name, role?, partition, capabilities}."""
    from . import plan_umrah  # noqa: F401  (registers its specs)
    if company_id in SPECS:
        return SPECS[company_id]
    decl = declared(company_id)
    return decl[1].get("cells", []) if decl else BIRYANI_SPECS


def spawn_spec(org: Organism, orch, spec: dict):
    return org.spawn_cell(spec["kind"], name=spec["name"], role=CellRole(spec.get("role", "worker")), partition_id=spec["partition"],
                          parent_id=orch.id, cell_id=spec["id"], capabilities=spec["capabilities"])


def spawn_specs(org: Organism, orch, specs: list[dict]) -> None:
    for spec in specs:
        if spec["id"] not in org.cells:  # after a SPLIT the parent lives on as a dept head: same id, never re-created
            spawn_spec(org, orch, spec)


@plan("co_dum_pukht_demo")
def _biryani(org: Organism, orch) -> None:
    spawn_specs(org, orch, BIRYANI_SPECS)
