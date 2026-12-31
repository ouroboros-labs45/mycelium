"""The public demo runs on several servers that share nothing. Requests from one visitor can reach any of them."""
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from mycelium.api.app import create_app
from mycelium.api.sandbox import create_sandbox_app
from mycelium.contracts import Autonomy, Verdict
from mycelium.contracts.common import Money, new_id, repeatable_ids, use_id_generator
from mycelium.contracts.decision import ProposedAction
from mycelium.contracts.policy import evaluate
from mycelium.runtime.bootstrap import bootstrap
from mycelium.sandbox import SandboxManager
from mycelium.seed import load_company


def test_two_servers_give_the_same_decisions_the_same_ids(tmp_path, monkeypatch):
    monkeypatch.setenv("MYCELIUM_LAZY_STORY", "1")
    listed = []
    for name in ("one", "two"):
        with TestClient(create_app(tmp_path / f"{name}.db", seed="biryani")) as c:
            rows = c.get("/api/decisions?limit=1000").json()
            listed.append([r["id"] for r in rows])
            if name == "two":   # opened here, listed by the other server
                assert all(c.get(f"/api/decisions/{i}").status_code == 200 for i in listed[0][:20])
    assert len(listed[0]) > 100 and listed[0] == listed[1]


def test_ids_repeat_only_inside_the_block():
    def three():
        with use_id_generator(repeatable_ids("story")):
            return [new_id("dec") for _ in range(3)]
    assert three() == three() and len(set(three())) == 3
    assert new_id("dec") != new_id("dec")


def test_whole_week_runs_in_one_request_and_gives_the_place_back(tmp_path):
    mgr = SandboxManager(max_sessions=1, max_per_client=1, base_dir=tmp_path)
    with TestClient(create_sandbox_app(mgr)) as c:
        for _ in range(3):      # more runs than places: nothing is left open
            week = c.post("/api/sandbox/umrah/run-week").json()
            assert week["status"] == "ok" and week["changed"] is True
            assert week["rule"]["state"] == "can_split"
            assert week["rule"]["rejections_counted"] == week["rule"]["rejections_needed"] == 7
            assert week["before_after"]["after"]["city"] == "Madinah"
        assert not mgr.sessions
        c.post("/api/sandbox/umrah/start")
        assert c.post("/api/sandbox/umrah/run-week").json()["status"] == "busy"
    mgr.close()


@pytest.mark.parametrize("amount", ["29.80", "1999.99", "2000", "50000"])
def test_no_setting_lets_a_refund_claim_go_out_alone(tmp_path, amount):
    org = bootstrap(load_company("biryani"), tmp_path / "x.db")
    cell = org.cells["cell_payout_reconciler"]
    cell = cell.model_copy(update={"autonomy": {**cell.autonomy, "payout.raise_dispute": Autonomy.AUTO}})
    verdict = evaluate(cell, ProposedAction(kind="payout.raise_dispute", capability="payout.raise_dispute",
                       target_partition="branch:hyd-tolichowki", amount=Money(amount=Decimal(amount), currency="INR")), org.config)
    org.close()
    assert verdict.verdict == Verdict.REQUIRE_APPROVAL and "refund_over_2k" in verdict.matched_line_ids
