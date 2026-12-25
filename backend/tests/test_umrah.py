"""Second seed: Noor Umrah Tours (SYNTHETIC). Same engine, same story button."""

import asyncio
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from mycelium.api.app import create_app
from mycelium.contracts.cell import Cell, CellRole, CellStatus, Task
from mycelium.contracts.decision import ApprovalStatus
from mycelium.contracts.evolution import (EvolutionKind, EvolutionRecord, EvolutionStatus, MetricSnapshot)
from mycelium.demo import umrah as sc
from mycelium.demo.story import run_story, story_for
from mycelium.evolution import OrgEvolution, hibernate_v1
from mycelium.runtime import bootstrap
from mycelium.seed import load_company

CID = "co_umrah_demo"


def _boot(tmp_path, name="u.db"):
    org = bootstrap(load_company("umrah"), tmp_path / name)
    from mycelium.synth.umrah import to_memory_items
    org.ingest(to_memory_items(sc.dataset(), org.config.id))
    return org


def _run(coro):
    return asyncio.run(coro)


def test_umrah_seed_loads_and_bootstraps(tmp_path):
    cfg = load_company("umrah")
    assert cfg.id == CID and cfg.evolution.retire_idle_windows == 2
    parts = {p.id: p.residency.value for p in cfg.partitions}
    assert parts["branch:makkah-ops"] == "SA" and parts["branch:hyd-office"] == "IN" and parts["dept:ops"] == "IN"
    org = bootstrap(cfg, tmp_path / "b.db")
    assert {c.id for c in org.cells.values() if c.role == CellRole.WORKER} == {
        "cell_visa_desk", "cell_hotels_desk", "cell_seasonal_sales"}
    assert story_for(org)[0][0][0] == "seed_data"
    org.close()


def test_story_runs_split_hibernate_wake_federation_and_persists(tmp_path):
    org = _boot(tmp_path)
    steps = _run(run_story(org))
    assert [s["ok"] for s in steps] == [True] * 8, steps
    recs = OrgEvolution(org).records()
    kinds = [r.kind for r in recs]
    split = next(r for r in recs if r.kind == EvolutionKind.SPLIT)
    assert split.subject_cell_ids == ["cell_hotels_desk"] and split.status == EvolutionStatus.APPLIED
    kids = [org.cells[c] for c in split.result_cell_ids]
    assert {c.name.split("· ")[1] for c in kids} == {"makkah", "madinah"}
    assert all(c.capabilities[0].startswith("hotels.negotiate_block.") for c in kids)
    hib = next(r for r in recs if r.kind == EvolutionKind.HIBERNATE)
    assert hib.requires_owner is False and hib.approved_by == "rule" and hib.status == EvolutionStatus.REVERTED
    wake = next(r for r in recs if r.kind == EvolutionKind.WAKE)
    assert wake.reverts_id == hib.id and wake.created_at > hib.created_at
    assert org.cells["cell_seasonal_sales"].status == CellStatus.ACTIVE
    fed = next(r for r in recs if r.kind == EvolutionKind.FEDERATE)
    assert fed.status == EvolutionStatus.PROPOSED and fed.requires_owner and "SA" in fed.reason
    assert kinds.count(EvolutionKind.RETIRE) == 0
    events = [e.type.value for e in org.bus.replay(CID)]
    assert "cell.hibernated" in events and "cell.split" in events
    n_dec = len(org.ledger.list(CID, limit=100000))
    org.close()

    org = bootstrap(load_company("umrah"), tmp_path / "u.db")  # restart: graph, records and story progress survive
    assert org.cells["cell_seasonal_sales"].status == CellStatus.ACTIVE
    assert len(org.cells) == 6 and all(s["skipped"] for s in _run(run_story(org)))
    assert len(org.ledger.list(CID, limit=100000)) == n_dec
    # owner approves the Saudi cell; Saudi rooming work now stays in the Kingdom
    rec = _run(OrgEvolution(org).approve(fed.id))
    local = org.cells[rec.result_cell_ids[0]]
    assert local.partition_id == "branch:makkah-ops"
    from mycelium.synth.umrah import manifest_item
    m = sc.dataset().manifests[2]
    out = _run(org.submit(Task(id="t_room", company_id=CID, kind="hotels.rooming_list", partition_id="branch:makkah-ops",
                               payload={"manifest_memory_id": manifest_item(m, CID).id, "manifest_id": m["manifest_id"],
                                        "group_id": m["group_id"], "city": m["city"], "branch_id": "makkah-ops"})))
    assert {r.cell_id for r in out} == {local.id} and all(r.approval_status != ApprovalStatus.DENIED for r in out)
    assist = next(r for r in out if r.proposed_action.kind == "hotel.request_special_assistance")
    assert assist.approval_status == ApprovalStatus.PENDING and "special_assistance" in assist.proposed_action.tags
    assert "passport" not in str(assist.proposed_action.params).lower()  # counts, never personal data
    org.close()


def test_visa_submissions_stay_with_a_person_and_issues_are_caught(tmp_path):
    org = _boot(tmp_path)
    _run(sc.run_weeks(org, 1))
    visa = [d for d in org.ledger.list(CID, cell_id="cell_visa_desk", limit=10000)]
    subs = [d for d in visa if d.proposed_action.kind == "visa.submit_application"]
    asks = [d for d in visa if d.proposed_action.kind == "visa.request_documents"]
    assert subs and all(d.approval_status == ApprovalStatus.PENDING for d in subs)
    assert asks and all(d.approval_status in (ApprovalStatus.APPROVED, ApprovalStatus.EXECUTED) for d in asks)
    org.close()


