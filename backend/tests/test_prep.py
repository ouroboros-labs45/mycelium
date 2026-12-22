"""Prep Forecaster: WorldEngine.simulate() prediction with confidence + drivers, gated at SUGGEST, via API."""

from fastapi.testclient import TestClient

from mycelium.api import create_app


def test_prep_forecast_flow(tmp_path):
    with TestClient(create_app(tmp_path / "p.db")) as c:
        assert c.get("/api/forecast").status_code == 404
        [rec] = c.post("/api/tasks", json={"kind": "prep.forecast",
                                           "payload": {"outlet_id": "hyd-banjara", "day": "2026-12-22"}}).json()
        assert rec["routed_to"] == "world" and rec["approval_status"] == "pending"
        wp = rec["world_prediction"]
        assert 0 < wp["confidence"] < 1 and wp["drivers_used"] and wp["assumptions"]
        o = wp["outcomes"]
        assert o["portions_p50"] <= rec["proposed_action"]["params"]["biryani_portions"] <= o["portions_p90"]
        f = c.get("/api/forecast").json()
        assert f["decision"]["id"] == rec["id"]
        assert any(d["real"] for d in f["drivers"]) and any(not d["real"] for d in f["drivers"])
        # SUGGEST: the kitchen manager's yes is recorded; the human does the prep, no machine side effect
        assert c.post(f"/api/decisions/{rec['id']}/approve").json()["approval_status"] == "approved"
        ev = {e["kind"] for e in c.get(f"/api/decisions/{rec['id']}").json()["evidence"]}
        assert ev == {"driver_snapshot"}
        # raise the dial to AUTO and the cell writes the prep plan itself
        c.post("/api/cells/cell_prep_forecaster/dial", json={"capability": "prep.set_quantities", "level": "auto",
                                                             "reason": "test"})
        [auto] = c.post("/api/tasks", json={"kind": "prep.forecast",
                                            "payload": {"outlet_id": "hyd-gachibowli", "day": "2026-12-22"}}).json()
        assert auto["approval_status"] == "auto"
        ev = {e["kind"] for e in c.get(f"/api/decisions/{auto['id']}").json()["evidence"]}
        assert ev == {"driver_snapshot", "prep_plan"}
        [dubai] = c.post("/api/tasks", json={"kind": "prep.forecast",
                                             "payload": {"outlet_id": "dubai-karama", "day": "2026-12-22"}}).json()
        assert dubai["partition_id"] == "branch:dubai-karama"
        d = c.get(f"/api/decisions/{dubai['id']}").json()  # UAE evidence read with the UAE partition
        assert d["evidence"][0]["residency"] == "UAE"


def test_costs_lists_every_cell_and_counts_decisions(tmp_path):
    with TestClient(create_app(tmp_path / "c.db")) as c:
        c.post("/api/tasks", json={"kind": "prep.forecast", "payload": {"outlet_id": "hyd-banjara", "day": "2026-12-22"}})
        costs = c.get("/api/costs").json()
        assert set(costs) == {"cell_orchestrator", "cell_payout_reconciler", "cell_prep_forecaster",
                             "cell_procurement_haggler", "cell_council", "cell_udhaar", "cell_ratings_sleuth", "cell_dubai_compliance"}
        assert costs["cell_prep_forecaster"]["decisions"] == 1 and costs["cell_orchestrator"]["decisions"] == 0
        backends = c.get("/api/costs/backends").json()
        assert backends["world-engine-v0"]["calls"] >= 1
