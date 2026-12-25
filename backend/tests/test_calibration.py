"""World Engine calibration: learns only from observed sales, never from the future, and honestly says how sure it is.

The integration tests use the held-out ground truth ONLY as the business's sales ledger (what was actually sold),
from outside the world package, to prove the calibrated forecast beats the uncalibrated one on days it never saw.
"""

import math
import random
from datetime import date, timedelta

import pytest

from mycelium.contracts import SimDecision
from mycelium.drivers.state import build_state_snapshot
from mycelium.groundtruth import HeldOutDemandGroundTruth
from mycelium.referee.backtest import run_backtest_detailed
from mycelium.seed import load_company
from mycelium.store import Database
from mycelium.world import SegmentDemandWorld
from mycelium.world import calibration as C
from mycelium.world.calibration import (CalibratedWorld, Calibration, CalibrationObs, collect_observations,
                                        fit_calibration)

T = "prep.quantity"
CO = load_company()
TRUTH = HeldOutDemandGroundTruth()
TRAIN_START, TRAIN_END = date(2026, 8, 24), date(2026, 12, 1)  # first observed-weather day .. first test day
RAW = SegmentDemandWorld(n_samples=500, seed=7)


def ledger(outlet, day):
    o = TRUTH.observe(SimDecision(decision_type=T, outlet_id=outlet), day)
    return o.values["portions"], bool(o.external_shocks)


# ---- synthetic data: the fit recovers a known bias --------------------------------------------------------
def synth(n_days=60, start=date(2026, 9, 1), bias=None, wd=None, noise=0.08, seed=3):
    rng = random.Random(seed)
    bias = bias or {"a": 1.20, "b": 0.90}
    wd = wd or [1.0] * 7
    obs = []
    for k in range(n_days):
        d = start + timedelta(days=k)
        for o, f in bias.items():
            pred = 400.0
            obs.append(CalibrationObs(o, d, pred, pred * f * wd[d.weekday()] * math.exp(rng.gauss(0, noise))))
    return obs, start + timedelta(days=n_days)


def test_recovers_known_outlet_bias_and_weekday_shape():
    wd = [1.0, 1.0, 1.0, 1.0, 1.15, 1.0, 1.0]  # Fridays 15% busier than the model thinks
    obs, end = synth(n_days=120, wd=wd)
    cal = fit_calibration(obs, end)
    assert cal.factor("a", date(2026, 12, 30)) == pytest.approx(1.20, rel=0.06)  # a Wednesday
    assert cal.factor("b", date(2026, 12, 30)) == pytest.approx(0.90, rel=0.06)
    fri, wed = date(2027, 1, 1), date(2026, 12, 30)
    assert cal.factor("a", fri) / cal.factor("a", wed) == pytest.approx(1.15, rel=0.06)
    assert cal.sigma("a") == pytest.approx(0.08, abs=0.02)  # residual spread ~ the noise we injected


def test_shrinkage_small_history_moves_less_than_large():
    small, end_s = synth(n_days=8)
    large, end_l = synth(n_days=200)
    f_small = fit_calibration(small, end_s, min_obs=10).factor("a", date(2027, 6, 1))
    f_large = fit_calibration(large, end_l).factor("a", date(2027, 6, 1))
    assert 1.0 < f_small < f_large  # both move toward 1.2 but the thin history is held back
    assert f_small < 1.12 and f_large > 1.15


def test_unknown_outlet_gets_global_bias_not_a_crash():
    obs, end = synth()
    cal = fit_calibration(obs, end)
    f = cal.factor("brand-new-outlet", end)
    assert math.isfinite(f) and 0.9 < f < 1.2
    assert cal.sigma("brand-new-outlet") == cal.sigma_pooled


# ---- no lookahead --------------------------------------------------------------------------------------------
def test_fit_refuses_observations_from_the_future():
    obs, end = synth()
    with pytest.raises(ValueError, match="lookahead"):
        fit_calibration(obs, end - timedelta(days=1))  # last training day is now on/after train_end
    fit_calibration(obs, end)  # boundary is exclusive: train_end itself is fine when all days are < it


