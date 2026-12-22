"""Council: one owner question, evidence-backed positions, dissent kept, human_only decision, restart-safe."""

import asyncio

from fastapi.testclient import TestClient

from mycelium.api.app import create_app
from mycelium.cells.council import sessions
from mycelium.contracts import ApprovalStatus
from mycelium.contracts.cell import Task
from mycelium.contracts.common import new_id
from mycelium.demo.procurement import run_scenario
from mycelium.runtime import bootstrap
from mycelium.seed import load_company
from mycelium.synth import generate_week, to_memory_items
from datetime import date


def _org(path):
    org = bootstrap(load_company(), path)
    week = generate_week(7, date(2026, 12, 14))
    org.ingest(to_memory_items(week, org.config.id))
    return org


def _convene(org, **payload):
    t = Task(id=new_id("task"), company_id=org.config.id, kind="council.convene", payload=payload)
    return asyncio.run(org.submit(t))


def test_council_debates_with_evidence_and_needs_a_human(tmp_path):
    org = _org(tmp_path / "c.db")
    asyncio.run(run_scenario(org, weeks=4))  # gives procurement a chicken quote history
    [dec] = _convene(org, outlet_id="hyd-banjara", item="chicken_dum", price_delta_pct=25, day="2026-12-23")
    [s] = sessions(org)
    assert s.status == "resolved" and s.decision_id == dec.id and s.question
    lenses = {p.stance.split(":")[0] for p in s.positions}
    assert lenses == {"finance", "kitchen", "procurement"}
    fin = next(p for p in s.positions if p.stance.startswith("finance"))
    assert fin.world_sim_id and len(fin.evidence_memory_ids) >= 2  # sim + order batches
    for m in fin.evidence_memory_ids:
        assert org.hivemind.read(m, "dept:finance") is not None
    assert dec.decision_type == "price.change" and dec.council_id == s.id and "pricing" in dec.proposed_action.tags
    assert dec.approval_status == ApprovalStatus.PENDING  # human_only line: the owner applies menu prices
    assert dec.policy and "price_change" in str(dec.policy.model_dump())
    assert dec.world_prediction and dec.world_prediction.assumptions
    if any(p.stance.endswith("oppose") for p in s.positions):
        assert max(p.round for p in s.positions) == 2
    assert next(p for p in s.positions if p.stance.startswith("procurement")).stance != "procurement: abstain"
    org2 = bootstrap(load_company(), tmp_path / "c.db")
    assert [x.id for x in sessions(org2)] == [s.id]


def test_council_api(tmp_path):
    with TestClient(create_app(str(tmp_path / "a.db"))) as c:
        c.post("/api/demo/seed-week", json={})
        r = c.post("/api/council", json={"item": "chicken_dum", "price_delta_pct": 10, "day": "2026-12-23"})
        assert r.status_code == 200, r.text
        sess = r.json()["session"]
        assert sess["recommendation"] and sess["positions"]
        assert c.get("/api/council").json()[0]["id"] == sess["id"]
        did = sess["decision_id"]
        assert c.post(f"/api/decisions/{did}/approve").status_code == 200
        assert c.get("/api/council").json()[0]["status"] == "decided"
        assert c.post("/api/council", json={"item": "nope"}).status_code == 422
