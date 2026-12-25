"""A dispute says which of its claims exist only because another cell's memory told it why."""

from fastapi.testclient import TestClient

from mycelium.api.app import create_app
from mycelium.runtime import bootstrap
from mycelium.seed import load_company


def _run(tmp_path, monkeypatch, memory):
    monkeypatch.setenv("MYCELIUM_MEMORY", memory)
    monkeypatch.setenv("MYCELIUM_LLM", "stub")
    org = bootstrap(load_company(), tmp_path / f"{memory}.db")
    with TestClient(create_app(organism=org)) as client:
        client.post("/api/demo/story").raise_for_status()
        disputes = [d for d in client.get("/api/decisions").json() if d["decision_type"] == "payout.dispute"]
        why = {d["id"]: client.get(f"/api/decisions/{d['id']}/why").text for d in disputes}
    org.close()
    return disputes, why


def _claims(disputes):
    return {oid for d in disputes for oid in d["proposed_action"]["params"]["order_ids"]}


def _learned(disputes):
    return [(d, c) for d in disputes for c in d["proposed_action"]["params"].get("from_shared_memory", [])]


def test_learned_claims_are_exactly_those_missing_without_shared_memory(tmp_path, monkeypatch):
    shared, why = _run(tmp_path, monkeypatch, "shared")
    isolated, _ = _run(tmp_path, monkeypatch, "isolated")
    learned = _learned(shared)
    assert len(learned) == 4 and not _learned(isolated)
    assert {c["order_id"] for _, c in learned} == _claims(shared) - _claims(isolated)
    for d, c in learned:
        assert c["author_cell_id"] != d["cell_id"]
        assert c["memory_id"] in d["evidence_memory_ids"]
        assert "Learned from another cell" in why[d["id"]] and c["order_id"] in why[d["id"]]
