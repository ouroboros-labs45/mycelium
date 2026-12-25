import asyncio

from mycelium.contracts.decision import ApprovalStatus
from mycelium.contracts.evolution import EvolutionKind, EvolutionStatus
from mycelium.demo.federation import ask_dubai_forecasts, run_federation
from mycelium.evolution import OrgEvolution
from mycelium.runtime import bootstrap
from mycelium.seed import load_company


def test_residency_denials_propose_federation_and_control_moves_after_owner_ok(tmp_path):
    db = tmp_path / "f.db"
    org = bootstrap(load_company(), db)
    denied, fed, _ = asyncio.run(run_federation(org))
    assert all(d.approval_status == ApprovalStatus.DENIED for d in denied)
    assert fed and fed.kind == EvolutionKind.FEDERATE and fed.requires_owner and fed.status == EvolutionStatus.PROPOSED
    assert "UAE" in fed.reason and set(fed.evidence_decision_ids) == {d.id for d in denied}
    assert fed.control_changes[0].capability == "prep.set_quantities@branch:dubai-karama"
    # running the window again must not propose a second federation
    org.clock.advance(hours=1)
    assert not [r for r in asyncio.run(OrgEvolution(org).run_window()) if r.kind == EvolutionKind.FEDERATE]
    org.close()

    org = bootstrap(load_company(), db)  # restart, then the owner approves
    rec = asyncio.run(OrgEvolution(org).approve(fed.id))
    local = org.cells[rec.result_cell_ids[0]]
    assert local.partition_id == "branch:dubai-karama" and rec.control_changes[0].to_cell_id == local.id
    after = asyncio.run(ask_dubai_forecasts(org, days=("2026-12-24",)))
    assert after[0].cell_id == local.id and after[0].approval_status != ApprovalStatus.DENIED
    # Hyderabad work still goes to the India cell
    hyd = asyncio.run(org.submit(__import__("mycelium.contracts", fromlist=["Task"]).Task(
        id="t_hyd", company_id=org.config.id, kind="prep.forecast", payload={"outlet_id": "hyd-banjara", "day": "2026-12-24"})))
    assert hyd[0].cell_id == "cell_prep_forecaster"
    org.close()
