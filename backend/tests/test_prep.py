"""Prep Forecaster: WorldEngine.simulate() prediction with confidence + drivers, gated at SUGGEST, via API."""

import pytest
from fastapi.testclient import TestClient

from mycelium.api import create_app


def test_prep_forecast_flow(tmp_path):
    with TestClient(create_app(tmp_path / "p.db")) as c:
        assert c.get("/api/forecast").status_code == 404
        [rec] = c.post("/api/tasks", json={"kind": "prep.forecast",
                                           "payload": {"outlet_id": "hyd-banjara", "day": "2026-12-22"}}).json()
        # nothing scored yet, so the baseline stub acts and the World Engine shadows
        assert rec["routed_to"] == "shadow" and rec["approval_status"] == "pending"
        wp = rec["world_prediction"]
        assert 0 < wp["confidence"] < 1 and wp["drivers_used"] and wp["assumptions"]
        o = wp["outcomes"]
        params = rec["proposed_action"]["params"]
        assert params["route"]["acted_by"] == "baseline_stub"
        assert params["biryani_portions"] == round(rec["llm_prediction"]["outcomes"]["portions_p50"])
        assert o["portions_p50"] <= params["route"]["world_portions"] <= o["portions_p90"]
        assert "Baseline (stub) acts" in rec["route_rationale"] and "LLM" not in rec["rationale"]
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


def _score(app_db, company_id, world_wins: int, baseline_wins: int):
    """Seed the Referee with scored pairs where we decide who was closer."""
    from datetime import datetime, timezone

    from mycelium.contracts.decision import Prediction, PredictionSource
    from mycelium.contracts.referee import Outcome
    from mycelium.referee import SqliteReferee
    from mycelium.store import Database

    db = Database(app_db)
    ref = SqliteReferee(db, company_id)
    for i in range(world_wins + baseline_wins):
        near, far = 100.0, 150.0
        world, llm = (near, far) if i < world_wins else (far, near)
        pred = lambda src, v: Prediction(source=src, outcomes={"portions_p50": v}, confidence=0.5,  # noqa: E731
                                         horizon_days=1, drivers_used=[], assumptions=[])
        ref.log_predictions(f"seed-{i}", "prep.quantity", pred(PredictionSource.LLM, llm),
                            pred(PredictionSource.WORLD, world))
        ref.record_outcome(f"seed-{i}", Outcome(values={"portions": 100.0}, source="ground_truth",
                                                observed_at=datetime.now(timezone.utc)))
    db.close()


@pytest.mark.parametrize("world_wins,acted", [(13, "world"), (11, "baseline_stub")])
def test_the_scoreboard_decides_who_sets_the_prep(tmp_path, world_wins, acted):
    path = tmp_path / "r.db"
    with TestClient(create_app(path)) as c:
        _score(path, c.get("/api/health").json()["company"], world_wins, 20 - world_wins)
        [rec] = c.post("/api/tasks", json={"kind": "prep.forecast",
                                           "payload": {"outlet_id": "hyd-banjara", "day": "2026-12-22"}}).json()
        params = rec["proposed_action"]["params"]
        route = params["route"]
        assert route["acted_by"] == acted and route["samples"] == 20
        assert rec["routed_to"] == ("world" if acted == "world" else "shadow")
        assert params["biryani_portions"] == route["world_portions" if acted == "world" else "baseline_portions"]


def test_baseline_history_never_includes_days_that_have_not_happened():
    from datetime import date

    from mycelium.referee.backtest import sales_history

    today = date(2026, 12, 10)
    assert max(sales_history("hyd-banjara", date(2026, 12, 25), today)) <= today
    assert max(sales_history("hyd-banjara", date(2026, 12, 5), today)) == date(2026, 12, 4)


def test_the_card_skips_a_blocked_forecast(tmp_path):
    with TestClient(create_app(tmp_path / "b.db")) as c:
        ask = lambda o: c.post("/api/tasks", json={"kind": "prep.forecast",  # noqa: E731
                                                   "payload": {"outlet_id": o, "day": "2026-12-22"}}).json()[0]
        kept = ask("hyd-banjara")
        blocked = ask("hyd-gachibowli")
        assert c.get("/api/forecast").json()["decision"]["id"] == blocked["id"]  # newest wins
        from mycelium.contracts.decision import ApprovalStatus
        from mycelium.store import Database, SqliteDecisionLedger
        db = Database(tmp_path / "b.db")
        ledger = SqliteDecisionLedger(db)
        ledger.put(ledger.get(blocked["id"]).model_copy(update={"approval_status": ApprovalStatus.DENIED}))
        db.close()
        assert c.get("/api/forecast").json()["decision"]["id"] == kept["id"]
