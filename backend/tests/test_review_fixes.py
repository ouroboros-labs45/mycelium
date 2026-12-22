"""Regression tests for friend-a's review of evolution/ + organism (PR #1 review, findings 1, 2, 2b, 3a, 3b)."""

import asyncio

import pytest

from mycelium.contracts.cell import Autonomy, CellStatus
from mycelium.contracts.common import new_id
from mycelium.contracts.decision import ApprovalStatus
from mycelium.contracts.evolution import EvolutionKind, EvolutionStatus
from mycelium.demo.federation import run_federation
from mycelium.demo.procurement import run_scenario, run_week
from mycelium.evolution import OrgEvolution
from mycelium.evolution import engine as engine_mod
from mycelium.runtime.bootstrap import bootstrap
from mycelium.seed import load_company


def _org(path=":memory:"):
    return bootstrap(load_company(), str(path))


def test_1_split_only_considers_runtimes_that_understand_scoped_caps(monkeypatch):
    org = _org()
    seen = []
    real = engine_mod.split_v1

    def spy(**kw):
        seen.append(kw["cell"].id)
        return real(**kw)

    monkeypatch.setattr(engine_mod, "split_v1", spy)
    OrgEvolution(org).evaluate()
    kinds = {org.runtimes[c].kind for c in seen}
    assert kinds and kinds <= {"procurement_haggler", "hotels_desk"}
    assert "cell_payout_reconciler" not in seen and "cell_prep_forecaster" not in seen


def test_2_split_children_start_at_suggest_even_if_seed_default_is_higher():
    org = _org()
    cfg = org.config
    # owner had delegated the base capability; children must still start at SUGGEST (spec §8)
    org.set_dial("cell_procurement_haggler", "procurement.counter_offer", Autonomy.APPROVE)
    cfg.autonomy_defaults["procurement.counter_offer"] = int(Autonomy.AUTO)
    asyncio.run(run_scenario(org, weeks=2))
    [rec] = [r for r in OrgEvolution(org).records() if r.kind == EvolutionKind.SPLIT]
    for cid in rec.result_cell_ids:
        child = org.cells[cid]
        assert child.capabilities and all(child.dial(c) == Autonomy.SUGGEST for c in child.capabilities)


def test_2b_federated_clone_gets_only_moved_capabilities_at_record_level(tmp_path):
    org = _org(tmp_path / "f.db")
    _, fed, _ = asyncio.run(run_federation(org))
    rec = asyncio.run(OrgEvolution(org).approve(fed.id))
    local = org.cells[rec.result_cell_ids[0]]
    moved = {c.capability.split("@", 1)[0]: c.to_level for c in rec.control_changes}
    assert set(moved) <= set(local.capabilities)
    # explicit dials from the record; anything not moved starts at SUGGEST, never at the seed default
    assert set(local.autonomy) == set(local.capabilities)
    assert all(local.dial(c) == moved.get(c, Autonomy.SUGGEST) for c in local.capabilities)


def test_3a_approving_a_pending_action_of_a_retired_cell_does_not_execute():
    org = _org()
    asyncio.run(run_week(org, 0))
    done = org.ledger.list(org.config.id, cell_id="cell_procurement_haggler")
    assert done  # the owner sim resolved them; re-open one as a pending proposal
    pending = [done[0].model_copy(update={"id": new_id("dec"), "approval_status": ApprovalStatus.PENDING,
                                          "approved_by": None, "resolved_at": None})]
    org.ledger.put(pending[0])
    org.update_cell("cell_procurement_haggler", status=CellStatus.RETIRED)
    rec = asyncio.run(org.approve(pending[0].id))
    assert rec.approval_status == ApprovalStatus.DENIED
    assert any("recheck on approve" in r for r in rec.policy.reasons)
    with pytest.raises(ValueError):  # resolved: can't be approved again
        asyncio.run(org.approve(pending[0].id))


def _proposed_copy(evo: OrgEvolution, rec):
    copy = rec.model_copy(update={"id": new_id("evo"), "status": EvolutionStatus.PROPOSED, "applied_at": None,
                                  "result_cell_ids": [], "approved_by": None})
    return evo._save(copy)


def test_3b_evolution_proposals_can_be_rejected_and_stale_ones_are_not_applied():
    org = _org()
    asyncio.run(run_scenario(org, weeks=2))
    evo = OrgEvolution(org)
    [split] = [r for r in evo.records() if r.kind == EvolutionKind.SPLIT]
    a = _proposed_copy(evo, split)
    out = evo.reject(a.id, reason="not now")
    assert out.status == EvolutionStatus.REJECTED and "not now" in out.reason
    with pytest.raises(ValueError):
        evo.reject(a.id)
    b = _proposed_copy(evo, split)
    org.update_cell(split.subject_cell_ids[0], status=CellStatus.RETIRED)
    n_cells = len(org.cells)
    with pytest.raises(ValueError, match="stale"):
        asyncio.run(evo.approve(b.id))
    assert evo.get(b.id).status == EvolutionStatus.REJECTED and len(org.cells) == n_cells


def test_4_worker_cap_counts_proposals_made_earlier_in_the_same_run(tmp_path, monkeypatch):
    org = _org(tmp_path / "c.db")
    asyncio.run(run_federation(org))  # leaves residency denials for a federation proposal
    seen = {}
    real_fed = engine_mod.federate_v1

    def fake_split(**kw):
        seen["split"] = kw["pending_cells"]
        return __import__("types").SimpleNamespace(kind=EvolutionKind.SPLIT, subject_cell_ids=[kw["cell"].id])

    def spy_fed(**kw):
        seen.setdefault("fed", kw["pending_cells"])
        return real_fed(**kw)

    monkeypatch.setattr(engine_mod, "split_v1", fake_split)
    monkeypatch.setattr(engine_mod, "federate_v1", spy_fed)
    OrgEvolution(org).evaluate()
    assert seen["split"] == 0 and seen["fed"] == 2  # the earlier split's two children count against the cap


def test_reject_route_default_reason_is_not_revert(tmp_path):
    from fastapi.testclient import TestClient
    from mycelium.api.app import create_app
    org = _org(tmp_path / "r.db")
    asyncio.run(run_scenario(org, weeks=2))
    evo = OrgEvolution(org)
    [split] = [r for r in evo.records() if r.kind == EvolutionKind.SPLIT]
    rec = _proposed_copy(evo, split)
    org.close()
    with TestClient(create_app(str(tmp_path / "r.db"))) as c:
        out = c.post(f"/api/evolution/{rec.id}/reject", json={}).json()
    assert out["status"] == "rejected" and "reverted" not in out["reason"] and "rejected" in out["reason"]
