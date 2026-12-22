"""Referee: pre-registration, allowed sources, MAE math, shock exclusion, and a 14-day backtest."""

import time
from datetime import date, datetime, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from mycelium.api.routes_referee import make_router
from mycelium.contracts import Outcome, OutcomeSource, Prediction, PredictionSource
from mycelium.referee import DisallowedOutcomeSource, NaiveBaseline, PreRegistrationError, RefereeError, SqliteReferee
from mycelium.referee.backtest import run_backtest, run_backtest_detailed
from mycelium.runtime import bootstrap
from mycelium.seed import load_company
from mycelium.store import Database

T = "prep.quantity"
NOW = datetime(2026, 12, 20, 23, 0, tzinfo=timezone.utc)


def pred(source, p50) -> Prediction:
    return Prediction(source=source, outcomes={"portions_p50": p50}, confidence=0.5)


def outcome(actual, shocks=(), source=OutcomeSource.GROUND_TRUTH_GENERATOR) -> Outcome:
    return Outcome(source=source, values={"portions": actual}, observed_at=NOW, external_shocks=list(shocks))


@pytest.fixture
def ref():
    return SqliteReferee(Database(":memory:"), "co")


def test_pre_registration_enforced(ref):
    with pytest.raises(PreRegistrationError):
        ref.record_outcome("d1", outcome(100))
    ref.log_predictions("d1", T, pred(PredictionSource.LLM, 90), pred(PredictionSource.WORLD, 98))
    ref.record_outcome("d1", outcome(100))
    with pytest.raises(RefereeError):  # outcomes and predictions are immutable
        ref.record_outcome("d1", outcome(101))
    with pytest.raises(RefereeError):
        ref.log_predictions("d1", T, pred(PredictionSource.LLM, 1), None)
    with pytest.raises(RefereeError):  # unknown decision type has no scoring target
        ref.log_predictions("d2", "nope", pred(PredictionSource.LLM, 1), None)
    with pytest.raises(RefereeError):  # swapped labels would corrupt the board
        ref.log_predictions("d3", T, pred(PredictionSource.WORLD, 1), None)


def test_disallowed_source_rejected(ref):
    ref.log_predictions("d1", T, pred(PredictionSource.LLM, 90), pred(PredictionSource.WORLD, 98))
    # the contract enum has no 'simulation' value, so build the bad outcome bypassing validation
    bad = Outcome.model_construct(source="simulation", values={"portions": 100.0}, observed_at=NOW,
                                  external_shocks=[], note="")
    with pytest.raises(DisallowedOutcomeSource):
        ref.record_outcome("d1", bad)
    for ok in (OutcomeSource.REAL_SERIES, OutcomeSource.OWNER_REPORTED, OutcomeSource.ARITHMETIC):
        r = SqliteReferee(Database(":memory:"), "co")
        r.log_predictions("d", T, pred(PredictionSource.LLM, 1), None)
        r.record_outcome("d", outcome(1, source=ok))


def test_mae_math_hand_case(ref):
    # actuals 100, 200, 300; llm errs 10, 30, 20 (mae 20); world errs 5, 10, 40 (mae 55/3)
    for i, (a, llm, world) in enumerate([(100, 110, 95), (200, 170, 210), (300, 280, 340)]):
        ref.log_predictions(f"d{i}", T, pred(PredictionSource.LLM, llm), pred(PredictionSource.WORLD, world))
        ref.record_outcome(f"d{i}", outcome(a))
    row = ref.scoreboard(T).row(T)
    assert row.sample_count == 3 and row.shocked_count == 0
    assert row.llm_mae == pytest.approx(20.0)
    assert row.world_mae == pytest.approx(55 / 3, abs=1e-3)
    assert row.world_win_rate == pytest.approx(2 / 3, abs=1e-3)  # world closer on d0, d1; LLM on d2
    assert row.window_start is not None and row.window_end is not None
    assert ref.scoreboard().row(T).sample_count == 3  # decision_type=None lists every scored type
    assert ref.scoreboard("price.change").row("price.change").sample_count == 0


def test_single_source_and_missing_actual(ref):
    ref.log_predictions("a", T, pred(PredictionSource.LLM, 90), None)
    ref.record_outcome("a", outcome(100))
    ref.log_predictions("b", T, None, pred(PredictionSource.WORLD, 90))
    ref.record_outcome("b", Outcome(source=OutcomeSource.ARITHMETIC, values={"other": 1.0}, observed_at=NOW))
    row = ref.scoreboard(T).row(T)
    assert (row.sample_count, row.llm_mae, row.world_mae, row.world_win_rate) == (1, 10.0, None, None)


def test_shocked_samples_excluded_unless_asked(ref):
    cases = [("a", 100, 110, 100, []), ("b", 100, 150, 105, ["heavy_rain"]), ("c", 100, 120, 100, [])]
    for did, actual, llm, world, shocks in cases:
        ref.log_predictions(did, T, pred(PredictionSource.LLM, llm), pred(PredictionSource.WORLD, world))
        ref.record_outcome(did, outcome(actual, shocks))
    clean = ref.scoreboard(T).row(T)
    assert (clean.sample_count, clean.shocked_count) == (2, 1)
    assert clean.llm_mae == pytest.approx(15.0) and clean.world_mae == pytest.approx(0.0)
    assert clean.world_win_rate == 1.0
    allr = ref.scoreboard(T, include_shocked=True).row(T)
    assert (allr.sample_count, allr.shocked_count) == (3, 1)
    assert allr.llm_mae == pytest.approx(80 / 3, abs=1e-3)
    # since filter: nothing observed after the outcomes' time
    assert ref.scoreboard(T, since=datetime(2026, 12, 21)).row(T).sample_count == 0