def test_saudi_data_is_sa_resident(tmp_path):
    org = _boot(tmp_path)
    sa = [m for m in org.hivemind.query("", "branch:makkah-ops", partitions=["branch:makkah-ops"], k=100, company_id=CID)]
    assert sa and all(m.residency.value == "SA" for m in sa)
    in_visible = org.hivemind.query("rooming", "dept:ops", partitions=["branch:makkah-ops"], k=100, company_id=CID)
    assert not in_visible  # an India partition cannot read SA memories
    org.close()


# ---- hibernate_v1 (pure rule) ----------------------------------------------------------------------------
NOW = datetime(2027, 3, 29)


def _cell(status="active", role=CellRole.WORKER):
    return Cell(id="c1", company_id=CID, name="Seasonal Sales", role=role, partition_id="dept:sales", status=status)


def _snap():
    return MetricSnapshot(window_start=NOW - timedelta(days=7), window_end=NOW, cells={}, active_cells=4)


def _rule(**kw):
    base = dict(cell=_cell(), seasonal=True, last_active=NOW - timedelta(days=20), params=load_company("umrah").evolution,
                snap=_snap(), history=[], company_id=CID, now=NOW, inr_per_usd=84.0)
    base.update(kw)
    return hibernate_v1(**base)


def test_hibernate_seasonal_is_auto_and_retire_needs_owner():
    h = _rule()
    assert h.kind == EvolutionKind.HIBERNATE and h.rule_id == "retire.v1" and not h.requires_owner
    assert {c.name: c.passed for c in h.checks}["idle_windows"] and "wakes up automatically" in h.reason
    r = _rule(seasonal=False)
    assert r.kind == EvolutionKind.RETIRE and r.requires_owner and "approval" in r.reason


def test_hibernate_needs_enough_idle_windows_and_prior_work():
    assert _rule(last_active=NOW - timedelta(days=13)) is None  # 1 window idle < 2
    assert _rule(last_active=NOW - timedelta(days=14)) is not None
    assert _rule(last_active=None) is None  # a cell that never worked is new, not idle
    assert _rule(cell=_cell(status="hibernating")) is None and _rule(cell=_cell(role=CellRole.DEPT_HEAD)) is None


def test_hibernate_respects_cooldown_and_open_proposals():
    snap = _snap()
    recent = EvolutionRecord(id="e1", company_id=CID, kind=EvolutionKind.SPLIT, axis="differentiation", rule_id="split.v1",
                             status=EvolutionStatus.APPLIED, subject_cell_ids=["c1"], reason="x", metrics_before=snap,
                             created_at=NOW - timedelta(days=7), applied_at=NOW - timedelta(days=7))
    assert _rule(history=[recent]) is None
    pending = recent.model_copy(update={"id": "e2", "kind": EvolutionKind.RETIRE, "status": EvolutionStatus.PROPOSED,
                                        "created_at": NOW - timedelta(days=30), "applied_at": None})
    assert _rule(seasonal=False, history=[pending]) is None


def test_non_seasonal_idle_cell_gets_owner_gated_retire_proposal_via_engine(tmp_path):
    org = _boot(tmp_path)
    _run(sc.run_weeks(org, 1))
    visa = org.cells["cell_visa_desk"]
    assert not getattr(org.runtimes[visa.id], "seasonal", False)
    org.clock.set(datetime(2027, 4, 20, tzinfo=sc.IST))  # nothing for ~11 weeks
    recs = _run(OrgEvolution(org).run_window())
    ret = next(r for r in recs if r.kind == EvolutionKind.RETIRE and r.subject_cell_ids == [visa.id])
    assert ret.status == EvolutionStatus.PROPOSED and org.cells[visa.id].status == CellStatus.ACTIVE
    sales = next(r for r in recs if r.kind == EvolutionKind.HIBERNATE)
    assert sales.status == EvolutionStatus.APPLIED
    org.close()


def test_hibernating_cell_wakes_only_for_its_own_tasks(tmp_path):
    org = _boot(tmp_path)
    _run(sc.run_weeks(org, 2))
    org.update_cell("cell_seasonal_sales", status=CellStatus.HIBERNATING)
    with pytest.raises(Exception):
        org.route(Task(id="t", company_id=CID, kind="unknown.thing"))
    assert org.cells["cell_seasonal_sales"].status == CellStatus.HIBERNATING
    cell = org.route(Task(id="t2", company_id=CID, kind="sales.inquiry"))
    assert cell.id == "cell_seasonal_sales" and org.cells[cell.id].status == CellStatus.ACTIVE
    assert [r.kind for r in OrgEvolution(org).records()][-1] == EvolutionKind.WAKE
    org.close()


# ---- API with MYCELIUM_SEED=umrah ---------------------------------------------------------------------------
def test_api_runs_umrah_seed(tmp_path, monkeypatch):
    monkeypatch.setenv("MYCELIUM_SEED", "umrah")
    with TestClient(create_app(tmp_path / "api.db")) as c:
        org = c.get("/api/org").json()
        assert org["company"]["id"] == CID
        steps = c.post("/api/demo/story").json()["steps"]
        assert [s["ok"] for s in steps] == [True] * 8, steps
        events = [e["type"] for e in c.get("/api/events?limit=100000").json()]
        assert "cell.split" in events and "cell.hibernated" in events
    with TestClient(create_app(tmp_path / "api.db")) as c:
        assert all(s["skipped"] for s in c.post("/api/demo/story").json()["steps"])
