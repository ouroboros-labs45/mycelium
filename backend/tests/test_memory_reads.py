import json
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


def _story_reconcile(tmp_path, monkeypatch, mode):
    monkeypatch.setenv("MYCELIUM_MEMORY", mode)
    with TestClient(create_app(str(tmp_path / f"{mode}.db"))) as c:
        c.post("/api/demo/seed-week", json={})
        c.post("/api/tasks", json={"kind": "ratings.triage_refunds"})
        c.post("/api/tasks", json={"kind": "payout.weekly_reconcile"})
        decs = c.get("/api/decisions").json()
        mr = c.get("/api/memory-reads").json()
        reads = mr["totals"]
        assert bool(mr["recent_cross_cell"]) == (reads["cross_cell_reads"] > 0)
        disputes = [d for d in decs if d["decision_type"] == "payout.dispute"]
        kinds = set()
        for d in disputes:
            p = d["proposed_action"]["params"]
            rep = c.get(f"/api/memory/{p['report_memory_id']}", params={"as_partition": d["partition_id"]}).json()
            kinds |= {f["kind"] for f in json.loads(rep["content"])["findings"]}
    return reads, kinds, len(disputes)


def test_shared_memory_lets_the_reconciler_reuse_ticket_triage(tmp_path, monkeypatch):
    shared_reads, shared_kinds, _ = _story_reconcile(tmp_path, monkeypatch, "shared")
    iso_reads, iso_kinds, _ = _story_reconcile(tmp_path, monkeypatch, "isolated")
    assert shared_reads["cross_cell_reads"] > 0 and iso_reads["cross_cell_reads"] == 0
    assert "platform_fault_refund_charged" in shared_kinds - iso_kinds
