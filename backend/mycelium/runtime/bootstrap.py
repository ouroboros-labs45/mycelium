"""Day-0 organism per seed company. Each company id has a plan (which cells exist on day 0); the engine is shared."""

from __future__ import annotations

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


def bootstrap(config: CompanyConfig, db_path: str | Path = ":memory:", *, sim_start: datetime | None = None,
              world=None) -> Organism:
    """Open (or create) the organism. Idempotent: on restart the persisted cells are reused."""
    org = Organism(config, db_path, sim_start=sim_start, world=world)
    if org.cell_by_kind("orchestrator") is None:
        orch = org.spawn_cell("orchestrator", name="Orchestrator", role=CellRole.ORCHESTRATOR,
                              partition_id="global", capabilities=["org.route"], cell_id="cell_orchestrator")
    else:
        orch = org.cell_by_kind("orchestrator")
    from . import plan_umrah  # noqa: F401  (registers its plan)
    if config.id in PLANS:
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


@plan("co_dum_pukht_demo")
def _biryani(org: Organism, orch) -> None:
    if org.cell_by_kind("payout_reconciler") is None:
        org.spawn_cell("payout_reconciler", name="Payout Reconciler", role=CellRole.WORKER,
                       partition_id="dept:finance", parent_id=orch.id, cell_id="cell_payout_reconciler",
                       capabilities=["payout.reconcile", "payout.raise_dispute"])
    if org.cell_by_kind("prep_forecaster") is None:
        org.spawn_cell("prep_forecaster", name="Prep Forecaster", role=CellRole.WORKER,
                       partition_id="dept:kitchen", parent_id=orch.id, cell_id="cell_prep_forecaster",
                       capabilities=["prep.set_quantities"])
    if "cell_procurement_haggler" not in org.cells:  # after a SPLIT it lives on as a dept head
        org.spawn_cell("procurement_haggler", name="Procurement Haggler", role=CellRole.WORKER,
                       partition_id="dept:procurement", parent_id=orch.id, cell_id="cell_procurement_haggler",
                       capabilities=["procurement.counter_offer"])
    if org.cell_by_kind("council") is None:
        org.spawn_cell("council", name="Council", role=CellRole.COUNCIL, partition_id="dept:finance",
                       parent_id=orch.id, cell_id="cell_council", capabilities=["pricing.change_price"])
    if org.cell_by_kind("udhaar") is None:
        org.spawn_cell("udhaar", name="Udhaar", role=CellRole.WORKER, partition_id="dept:finance",
                       parent_id=orch.id, cell_id="cell_udhaar",
                       capabilities=["udhaar.send_reminder", "udhaar.hold_credit", "udhaar.summary"])
    if org.cell_by_kind("ratings_sleuth") is None:
        org.spawn_cell("ratings_sleuth", name="Ratings Sleuth", role=CellRole.WORKER, partition_id="dept:customer",
                       parent_id=orch.id, cell_id="cell_ratings_sleuth", capabilities=["ratings.report", "ratings.reply"])
    if "cell_dubai_compliance" not in org.cells:
        org.spawn_cell("dubai_compliance", name="Dubai Compliance", role=CellRole.WORKER,
                       partition_id="branch:dubai-karama", parent_id=orch.id, cell_id="cell_dubai_compliance",
                       capabilities=["compliance.vat_return", "compliance.fix_issue"])