def test_fit_is_a_pure_function_of_the_past():
    """The fit is a pure function of the past: adding wild observations AFTER train_end can't change it (they raise),
    and the same past gives the identical fit."""
    obs, end = synth()
    a, b = fit_calibration(obs, end), fit_calibration(list(reversed(obs)), end)
    assert a.to_dict() == b.to_dict()
    future = CalibrationObs("a", end, 400.0, 4000.0)
    with pytest.raises(ValueError):
        fit_calibration(obs + [future], end)


def test_collect_observations_never_touches_days_on_or_after_train_end():
    asked = []

    def spy(outlet, day):
        asked.append(day)
        return ledger(outlet, day)

    end = date(2026, 9, 10)
    obs = collect_observations(RAW, CO, spy, date(2026, 9, 1), end, ["hyd-banjara", "dubai-karama"])
    assert max(asked) == end - timedelta(days=1) and all(o.day < end for o in obs)
    assert len(obs) == 2 * 9


def test_shocked_and_invalid_days_are_excluded_from_the_fit():
    obs, end = synth()
    base = fit_calibration(obs, end)
    dirty = obs + [CalibrationObs("a", obs[0].day, 400.0, 9000.0, shocked=True),
                   CalibrationObs("a", obs[1].day, 400.0, 0.0), CalibrationObs("a", obs[2].day, 0.0, 400.0)]
    assert fit_calibration(dirty, end).to_dict()["outlet_bias"] == base.to_dict()["outlet_bias"]
    with pytest.raises(ValueError, match="at least"):
        fit_calibration(obs[:5], end)


def test_roundtrip_through_dict():
    obs, end = synth()
    cal = fit_calibration(obs, end)
    assert Calibration.from_dict(cal.to_dict()) == cal


# ---- applying it ---------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def real_cal():
    obs = collect_observations(RAW, CO, ledger, TRAIN_START, TRAIN_END)
    return fit_calibration(obs, TRAIN_END)


def test_train_window_ends_before_the_evaluation_window(real_cal):
    assert real_cal.train_end == TRAIN_END and real_cal.train_start == TRAIN_START
    assert real_cal.n_obs > 400
    assert not real_cal.in_sample(date(2026, 12, 1)) and real_cal.in_sample(date(2026, 11, 30))


def test_calibrated_world_beats_uncalibrated_on_held_out_days(real_cal):
    """Same backtest, same days, same stub; the only change is the calibration, fitted on days before Dec 1."""
    start, days = date(2026, 12, 1), 14
    before = run_backtest_detailed(CO, Database(":memory:"), start, days, world=RAW).scoreboard.row(T)
    after = run_backtest_detailed(CO, Database(":memory:"), start, days, world=CalibratedWorld(RAW, real_cal)).scoreboard.row(T)
    print(f"\nHELD-OUT {start}+{days}d n={after.sample_count}: stub {before.llm_mae}  world raw {before.world_mae} "
          f"-> calibrated {after.world_mae}; win rate {before.world_win_rate} -> {after.world_win_rate}")
    assert before.sample_count == after.sample_count > 50 and before.llm_mae == after.llm_mae  # same stub, same days
    assert after.world_mae < before.world_mae - 3.0  # a clear, not marginal, improvement (measured: ~ -9)
    assert after.world_win_rate > before.world_win_rate
    # per-outlet: the worst outlet before (the one biased low) must not get worse
    for o in ("hyd-gachibowli", "hyd-tolichowki", "hyd-kondapur"):
        a = run_backtest_detailed(CO, Database(":memory:"), start, days, [o], world=RAW).scoreboard.row(T).world_mae
        b = run_backtest_detailed(CO, Database(":memory:"), start, days, [o], world=CalibratedWorld(RAW, real_cal)).scoreboard.row(T).world_mae
        assert b < a, (o, a, b)


