"""Bad requests get a 4xx and leave nothing behind (they used to 500, and one left a phantom decision)."""

import pytest
from fastapi.testclient import TestClient

from mycelium.api.app import create_app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    def make(seed="biryani"):
        monkeypatch.setenv("MYCELIUM_SEED", seed)
        monkeypatch.setenv("MYCELIUM_LLM", "stub")
        return TestClient(create_app(tmp_path / f"{seed}.db"), raise_server_exceptions=False)

    return make


@pytest.mark.parametrize("url,body", [
    ("/api/council", {"outlet_id": "nowhere"}),
    ("/api/tasks", {"kind": "council.convene", "payload": {"outlet_id": "nowhere"}}),
    ("/api/tasks", {"kind": "prep.forecast", "payload": {"outlet_id": "nowhere"}}),
])
def test_unknown_outlet_is_rejected_and_nothing_is_stored(client, url, body):
    with client() as c:
        r = c.post(url, json=body)
        assert r.status_code == 422, r.text
        assert c.get("/api/decisions").json() == []
        assert c.get("/api/council").json() == []


@pytest.mark.parametrize("kind", ["visa.check", "sales.quote", "sales.cancellation", "hotels.quote"])
@pytest.mark.parametrize("payload", [{}, {"application_memory_id": "nope", "booking_memory_id": "nope",
                                         "cancellation_memory_id": "nope", "quote_memory_id": "nope"}])
def test_missing_or_unknown_input_memory_is_422(client, kind, payload):
    with client("umrah") as c:
        r = c.post("/api/tasks", json={"kind": kind, "payload": payload})
        assert r.status_code == 422, r.text


def test_dial_rejects_unknown_level_and_capability(client):
    with client() as c:
        cell = c.get("/api/org").json()["cells"][0]
        url = f"/api/cells/{cell['id']}/dial"
        cap = cell["capabilities"][0]
        assert c.post(url, json={"capability": cap, "level": "bogus"}).status_code == 400
        assert c.post(url, json={"capability": "made.up", "level": "AUTO"}).status_code == 400
        assert "made.up" not in c.get("/api/org").json()["cells"][0]["autonomy"]
        assert c.post(url, json={"capability": cap, "level": "suggest"}).status_code == 200


def test_out_of_range_day_is_422(client):
    with client() as c:
        assert c.get("/api/router/side-by-side?day=9999-12-31").status_code == 422
        r = c.post("/api/whatif", json={"decision_type": "prep.quantity", "outlet_id": "hyd-banjara",
                                         "day": "9999-12-31"})
        assert r.status_code == 422, r.text


def test_procurement_task_without_a_quote_is_422(client):
    with client() as c:
        r = c.post("/api/tasks", json={"kind": "procurement.quote", "payload": {}})
        assert r.status_code == 422, r.text
