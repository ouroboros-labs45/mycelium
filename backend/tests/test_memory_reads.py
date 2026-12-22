"""Every memory item a cell reads through ctx.hivemind is logged with its author (the cross-cell trace)."""
from fastapi.testclient import TestClient

from mycelium.api.app import create_app


def test_reads_are_logged_and_ingest_is_not_cross_cell(tmp_path):
    with TestClient(create_app(str(tmp_path / "m.db"))) as c:
        assert c.post("/api/demo/seed-week", json={}).status_code == 200
        c.post("/api/tasks", json={"kind": "payout.weekly_reconcile"})
        j = c.get("/api/memory-reads").json()
    t = j["totals"]
    assert t["reads"] > 0 and t["reads"] == t["ingest_reads"] + t["cross_cell_reads"]
    assert any(e["reader"] == "Payout Reconciler" and e["author"] == "ingest" for e in j["edges"])