def test_baseline_is_a_labelled_stub_that_ignores_drivers():
    b = NaiveBaseline()
    p = b.predict_prep("hyd-banjara", date(2026, 12, 19), None)  # a Saturday, no history
    assert p.source == PredictionSource.LLM and p.drivers_used == []
    assert "llm_stub" in p.rationale and any("STUB" in a for a in p.assumptions)
    assert p.outcomes["portions_p50"] == pytest.approx(400 * 1.25)
    hist = {date(2026, 12, d): 500.0 * [0.95, 0.95, 0.95, 1.0, 1.1, 1.25, 1.2][date(2026, 12, d).weekday()] for d in range(1, 15)}
    assert b.predict_prep("hyd-banjara", date(2026, 12, 15), hist).outcomes["portions_p50"] == pytest.approx(475.0, abs=0.2)
    # history from the future of `day` is never used
    assert b.predict_prep("x", date(2026, 12, 5), {date(2026, 12, 9): 9999.0}).outcomes["portions_p50"] == pytest.approx(400 * 1.25)  # Saturday


def test_14_day_backtest(capsys):
    company, db = load_company(), Database(":memory:")
    events = []
    t0 = time.time()
    run = run_backtest_detailed(company, db, date(2026, 12, 1), 14, emit=lambda t, c, p: events.append((t, p)))
    secs = time.time() - t0
    row = run.scoreboard.row(T)
    print(f"\nBACKTEST 14d x {len(run.decision_ids) // 14} outlets in {secs:.1f}s: n={row.sample_count} "
          f"shocked={row.shocked_count} llm_mae={row.llm_mae} world_mae={row.world_mae} "
          f"world_win_rate={row.world_win_rate}  window {row.window_start}..{row.window_end}")
    assert secs < 20
    assert row.sample_count > 0 and row.llm_mae is not None and row.world_mae is not None
    assert run.n_new == len(run.decision_ids) == len(events) and run.n_reused == 0
    assert all(str(t) == "outcome.observed" for t, _ in events)
    # idempotent: a rerun adds no samples and gives the same board
    again = run_backtest(company, db, date(2026, 12, 1), 14)
    assert again.row(T).sample_count == row.sample_count and again.row(T).world_mae == row.world_mae
    # every sample was pre-registered before its outcome
    ref = SqliteReferee(db, company.id)
    assert all(ref.has_prediction(d) and ref.has_outcome(d) for d in run.decision_ids)
    # a window with no observed weather cached is refused, not invented
    with pytest.raises(ValueError):
        run_backtest(company, db, date(2027, 3, 1), 3)


def test_routes(tmp_path):
    org = bootstrap(load_company(), tmp_path / "r.db")
    app = FastAPI()
    app.include_router(make_router(lambda: org))
    c = TestClient(app)
    empty = c.get("/api/referee/scoreboard").json()
    assert empty["scoreboard"]["rows"] == {} and empty["limits"]
    r = c.post("/api/referee/backtest", json={"start_day": "2026-12-01", "days": 3, "outlet_ids": ["hyd-banjara"]})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["run"]["n_scored"] == 3 and body["scoreboard"]["rows"][T]["sample_count"] + \
        body["scoreboard"]["rows"][T]["shocked_count"] >= 3
    got = c.get("/api/referee/scoreboard", params={"include_shocked": True}).json()["scoreboard"]["rows"][T]
    assert got["sample_count"] == 3
    assert [e.type.value for e in org.bus.replay(org.config.id) if e.type.value == "outcome.observed"] == ["outcome.observed"] * 3
    assert c.post("/api/referee/backtest", json={"start_day": "2026-12-01", "days": 1, "outlet_ids": ["nope"]}).status_code == 400
    org.close()


def test_calibration_quantile_reliability(ref):
    # 10 world forecasts with p10=90, p50=100, p90=110; actuals 85..130 in steps of 5 (two shocked, excluded)
    for i, a in enumerate([85, 95, 100, 100, 105, 108, 112, 115, 120, 130]):
        w = Prediction(source=PredictionSource.WORLD, outcomes={"portions_p10": 90, "portions_p50": 100,
                                                                "portions_p90": 110}, confidence=0.6)
        ref.log_predictions(f"c{i}", T, None, w)
        ref.record_outcome(f"c{i}", outcome(a, shocks=["rain"] if i >= 8 else ()))
    ref.log_predictions("llm_only", T, pred(PredictionSource.LLM, 100), None)  # no world quantiles: ignored
    ref.record_outcome("llm_only", outcome(100))
    cal = ref.calibration(T)
    assert cal["n"] == 8
    got = {p["stated"]: p["observed"] for p in cal["points"]}
    # actuals 85,95,100,100,105,108,112,115: ≤90 → 1, ≤100 → 4, ≤110 → 6
    assert got == {0.1: 0.125, 0.5: 0.5, 0.9: 0.75}
    assert cal["band"] == {"stated": 0.8, "observed": 0.625}  # 95,100,100,105,108 inside [90,110]
    assert ref.calibration(T, include_shocked=True)["n"] == 10
    assert ref.calibration("price.change")["n"] == 0
