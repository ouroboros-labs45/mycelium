"""A rejection reason becomes memory, and the next similar proposal shows it."""

from fastapi.testclient import TestClient

from mycelium.api import create_app

DAY = "2026-12-22"


def _ask(c, outlet):
    return c.post("/api/tasks", json={"kind": "prep.forecast",
                                      "payload": {"outlet_id": outlet, "day": DAY}}).json()[0]


def _reject(c, rec, reason):
    assert c.post(f"/api/decisions/{rec['id']}/reject", json={"reason": reason}).status_code == 200


def test_the_next_proposal_recalls_why_the_owner_said_no(tmp_path):
    with TestClient(create_app(tmp_path / "f.db")) as c:
        first = _ask(c, "hyd-banjara")
        _reject(c, first, "Banjara has a wedding block booking, ignore the usual demand")
        again = _ask(c, "hyd-banjara")
        assert "wedding block booking" in again["rationale"]
        evidence = c.get(f"/api/decisions/{again['id']}").json()["evidence"]
        assert "owner_feedback" in {m["kind"] for m in evidence}
        # advice only: the proposed quantity is what it would have been anyway
        assert again["proposed_action"]["params"]["biryani_portions"] == first["proposed_action"]["params"]["biryani_portions"]


def test_feedback_stays_in_its_own_partition(tmp_path):
    with TestClient(create_app(tmp_path / "f.db")) as c:
        _reject(c, _ask(c, "hyd-banjara"), "Banjara is closed for a private event")
        assert "private event" not in _ask(c, "hyd-gachibowli")["rationale"]
        again = _ask(c, "hyd-banjara")
        evidence = c.get(f"/api/decisions/{again['id']}").json()["evidence"]
        kept = [m for m in evidence if m["kind"] == "owner_feedback"]
        assert [(m["partition_id"], m["residency"]) for m in kept] == [("branch:hyd-banjara", "IN")]


def test_a_rejection_without_a_reason_teaches_nothing(tmp_path):
    with TestClient(create_app(tmp_path / "f.db")) as c:
        _reject(c, _ask(c, "hyd-banjara"), "  ")
        assert "rejected one like this" not in _ask(c, "hyd-banjara")["rationale"]