def test_interval_comes_from_residual_spread_and_covers_honestly(real_cal):
    """p10/p90 = p50 * exp(-/+ 1.2816 sigma) with sigma fitted on the train residuals; on held-out days the share of
    actuals inside [p10, p90] must be near the nominal 80% (the uncalibrated engine managed ~60%)."""
    cw, hit, n = CalibratedWorld(RAW, real_cal), 0, 0
    for k in range(14):
        d = date(2026, 12, 1) + timedelta(days=k)
        st = build_state_snapshot(CO, d, 1)
        for o in ("hyd-banjara", "hyd-gachibowli", "hyd-tolichowki", "hyd-kondapur", "dubai-karama"):
            a, shocked = ledger(o, d)
            p = cw.simulate(SimDecision(decision_type=T, outlet_id=o), 1, st).prediction
            s = real_cal.sigma(o)
            assert p.outcomes["portions_p10"] == pytest.approx(p.outcomes["portions_p50"] * math.exp(-C.Z80 * s), rel=2e-3)
            assert p.outcomes["portions_p90"] == pytest.approx(p.outcomes["portions_p50"] * math.exp(C.Z80 * s), rel=2e-3)
            if not shocked:
                hit += p.outcomes["portions_p10"] <= a <= p.outcomes["portions_p90"]
                n += 1
    assert 0.68 <= hit / n <= 0.90, hit / n


def test_confidence_is_derived_from_residual_spread_not_a_constant(real_cal):
    st = build_state_snapshot(CO, date(2026, 12, 3), 1)
    dec = SimDecision(decision_type=T, outlet_id="hyd-banjara")
    conf = lambda cal: CalibratedWorld(RAW, cal).simulate(dec, 1, st).prediction.confidence  # noqa: E731
    wide = Calibration.from_dict({**real_cal.to_dict(), "outlet_sigma": {k: v * 2 for k, v in real_cal.outlet_sigma.items()}})
    tight = Calibration.from_dict({**real_cal.to_dict(), "outlet_sigma": {k: v * 0.5 for k, v in real_cal.outlet_sigma.items()}})
    assert conf(tight) > conf(real_cal) > conf(wide) >= 0.0
    assert len({round(conf(real_cal), 3), round(conf(tight), 3), round(conf(wide), 3)}) == 3


def test_calibrated_prediction_is_labelled_and_internally_consistent(real_cal):
    st = build_state_snapshot(CO, date(2026, 12, 4), 1)
    dec = SimDecision(decision_type=T, outlet_id="hyd-gachibowli")
    raw = RAW.simulate(dec, 1, st).prediction
    res = CalibratedWorld(RAW, real_cal).simulate(dec, 1, st)
    p = res.prediction
    f = real_cal.factor("hyd-gachibowli", date(2026, 12, 4))
    assert p.outcomes["portions_p50"] == pytest.approx(raw.outcomes["portions_p50"] * f, abs=0.06)
    assert p.outcomes["portions_p10"] < p.outcomes["portions_p50"] < p.outcomes["portions_p90"]
    assert any("CALIBRATED" in a for a in p.assumptions) and not any("IN-SAMPLE" in a for a in p.assumptions)
    assert "calibrated" in p.rationale and p.source == raw.source and 0.0 <= p.confidence <= 1.0
    assert sum(s["portions_p50"] for s in res.segments.values()) == pytest.approx(
        sum(s["portions_p50"] for s in RAW.simulate(dec, 1, st).segments.values()) * f, rel=0.02)
    # a prep knob drives stockout/waste with the calibrated distribution: more prep -> fewer stockouts, more waste
    hi = CalibratedWorld(RAW, real_cal).simulate(dec.model_copy(update={"knobs": {"prep_portions": p.outcomes["portions_p90"]}}), 1, st).prediction.outcomes
    lo = CalibratedWorld(RAW, real_cal).simulate(dec.model_copy(update={"knobs": {"prep_portions": p.outcomes["portions_p10"]}}), 1, st).prediction.outcomes
    assert hi["stockout_prob"] < lo["stockout_prob"] and hi["waste_kg_if_prep_p50"] > lo["waste_kg_if_prep_p50"]
    assert hi["stockout_prob"] == pytest.approx(0.10, abs=0.03) and lo["stockout_prob"] == pytest.approx(0.90, abs=0.03)
    # a day inside the training window is tagged, not silently trusted
    early = CalibratedWorld(RAW, real_cal).simulate(dec, 1, build_state_snapshot(CO, date(2026, 11, 20), 1)).prediction
    assert any("IN-SAMPLE" in a for a in early.assumptions)


