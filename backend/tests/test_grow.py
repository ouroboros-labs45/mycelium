"""Start from one cell (SYNTHETIC): helpers appear only when their kind of work first arrives, each with a stored reason."""

from __future__ import annotations

import asyncio

import pytest
from fastapi.testclient import TestClient

from mycelium.api.sandbox import create_sandbox_app
from mycelium.contracts import CellStatus, EvolutionKind, Task
from mycelium.contracts.common import new_id
from mycelium.demo import story
from mycelium.evolution import OrgEvolution
from mycelium.runtime import bootstrap
from mycelium.sandbox import SandboxManager
from mycelium.seed import load_company
from mycelium.shape import growth_story, load_profile


def run(coro):
    return asyncio.run(coro)


def active(org):
    return sorted(c.name for c in org.cells.values() if c.status == CellStatus.ACTIVE)


def task(org, kind, **payload):
    return Task(id=new_id("task"), company_id=org.config.id, kind=kind, payload=payload)


def grown(org):
    return [r for r in OrgEvolution(org).records() if r.kind == EvolutionKind.GROW]


@pytest.fixture(scope="module")
def stories(tmp_path_factory):
    out = {}
    for biz in ("biryani", "umrah"):
        path = tmp_path_factory.mktemp(biz) / "g.db"
        org = bootstrap(load_company(biz), path, grow=True)
        res = run(story.run_story(org))
        assert all(r["ok"] for r in res), res
        out[biz] = org
        out[biz + "_db"] = path
    return out


def test_default_is_ready_made_and_unchanged(tmp_path):
    org = bootstrap(load_company("biryani"), tmp_path / "d.db")
    assert len(active(org)) == 8 and not org.dormant_specs()
    g = growth_story(org, load_profile("biryani", org.config))
    assert g["mode"] == "ready_made" and g["events"] == []


def test_day_zero_is_only_the_coordinator(tmp_path):
    org = bootstrap(load_company("umrah"), tmp_path / "z.db", grow=True)
    assert active(org) == ["Orchestrator"]
    assert {s["id"] for s in org.dormant_specs()} == {"cell_visa_desk", "cell_hotels_desk", "cell_seasonal_sales"}


def test_no_supplier_quotes_means_no_buying_helper(tmp_path):
    org = bootstrap(load_company("biryani"), tmp_path / "n.db", grow=True)
    run(org.submit(task(org, "payout.reconcile_week")))  # other work arrives, but never a supplier quote
    names = active(org)
    assert "Payout Reconciler" in names and "Procurement Haggler" not in names
    assert "cell_procurement_haggler" in {s["id"] for s in org.dormant_specs()}
    assert [r.trigger_task_kind for r in grown(org)] == ["payout.reconcile_week"]


def test_each_helper_has_a_recorded_reason_and_the_task_that_caused_it(stories):
    for org in (stories['biryani'], stories['umrah']):
        recs = grown(org)
        assert recs
        for r in recs:
            assert r.rule_id == "grow.v1" and r.status.value == "applied" and r.reason
            assert r.trigger_task_id and r.trigger_task_kind
            assert r.metrics_after.active_cells == r.metrics_before.active_cells + 1
            assert any(e["payload"]["task"]["id"] == r.trigger_task_id for e in _received(org))


def _received(org):
    import json
    rows = org.db.execute("SELECT json FROM events WHERE company_id=? AND type='task.received'", (org.config.id,)).fetchall()
    return [json.loads(r["json"]) for r in rows]


def test_biryani_and_umrah_grow_different_teams_from_one_cell(stories):
    b, u = stories["biryani"], stories["umrah"]
    assert set(active(b)) != set(active(u))
    assert {r.trigger_task_kind for r in grown(b)}.isdisjoint({r.trigger_task_kind for r in grown(u)})
    assert "Visa Desk" in active(u) and "Visa Desk" not in active(b)
    assert "Procurement Haggler" in active(b) and "Procurement Haggler" not in active(u)


def test_growth_story_shape_and_no_growth_moments(stories):
    for biz in ('biryani', 'umrah'):
        org = stories[biz]
        g = growth_story(org, load_profile(biz, org.config))
        assert g["mode"] == "start_from_one" and g["synthetic"]
        assert [h["name"] for h in g["team_at_start"]] == ["Coordinator"]
        grew = [e for e in g["events"] if e["kind"] == "grew"]
        assert [e["team_size"] for e in grew] == list(range(2, 2 + len(grew)))
        assert all(e["trigger"]["task_id"] and e["explanation"] for e in g["events"])
        assert [e["when"] for e in g["events"]] == sorted(e["when"] for e in g["events"])
        for e in g["events"]:
            if e["kind"] == "no_growth":  # an existing helper took it; nothing started
                assert "nothing new was started" in e["explanation"]
    ng = [e for e in growth_story(stories["umrah"], load_profile("umrah", stories["umrah"].config))["events"] if e["kind"] == "no_growth"]
    assert ng


def test_growth_survives_reopen(stories, tmp_path):
    org = stories["umrah"]
    before = [(r.id, r.trigger_task_id) for r in grown(org)]
    again = bootstrap(load_company("umrah"), stories["umrah_db"])
    assert [(r.id, r.trigger_task_id) for r in grown(again)] == before and active(again) == active(org)


# ---------------------------------------------------------------- sandbox
@pytest.fixture(scope="module")
def client(tmp_path_factory):
    mgr = SandboxManager(max_sessions=4, ttl_s=60, max_age_s=600, max_per_client=4, base_dir=tmp_path_factory.mktemp("gsb"))
    with TestClient(create_sandbox_app(mgr)) as c:
        yield c
    mgr.close()


def test_sandbox_grow_sessions_are_separate_and_step_by_step(client):
    a = client.post("/api/sandbox/umrah/grow").json()
    b = client.post("/api/sandbox/biryani/grow").json()
    assert a["status"] == b["status"] == "ok" and [h["name"] for h in a["team"] if h["status"] == "active"] == ["Coordinator"]
    sa, sb = a["session"]["id"], b["session"]["id"]
    first = client.post(f"/api/sandbox/{sa}/grow-step").json()
    assert first["step"] == "seed_data" and first["new_in_growth_story"] == []  # data arrived, no work yet: nothing grows
    r = client.post(f"/api/sandbox/{sa}/grow-step")
    assert r.status_code == 200, r.text
    assert len(r.json()["growth"]["events"]) >= 1 and r.json()["new_in_growth_story"]
    assert client.get(f"/api/sandbox/{sb}/growth-story").json()["growth"]["events"] == []  # the other visitor is untouched
    assert client.get(f"/api/sandbox/{sa}/state").status_code == 409  # a grow sandbox has no split meter
    assert client.post("/api/sandbox/tailor/grow").status_code == 404
