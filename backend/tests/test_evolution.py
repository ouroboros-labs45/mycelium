"""First live SPLIT: the generalist Procurement Haggler splits into meat + staples specialists once the
owner keeps overriding its grade-blind counters on premium meat. Restart-safe and revertible."""

import asyncio

from fastapi.testclient import TestClient

from mycelium.api.app import create_app
from mycelium.contracts import Task
from mycelium.contracts.cell import CellRole, CellStatus
from mycelium.contracts.common import new_id
from mycelium.contracts.evolution import EvolutionKind, EvolutionStatus
from mycelium.demo.procurement import run_scenario, run_week
from mycelium.evolution import OrgEvolution
from mycelium.runtime.bootstrap import bootstrap
from mycelium.seed import load_company


def _org(path=":memory:"):
    return bootstrap(load_company(), str(path))


def test_no_split_while_generalist_is_fine():
    org = _org()
    out = asyncio.run(run_week(org, 0))
    assert out["rejected"] == 0 and out["evolution"] == []
    assert OrgEvolution(org).evaluate() == []


def test_split_fires_with_reason_checks_and_evidence(tmp_path):
    db = tmp_path / "m.db"
    org = _org(db)
    weeks = asyncio.run(run_scenario(org, weeks=3))
    assert weeks[1]["rejected"] > 0 and len(weeks[1]["evolution"]) == 1
    assert weeks[2]["rejected"] < weeks[1]["rejected"]  # specialists fixed it
    [rec] = OrgEvolution(org).records()
    assert rec.kind == EvolutionKind.SPLIT and rec.status == EvolutionStatus.APPLIED and rec.rule_id == "split.v1"
    assert all(c.passed for c in rec.checks) and {c.name for c in rec.checks} >= {
        "tasks_in_window", "top2_min_cluster_share", "quality_drop_worst_cluster", "gain_per_cost",
        "active_cells_after", "windows_since_last_restructure"}
    assert "meat" in rec.reason and "insulting" in rec.reason
    assert rec.evidence_decision_ids and rec.evidence_memory_ids and rec.metrics_after is not None
    parent = org.cells["cell_procurement_haggler"]
    assert parent.role == CellRole.DEPT_HEAD
    kids = [org.cells[c] for c in rec.result_cell_ids]
    assert sorted(k.capabilities[0] for k in kids) == ["procurement.counter_offer.meat",
                                                         "procurement.counter_offer.staples"]
    assert all(k.parent_id == parent.id and int(min(k.autonomy.values())) == 0 for k in kids)
    # restart: the org shape and the record survive, and routing goes to the specialist
    org.close()
    org2 = _org(db)
    assert org2.cells["cell_procurement_haggler"].role == CellRole.DEPT_HEAD
    assert OrgEvolution(org2).records()[0].id == rec.id
    meat_kid = next(k for k in kids if k.capabilities[0].endswith(".meat"))
    task = Task(id=new_id("task"), company_id=org2.config.id, kind="procurement.quote",
                partition_id="dept:procurement", payload={"category": "meat"})
    assert org2.route(task).id == meat_kid.id


def test_revert_restores_the_generalist():
    org = _org()
    asyncio.run(run_scenario(org, weeks=2))
    [rec] = OrgEvolution(org).records()
    rev = asyncio.run(OrgEvolution(org).revert(rec.id, "owner prefers one haggler"))
    assert rev.kind == EvolutionKind.MERGE and rev.reverts_id == rec.id
    assert OrgEvolution(org).get(rec.id).status == EvolutionStatus.REVERTED
    assert org.cells["cell_procurement_haggler"].role == CellRole.WORKER
    assert all(org.cells[c].status == CellStatus.RETIRED for c in rec.result_cell_ids)


def test_evolution_api(tmp_path):
    with TestClient(create_app(tmp_path / "a.db")) as c:
        r = c.post("/api/demo/procurement", json={"weeks": 2}).json()
        assert r["synthetic"] and len(r["weeks"]) == 2
        recs = c.get("/api/evolution").json()
        assert len(recs) == 1 and recs[0]["kind"] == "cell.split"
        assert c.post(f"/api/evolution/{recs[0]['id']}/approve").status_code == 409
        assert len(c.get("/api/org").json()["cells"]) >= 6