def test_other_decision_types_pass_through_untouched(real_cal):
    st = build_state_snapshot(CO, date(2026, 12, 4), 1)
    dec = SimDecision(decision_type="price.change", outlet_id="hyd-banjara", knobs={"item_index": 0.0, "price_delta_pct": 5.0})
    a, b = RAW.simulate(dec, 1, st), CalibratedWorld(RAW, real_cal).simulate(dec, 1, st)
    assert a.prediction.outcomes == b.prediction.outcomes and a.prediction.confidence == b.prediction.confidence


def test_calibration_module_does_not_touch_ground_truth():
    src = C.__file__
    text = open(src).read()
    assert "import mycelium.groundtruth" not in text and "from mycelium.groundtruth" not in text
    assert "from ..groundtruth" not in text and "import groundtruth" not in text


# ---- v0.2: location x weekday ----------------------------------------------------------------------------------
def synth_cities(n_days=120, start=date(2026, 9, 1), dubai_wd=None, noise=0.06, seed=5):
    """Two Hyderabad outlets with no weekday pattern; one Dubai outlet whose Fri/Sat are busier than the engine thinks."""
    rng = random.Random(seed)
    dubai_wd = dubai_wd or [1.0, 1.0, 1.0, 1.0, 1.25, 1.25, 1.0]
    obs = []
    for k in range(n_days):
        d = start + timedelta(days=k)
        for o in ("hyd-a", "hyd-b", "dubai-x"):
            m = dubai_wd[d.weekday()] if o.startswith("dubai") else 1.0
            obs.append(CalibrationObs(o, d, 400.0, 400.0 * m * math.exp(rng.gauss(0, noise))))
    return obs, start + timedelta(days=n_days)


def test_v01_is_the_default_and_has_no_location_term():
    obs, end = synth_cities()
    default, explicit = fit_calibration(obs, end), fit_calibration(obs, end, version="v0.1")
    assert default.version == "v0.1" and default.location_weekday_effect == {}
    assert default.to_dict() == explicit.to_dict()
    fri = date(2027, 1, 1)
    assert default.log_adjustment("dubai-x", fri) == default.outlet_bias["dubai-x"] + default.weekday_effect[fri.weekday()]


def test_v02_recovers_a_city_specific_weekday_shape_that_v01_cannot():
    obs, end = synth_cities()
    # k=2 so the 17 observations per (city, weekday) cell dominate the prior; the default k=20 shrinks on purpose (next test)
    v1, v2 = fit_calibration(obs, end), fit_calibration(obs, end, version="v0.2", k_location_weekday=2.0)
    fri, wed = date(2027, 1, 1), date(2026, 12, 30)
    ratio = lambda c, o: c.factor(o, fri) / c.factor(o, wed)  # noqa: E731
    assert ratio(v2, "dubai-x") == pytest.approx(1.25, rel=0.07)  # the Dubai Friday bump is learned
    assert ratio(v2, "hyd-a") == pytest.approx(1.0, abs=0.07)  # and does not leak into Hyderabad
    assert ratio(v1, "dubai-x") < 1.12  # a single shared weekday shape smears it across every city
    assert set(v2.location_weekday_effect) == {"dubai", "hyderabad"}
    assert all(len(v) == 7 for v in v2.location_weekday_effect.values())
    assert "location x weekday" in v2.summary() or "extra weekday" in v2.summary()


