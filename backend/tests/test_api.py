"""Glass-box API: seed a synthetic week, reconcile, inspect evidence, gate + approve, dial, costs, events."""

from fastapi.testclient import TestClient

from mycelium.api import create_app


def test_glass_box_flow(tmp_path):
    db = tmp_path / "api.db"
    with TestClient(create_app(db)) as c:
        assert c.get("/api/health").json()["ok"]
        org = c.get("/api/org").json()
        assert {x["kind"] for x in org["cells"]} == {"orchestrator", "payout_reconciler", "prep_forecaster",
                                                  "procurement_haggler", "council", "udhaar", "ratings_sleuth", "dubai_compliance"}
        assert c.post("/api/demo/seed-week", json={}).json()["ingested"] == 36
        recs = c.post("/api/tasks", json={"kind": "payout.weekly_reconcile"}).json()
        assert recs
        assert c.post("/api/tasks", json={"kind": "nope.unknown"}).status_code == 400
        pending = c.get("/api/decisions", params={"status": "pending"}).json()
        assert pending and all(p["decision_type"] == "payout.dispute" for p in pending)
        d = c.get(f"/api/decisions/{pending[0]['id']}").json()
        kinds = {e["kind"] for e in d["evidence"]}
        assert {"payout_statement", "order_batch", "reconciliation_report"} <= kinds
        done = c.post(f"/api/decisions/{pending[0]['id']}/approve").json()
        assert done["approval_status"] == "executed"
        assert c.post(f"/api/decisions/{pending[0]['id']}/approve").status_code == 409
        assert c.post(f"/api/decisions/{pending[1]['id']}/reject", json={"reason": "x"}).json()[
            "approval_status"] == "rejected"
        cell = c.post("/api/cells/cell_payout_reconciler/dial",
                      json={"capability": "payout.raise_dispute", "level": "auto", "reason": "trust earned"}).json()
        assert cell["autonomy"]["payout.raise_dispute"] == 2
        assert "cell_payout_reconciler" in str(c.get("/api/costs").json())
        types = {e["type"] for e in c.get("/api/events").json()}
        assert {"decision.proposed", "decision.executed", "control.changed"} <= types
        assert c.get("/api/memory/mem_nope").status_code == 404
    with TestClient(create_app(db)) as c:  # restart: everything is still there
        assert c.get("/api/decisions/" + pending[0]["id"]).json()["decision"]["approval_status"] == "executed"
        cell = [x for x in c.get("/api/org").json()["cells"] if x["id"] == "cell_payout_reconciler"][0]
        assert cell["autonomy"]["payout.raise_dispute"] == 2
