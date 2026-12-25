"""API hardening: JSON errors everywhere, and the story button is idempotent on both seeds (also across a restart)."""

import asyncio

import pytest
from fastapi.testclient import TestClient

from mycelium.api.app import create_app

STEPS = {"biryani": 11, "umrah": 8}


@pytest.mark.parametrize("seed", ["biryani", "umrah"])
def test_story_is_idempotent_on_every_seed(tmp_path, monkeypatch, seed):
    monkeypatch.setenv("MYCELIUM_SEED", seed)
    db = tmp_path / f"{seed}.db"
    with TestClient(create_app(db)) as c:
        first = c.post("/api/demo/story").json()["steps"]
        assert len(first) == STEPS[seed] and all(s["ok"] and not s["skipped"] for s in first), first
        again = c.post("/api/demo/story").json()["steps"]  # second click, same process
        assert all(s["ok"] and s["skipped"] for s in again)
        n_dec = len(c.get("/api/decisions?limit=100000").json())
        n_cells = len(c.get("/api/org").json()["cells"])
    with TestClient(create_app(db)) as c:  # restart, then click again: nothing re-runs, nothing duplicates
        assert all(s["skipped"] for s in c.post("/api/demo/story").json()["steps"])
        assert len(c.get("/api/decisions?limit=100000").json()) == n_dec
        assert len(c.get("/api/org").json()["cells"]) == n_cells


def test_errors_are_json(tmp_path):
    with TestClient(create_app(tmp_path / "e.db"), raise_server_exceptions=False) as c:
        r = c.post("/api/tasks", json={"kind": "no.such.task", "payload": {}})
        assert r.status_code == 400 and "detail" in r.json()
        r = c.get("/api/decisions/dec_missing")
        assert r.status_code == 404 and "detail" in r.json()
        r = c.post("/api/council", json={"outlet_id": "hyd-banjara", "item": "chicken_dum", "price_delta_pct": 99})
        assert r.status_code == 422


def test_unexpected_errors_hide_the_trace(tmp_path):
    app = create_app(tmp_path / "u.db")

    def boom():
        raise RuntimeError("secret internals")

    app.add_api_route("/api/_boom", boom)
    app.router.routes.insert(0, app.router.routes.pop())  # ahead of the static UI mount at /

    with TestClient(app, raise_server_exceptions=False) as c:
        r = c.get("/api/_boom")
        assert r.status_code == 500
        body = r.json()
        assert body["error"] == "internal" and "secret" not in body["detail"] and "ref err" in body["detail"]


def test_story_double_click_is_refused_while_running(tmp_path, monkeypatch):
    import mycelium.demo.story as story

    gate = asyncio.Event()

    async def slow_story(org):
        await gate.wait()
        return []

    monkeypatch.setattr(story, "run_story", slow_story)
    app = create_app(tmp_path / "d.db")

    async def scenario():
        import httpx
        async with app.router.lifespan_context(app):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
                first = asyncio.create_task(c.post("/api/demo/story"))
                await asyncio.sleep(0.05)
                second = await c.post("/api/demo/story")
                gate.set()
                return (await first).status_code, second.status_code

    assert asyncio.run(scenario()) == (200, 409)