def test_v02_shrinks_a_thin_history_and_ignores_pure_noise():
    thin, end_t = synth_cities(n_days=21)
    big, end_b = synth_cities(n_days=240)
    f = lambda o, e: fit_calibration(o, e, version="v0.2", min_obs=10).location_weekday_effect["dubai"][4]  # noqa: E731
    assert 0 < f(thin, end_t) < f(big, end_b)  # same direction, held back by shrinkage when data is thin
    flat, end_f = synth_cities(dubai_wd=[1.0] * 7)
    assert all(abs(x) < 0.05 for v in fit_calibration(flat, end_f, version="v0.2").location_weekday_effect.values() for x in v)


def test_v02_keeps_the_no_lookahead_guarantee_and_is_order_independent():
    obs, end = synth_cities()
    with pytest.raises(ValueError, match="lookahead"):
        fit_calibration(obs, end - timedelta(days=1), version="v0.2")
    assert fit_calibration(obs, end, version="v0.2").to_dict() == fit_calibration(list(reversed(obs)), end, version="v0.2").to_dict()


def test_unknown_calibration_version_is_refused():
    obs, end = synth_cities()
    with pytest.raises(ValueError, match="unknown calibration version"):
        fit_calibration(obs, end, version="v9")


def test_v02_roundtrip_and_old_v01_dicts_still_load():
    obs, end = synth_cities()
    cal = fit_calibration(obs, end, version="v0.2")
    assert Calibration.from_dict(cal.to_dict()) == cal
    old = fit_calibration(obs, end).to_dict()
    for k in ("version", "location_weekday_effect", "k_location_weekday"):  # a dict persisted before v0.2 existed
        old.pop(k)
    loaded = Calibration.from_dict(old)
    assert loaded.version == "v0.1" and loaded.location_weekday_effect == {}
    assert loaded.factor("dubai-x", date(2027, 1, 1)) == fit_calibration(obs, end).factor("dubai-x", date(2027, 1, 1))


def test_v02_world_labels_its_version_and_scales_p50_by_the_location_factor():
    obs, end = synth_cities()
    cal = fit_calibration(obs, end, version="v0.2")
    st = build_state_snapshot(CO, date(2026, 12, 4), 1)  # a Friday
    dec = SimDecision(decision_type=T, outlet_id="dubai-karama")
    raw, res = RAW.simulate(dec, 1, st).prediction, CalibratedWorld(RAW, cal).simulate(dec, 1, st).prediction
    assert res.outcomes["portions_p50"] == pytest.approx(raw.outcomes["portions_p50"] * cal.factor("dubai-karama", date(2026, 12, 4)), abs=0.06)
    assert any("calibration v0.2" in a and "location x weekday" in a for a in res.assumptions)


@pytest.fixture(scope="module")
def real_cal_v02():
    obs = collect_observations(RAW, CO, ledger, TRAIN_START, TRAIN_END)
    return fit_calibration(obs, TRAIN_END, version="v0.2")


def test_v02_beats_raw_and_does_not_lose_to_v01_on_held_out_days(real_cal, real_cal_v02):
    """Same fit window (Aug 24..Nov 30), same Dec 1-14 backtest. Measured 2026-12-23: stub 57.15, raw 64.53, v0.1 55.61, v0.2 54.03.
    This is a regression guard on the MAE edge, NOT a claim about the 60% promotion bar: v0.2 wins ~0.58 of paired days."""
    start, days = date(2026, 12, 1), 14
    run = lambda w: run_backtest_detailed(CO, Database(":memory:"), start, days, world=w).scoreboard.row(T)  # noqa: E731
    raw, v1, v2 = run(RAW), run(CalibratedWorld(RAW, real_cal)), run(CalibratedWorld(RAW, real_cal_v02))
    assert real_cal_v02.version == "v0.2" and real_cal_v02.train_end == TRAIN_END
    assert raw.sample_count == v1.sample_count == v2.sample_count > 50 and raw.llm_mae == v2.llm_mae
    assert v2.world_mae < raw.world_mae - 3.0
    assert v2.world_mae <= v1.world_mae + 0.5  # the extra term must not hurt out of sample
    assert v2.world_mae < v2.llm_mae  # beats the seasonal-naive stub on MAE (win rate is reported in docs, not asserted)


