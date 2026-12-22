from fastapi.testclient import TestClient

from mycelium.api.app import create_app


def test_story_runs_every_step_and_is_idempotent(tmp_path):
    db = tmp_path / "s.db"
    with TestClient(create_app(db)) as c:
        steps = c.post("/api/demo/story").json()["steps"]
        assert [s["ok"] for s in steps] == [True] * 10, steps
        assert not any(s["skipped"] for s in steps)
        n_dec = len(c.get("/api/decisions").json())
        assert any(e["type"] == "cell.split" for e in c.get("/api/events?limit=100000").json())
    with TestClient(create_app(db)) as c:  # restart + second click: nothing re-runs
        steps = c.post("/api/demo/story").json()["steps"]
        assert all(s["ok"] and s["skipped"] for s in steps)
        assert len(c.get("/api/decisions").json()) == n_dec
