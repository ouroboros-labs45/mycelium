"""reclaim.v1: two owner rejections with a reason on one capability step its dial down one level, once."""

from fastapi.testclient import TestClient

from mycelium.api import create_app
from mycelium.contracts.cell import Autonomy

DAY = "2026-12-22"
CELL, CAP = "cell_prep_forecaster", "prep.set_quantities"


def _ask(c):
    return c.post("/api/tasks", json={"kind": "prep.forecast",
                                      "payload": {"outlet_id": "hyd-banjara", "day": DAY}}).json()[0]


def _reject(c, rec, reason):
    assert c.post(f"/api/decisions/{rec['id']}/reject", json={"reason": reason}).status_code == 200


def _dial(c):
    cell = next(x for x in c.get("/api/org").json()["cells"] if x["id"] == CELL)
    return cell["autonomy"].get(CAP)


def _reclaims(c):
    return [r for r in c.get("/api/evolution").json() if r["rule_id"] == "reclaim.v1"]


def test_two_rejections_step_the_dial_down_once(tmp_path):
    with TestClient(create_app(tmp_path / "r.db")) as c:
        assert c.post(f"/api/cells/{CELL}/dial", json={"capability": CAP, "level": "APPROVE"}).status_code == 200
        first = _ask(c)
        assert first["approval_status"] == "pending"
        _reject(c, first, "too much for a weekday")
        assert _dial(c) == Autonomy.APPROVE and not _reclaims(c)
        _reject(c, _ask(c), "still too much, it's a weekday")
        assert _dial(c) == Autonomy.SUGGEST
        [rec] = _reclaims(c)
        assert rec["kind"] == "control.reclaimed" and rec["status"] == "applied" and rec["approved_by"] == "rule"
        assert "weekday" in rec["reason"] and len(rec["evidence_decision_ids"]) == 2
        assert rec["control_changes"][0]["to_level"] == Autonomy.SUGGEST
        # never below SUGGEST, never a second record for the same pair
        _reject(c, _ask(c), "no"); _reject(c, _ask(c), "no again")
        assert _dial(c) == Autonomy.SUGGEST and len(_reclaims(c)) == 1


def test_rejections_without_a_reason_do_not_count(tmp_path):
    with TestClient(create_app(tmp_path / "r.db")) as c:
        c.post(f"/api/cells/{CELL}/dial", json={"capability": CAP, "level": "APPROVE"})
        _reject(c, _ask(c), ""); _reject(c, _ask(c), "")
        assert _dial(c) == Autonomy.APPROVE and not _reclaims(c)


def test_why_export_has_reasoning_evidence_and_history(tmp_path):
    with TestClient(create_app(tmp_path / "w.db")) as c:
        assert c.post("/api/demo/seed-week", json={}).status_code == 200
        c.post("/api/tasks", json={"kind": "ratings.triage_refunds", "payload": {}})
        recs = c.post("/api/tasks", json={"kind": "payout.reconcile_week", "payload": {}}).json()
        dispute = next(r for r in recs if r["approval_status"] == "pending")
        _reject(c, dispute, "this platform already credited it")
        r = c.get(f"/api/decisions/{dispute['id']}/why")
        assert r.status_code == 200 and r.headers["content-type"].startswith("text/markdown")
        md = r.text
        for part in ("# Why:", "## Reasoning", "## Policy guard", "## Evidence", "## History",
                     "decision.rejected by owner: this platform already credited it", "SYNTHETIC"):
            assert part in md, part
        d = c.get(f"/api/decisions/{dispute['id']}/why?download=1")
        assert "attachment" in d.headers["content-disposition"]
        assert c.get("/api/decisions/nope/why").status_code == 404