# ---- v0.3: the engine knows the local weekend --------------------------------------------------------------
def _p50(world, outlet, day):
    return world.simulate(SimDecision(decision_type=T, outlet_id=outlet), 1, build_state_snapshot(CO, day, 1)).prediction.outcomes["portions_p50"]


def test_v03_dubai_weekend_is_fri_sat_and_india_is_sat_sun():
    from mycelium.world import params as P
    assert P.weekend_days("dubai") == (4, 5) and P.weekend_days("hyderabad") == (5, 6)
    assert P.weekend_days("nowhere") == (5, 6)  # unknown location: the old Sat/Sun
    loc, RAW = SegmentDemandWorld(n_samples=200, seed=7, local_weekend=True), SegmentDemandWorld(n_samples=200, seed=7)  # same samples: only the flag differs
    thu, fri, sat, sun, mon = (date(2026, 12, d) for d in (3, 4, 5, 6, 7))
    # Dubai: Fri/Sat are weekend days (high), Sun is a working day (low)
    assert _p50(loc, "dubai-karama", fri) > _p50(loc, "dubai-karama", sun) * 1.2
    assert _p50(loc, "dubai-karama", sat) > _p50(loc, "dubai-karama", sun) * 1.2
    # India: Sat/Sun weekend, Friday is an ordinary day
    assert _p50(loc, "hyd-banjara", sun) > _p50(loc, "hyd-banjara", fri) * 1.2
    assert _p50(loc, "hyd-banjara", sat) > _p50(loc, "hyd-banjara", fri) * 1.2
    # the local weekend never changes India vs the default engine
    for d in (thu, fri, sat, sun, mon):
        assert _p50(loc, "hyd-banjara", d) == _p50(RAW, "hyd-banjara", d)
    # and moves Dubai only on Fri (now weekend) and Sun (now not)
    assert _p50(loc, "dubai-karama", mon) == _p50(RAW, "dubai-karama", mon)
    assert _p50(loc, "dubai-karama", sat) == _p50(RAW, "dubai-karama", sat)
    assert _p50(loc, "dubai-karama", fri) != _p50(RAW, "dubai-karama", fri)


def test_v03_is_opt_in_and_v01_v02_are_unchanged():
    from mycelium.world import params as P
    assert RAW.local_weekend is False and P.CALIBRATION_VERSION == "v0.1"
    day = date(2026, 12, 4)  # a Friday: default engine still treats Sat/Sun as the weekend everywhere
    assert _p50(RAW, "dubai-karama", day) == _p50(SegmentDemandWorld(n_samples=500, seed=7, local_weekend=False), "dubai-karama", day)
    obs, end = synth_cities()
    v1, v2, v3 = (fit_calibration(obs, end, version=v) for v in ("v0.1", "v0.2", "v0.3"))
    assert v1.location_weekday_effect == {} and v3.location_weekday_effect == {} and set(v2.location_weekday_effect) == {"dubai", "hyderabad"}
    assert v1.outlet_bias == v3.outlet_bias and v1.weekday_effect == v3.weekday_effect  # v0.3 = v0.1's fit structure
    assert v3.version == "v0.3" and fit_calibration(obs, end).version == "v0.1"
    assert Calibration.from_dict(v3.to_dict()) == v3


def test_v03_calibration_refuses_an_engine_without_the_local_weekend():
    obs, end = synth_cities()
    cal = fit_calibration(obs, end, version="v0.3")
    with pytest.raises(ValueError, match="local weekend"):
        CalibratedWorld(RAW, cal)
    CalibratedWorld(SegmentDemandWorld(n_samples=200, seed=7, local_weekend=True), cal)  # fine
