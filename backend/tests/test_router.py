from fastapi.testclient import TestClient

from mycelium.api.app import create_app
from mycelium.contracts import Prediction, PredictionSource, RouteMode, Scoreboard, ScoreRow
from mycelium.router import ScoreboardRouter
from mycelium.store import Database, SqliteKV

P = lambda src: Prediction(source=src, outcomes={"portions_p50": 1.0}, confidence=0.5, horizon_days=1)  # noqa: E731
LLM, SIM = P(PredictionSource.LLM), P(PredictionSource.WORLD)


def board(n, rate):
    return Scoreboard(rows={"t": ScoreRow(decision_type="t", sample_count=n, shocked_count=0,
                                          llm_mae=1, world_mae=1, world_win_rate=rate)})


def test_modes_with_hysteresis_and_persistence(tmp_path):
    kv = SqliteKV(Database(tmp_path / "r.db"))
    r = ScoreboardRouter(kv=kv, company_id="c")
    assert r.route("t", LLM, None, board(50, .9)).mode == RouteMode.LLM_ONLY
    assert r.route("t", LLM, SIM, board(10, .9)).mode == RouteMode.SHADOW  # too few samples
    assert r.route("t", LLM, SIM, board(30, .55)).selected == PredictionSource.LLM
    d = r.route("t", LLM, SIM, board(30, .65))
    assert (d.mode, d.selected) == (RouteMode.WORLD_PRIMARY, PredictionSource.WORLD)
    r2 = ScoreboardRouter(kv=kv, company_id="c")  # restart: still promoted
    assert r2.route("t", LLM, SIM, board(40, .50)).mode == RouteMode.WORLD_PRIMARY  # 50% > 45%: hysteresis holds
    assert r2.route("t", LLM, SIM, board(50, .40)).mode == RouteMode.SHADOW  # demoted


def test_exploration_only_when_safe_and_deterministic():
    r = ScoreboardRouter()
    picks = [r.route("t", LLM, SIM, board(30, .3), safe_to_explore=True, key=str(i)) for i in range(400)]
    share = sum(p.explored for p in picks) / len(picks)
    assert 0.05 < share < 0.15 and all(p.selected == PredictionSource.WORLD for p in picks if p.explored)
    assert not any(r.route("t", LLM, SIM, board(30, .3), key=str(i)).explored for i in range(400))
    assert [p.explored for p in picks[:50]] == [r.route("t", LLM, SIM, board(30, .3), safe_to_explore=True,
                                                         key=str(i)).explored for i in range(50)]


def test_side_by_side_api(tmp_path):
    with TestClient(create_app(tmp_path / "a.db")) as c:
        r = c.get("/api/router/side-by-side", params={"outlet_id": "hyd-gachibowli", "day": "2026-12-20"}).json()
        assert r["llm"]["source"] == "llm" and r["world"]["source"] == "world"
        assert r["route"]["mode"] == "shadow" and "STUB" in r["note"]
        assert c.get("/api/router/side-by-side", params={"outlet_id": "nope"}).status_code == 404
