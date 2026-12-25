"""The decisions list is kept ready-made (compressed, scrubbed) and rebuilt only when a decision changes."""

import gzip
import json

from fastapi.testclient import TestClient

from mycelium.api import create_app


def test_ready_made_list_and_slim(tmp_path, monkeypatch):
    monkeypatch.setenv("MYCELIUM_PUBLIC", "1")
    with TestClient(create_app(tmp_path / "c.db")) as c:
        c.post("/api/demo/seed-week", json={})
        c.post("/api/tasks", json={"kind": "payout.weekly_reconcile"})
        full = c.get("/api/decisions", params={"limit": 1000}).json()
        assert full
        # same bytes the second time (kept), gzip when asked, plain when not
        a = c.get("/api/decisions", params={"limit": 1000}, headers={"Accept-Encoding": "gzip"})
        assert a.headers.get("content-encoding") == "gzip" and a.json() == full
        b = c.get("/api/decisions", params={"limit": 1000}, headers={"Accept-Encoding": "identity"})
        assert "content-encoding" not in b.headers and b.json() == full
        led = c.app.state.org.ledger if hasattr(c.app.state, "org") else None
        # a change rebuilds it
        pend = c.get("/api/decisions", params={"status": "pending"}).json()
        c.post(f"/api/decisions/{pend[0]['id']}/approve")
        after = {d["id"]: d["approval_status"] for d in c.get("/api/decisions", params={"limit": 1000}).json()}
        assert after[pend[0]["id"]] == "executed"
        # slim: every open item + one latest per helper and kind, with counts
        s = c.get("/api/decisions", params={"slim": 1}).json()
        ids = {d["id"] for d in s}
        assert {d["id"] for d in c.get("/api/decisions", params={"status": "pending"}).json()} <= ids
        latest = [d for d in s if "_count" in d]
        assert latest and len({(d["cell_id"], d["decision_type"]) for d in latest}) == len(latest)
        total = sum(d["_count"] for d in latest)
        assert total == len(c.get("/api/decisions", params={"limit": 1000}).json())
        assert len(s) <= len(full)
        for text in (json.dumps(s).lower(),):
            assert "zomato" not in text and "swiggy" not in text
