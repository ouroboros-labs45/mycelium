"""World Engine + real-driver feeds + held-out ground truth."""

import socket
import urllib.request
from datetime import date, datetime, timedelta

import pytest

from mycelium.contracts import (DriverFeed, DriverKind, DriverValue, GroundTruth, OutcomeSource, SimDecision,
                                StateSnapshot, WorldEngine)
from mycelium.drivers import ALL_DRIVERS, CompositeFeed
from mycelium.drivers.mandi import MandiFeed, fetch_agmarknet, parse_agmarknet
from mycelium.drivers.state import build_state_snapshot, outlet_ids
from mycelium.groundtruth import HeldOutDemandGroundTruth
from mycelium.seed import load_company
from mycelium.world import SegmentDemandWorld

CO = load_company()
DEC = SimDecision(decision_type="prep.quantity", outlet_id="hyd-banjara")
WEEKDAY = date(2026, 12, 23)  # Wednesday, in forecast + cricket-checked window, no festival


def sim(day=WEEKDAY, state=None, decision=DEC, horizon=1, seed=7):
    state = state or build_state_snapshot(CO, day, horizon)
    return SegmentDemandWorld(seed=seed).simulate(decision, horizon, state)


def with_drivers(state: StateSnapshot, **over) -> StateSnapshot:
    """Replace driver values (name -> (value, real)) on every day for every location."""
    out = []
    for v in state.drivers:
        if v.driver in over:
            val, real = over[v.driver]
            v = v.model_copy(update={"value": val, "real": real})
        out.append(v)
    return state.model_copy(update={"drivers": out})


def test_protocols():
    assert isinstance(SegmentDemandWorld(), WorldEngine)
    assert isinstance(HeldOutDemandGroundTruth(), GroundTruth)
    assert isinstance(CompositeFeed(), DriverFeed)


def test_deterministic_with_seed():
    a, b = sim(), sim()
    assert a.prediction == b.prediction and a.segments == b.segments and a.seed == b.seed
    assert sim(seed=8).prediction.outcomes != a.prediction.outcomes


def test_shape_and_ranges():
    r = sim(decision=DEC.model_copy(update={"knobs": {"prep_portions": 520.0}}))
    o = r.prediction.outcomes
    assert o["portions_p10"] < o["portions_p50"] < o["portions_p90"]
    assert 0 <= o["stockout_prob"] <= 1 and o["waste_kg_if_prep_p50"] >= 0 and o["prep_portions"] == 520.0
    assert r.prediction.source.value == "world" and r.narrative == "" and r.n_samples == 500
    assert set(r.segments) == {"families", "students", "office_lunch", "late_night"}  # no iftar outside Ramadan
    # more prep -> more waste, fewer stockouts
    hi = sim(decision=DEC.model_copy(update={"knobs": {"prep_portions": 700.0}})).prediction.outcomes
    lo = sim(decision=DEC.model_copy(update={"knobs": {"prep_portions": 350.0}})).prediction.outcomes
    assert hi["waste_kg_if_prep_p50"] > lo["waste_kg_if_prep_p50"] and hi["stockout_prob"] < lo["stockout_prob"]


def test_confidence_in_range_and_drops_when_drivers_assumed():
    real = sim().prediction
    assert 0 <= real.confidence <= 1
    st = build_state_snapshot(CO, WEEKDAY, 1)
    assumed = sim(state=with_drivers(st, **{n: (v, False) for n, v in
                                           [("weather.tmax_c", 28.0), ("weather.rain_mm", 0.0), ("cricket.ind_match", 0.0),
                                            ("ramadan.day", 0.0), ("calendar.feast", 0.0), ("calendar.party", 0.0),
                                            ("calendar.holiday", 0.0), ("calendar.public_holiday", 0.0)]})).prediction
    assert assumed.confidence < real.confidence
    assert len(assumed.assumptions) > len(real.assumptions)
    assert any("weather.rain_mm" in a and "assumed" in a for a in assumed.assumptions)
    # outside the curated cricket/calendar window the feed itself says "assumed"
    v = CompositeFeed().get("cricket.ind_match", "hyderabad", date(2026, 11, 1), date(2026, 11, 1))[0]
    assert v.real is False


def test_drivers_used_and_real_flags_honest():
    st = build_state_snapshot(CO, date(2026, 12, 25), 1)  # Christmas, Friday
    p = sim(state=st).prediction
    assert p.drivers_used and "calendar.feast" in p.drivers_used
    flags = {v.driver: v.real for v in st.drivers if v.location == "hyderabad"}
    for name in p.drivers_used:
        if name.startswith("agmarknet"):
            assert flags[name] is False  # no DATA_GOV_IN_KEY cache: labelled assumed
        elif name in flags:
            assert flags[name] is True
    # a neutral day: no festival/rain/match/weekend -> those drivers are not claimed
    p2 = sim().prediction
    assert not {"calendar.feast", "calendar.party", "weather.rain_mm", "cricket.ind_match", "ramadan.day"} & set(p2.drivers_used)


def test_rain_lowers_dine_in_raises_delivery():
    st = build_state_snapshot(CO, WEEKDAY, 1)
    dry = sim(state=with_drivers(st, **{"weather.rain_mm": (0.0, True)}))
    wet = sim(state=with_drivers(st, **{"weather.rain_mm": (20.0, True)}))
    assert wet.prediction.outcomes["portions_p50"] < dry.prediction.outcomes["portions_p50"]
    assert "weather.rain_mm" in wet.prediction.drivers_used
    for seg in ("families", "students"):
        assert wet.segments[seg]["dine_in_p50"] < dry.segments[seg]["dine_in_p50"]
        assert wet.segments[seg]["delivery_p50"] > dry.segments[seg]["delivery_p50"]


def test_festival_weekend_cricket_ramadan_directions():
    st = build_state_snapshot(CO, WEEKDAY, 1)
    base = sim(state=st).prediction.outcomes["portions_p50"]
    feast = sim(state=with_drivers(st, **{"calendar.feast": (1.0, True)})).prediction.outcomes["portions_p50"]
    assert feast > base
    hol = sim(state=with_drivers(st, **{"calendar.public_holiday": (1.0, True)})).prediction.outcomes["portions_p50"]
    assert hol < base  # lunch crowd stays home on a plain weekday holiday
    party = sim(state=with_drivers(st, **{"calendar.party": (1.0, True)}))
    assert party.segments["late_night"]["portions_p50"] > sim(state=st).segments["late_night"]["portions_p50"]
    sat = date(2026, 12, 26)
    assert sim(day=sat).prediction.outcomes["portions_p50"] > base
    match = sim(state=with_drivers(st, **{"cricket.ind_match": (19.0, True)}))
    assert match.segments["late_night"]["portions_p50"] > sim(state=st).segments["late_night"]["portions_p50"]
    assert "cricket.ind_match" in match.prediction.drivers_used
    # real calendar: Christmas Dec 25 2026 is a feast day, Dec 24 India v SL T20I starts 19:00
    xmas = build_state_snapshot(CO, date(2026, 12, 25), 1)
    assert any(v.driver == "calendar.feast" and v.value == 1 and v.real for v in xmas.drivers)
    t20 = build_state_snapshot(CO, date(2026, 12, 24), 1)
    assert any(v.driver == "cricket.ind_match" and v.value == 19.0 and v.real for v in t20.drivers)


def test_ramadan_adds_iftar_segment():
    rst = build_state_snapshot(CO, date(2027, 2, 15), 1)  # Ramadan 2027 (expected 9 Feb - 9 Mar in India)
    r = sim(state=rst)
    assert "iftar_crowd" in r.segments and "ramadan.day" in r.prediction.drivers_used
    assert r.segments["office_lunch"]["portions_p50"] < sim().segments["office_lunch"]["portions_p50"]
    dubai = build_state_snapshot(CO, date(2027, 2, 15), 1)
    dv = [v for v in dubai.drivers if v.driver == "ramadan.day" and v.location == "dubai"][0]
    assert dv.value == 1 and dv.real is False  # UAE start is assumed, and says so


def test_rule_agents():
    st = build_state_snapshot(CO, WEEKDAY, 1)
    def flagged(**kw):
        o = dict(st.outlets["hyd-banjara"], **kw)
        return st.model_copy(update={"outlets": {**st.outlets, "hyd-banjara": o}})
    base = sim(state=st).prediction.outcomes
    promo = sim(state=flagged(competitor_promo=True))
    assert promo.prediction.outcomes["portions_p50"] < base["portions_p50"]
    assert "platform.competitor_promo" in promo.prediction.drivers_used
    late = sim(state=flagged(supplier_delay=True), decision=DEC.model_copy(update={"knobs": {"prep_portions": 640.0}}))
    assert late.prediction.outcomes["capacity_portions"] < base["capacity_portions"]
    ontime = sim(state=st, decision=DEC.model_copy(update={"knobs": {"prep_portions": 640.0}}))
    assert late.prediction.outcomes["stockout_prob"] > ontime.prediction.outcomes["stockout_prob"]


def test_multi_day_horizon_and_unknown_outlet():
    r = sim(horizon=3, day=date(2026, 12, 25))
    assert r.prediction.horizon_days == 3 and r.prediction.outcomes["portions_p50"] > 0
    odd = sim(decision=SimDecision(decision_type="prep.quantity", outlet_id="hyd-newplace"))
    assert any("outlet unknown" in a for a in odd.prediction.assumptions)
    with pytest.raises(ValueError):
        sim(decision=SimDecision(decision_type="pricing.change", outlet_id="hyd-banjara"))


def test_state_snapshot_covers_all_outlets():
    st = build_state_snapshot(CO, WEEKDAY, 7)
    assert set(st.outlets) == set(outlet_ids(CO)) == {"hyd-banjara", "hyd-gachibowli", "hyd-tolichowki", "hyd-kondapur", "dubai-karama"}
    assert st.outlets["dubai-karama"]["location"] == "dubai"
    assert {v.driver for v in st.drivers} == set(ALL_DRIVERS)
    assert all(isinstance(v, DriverValue) for v in st.drivers)
    # Dubai gets weather but no mandi rows (no Agmarknet analogue)
    assert not [v for v in st.drivers if v.location == "dubai" and v.driver.startswith("agmarknet")]
    assert [v for v in st.drivers if v.location == "dubai" and v.kind is DriverKind.WEATHER]


def test_groundtruth_differs_from_world_but_plausible():
    gt, world = HeldOutDemandGroundTruth(), SegmentDemandWorld()
    start = date(2026, 11, 24)
    errs, same = [], 0
    for oid in ("hyd-banjara", "hyd-kondapur", "dubai-karama"):
        dec = SimDecision(decision_type="prep.quantity", outlet_id=oid)
        e = []
        for i in range(28):
            d = start + timedelta(days=i)
            o = gt.observe(dec, d)
            assert o.source is OutcomeSource.GROUND_TRUTH_GENERATOR and o.values["portions"] > 0
            p = world.simulate(dec, 1, build_state_snapshot(CO, d, 1)).prediction.outcomes["portions_p50"]
            same += p == o.values["portions"]
            e.append(abs(p - o.values["portions"]) / o.values["portions"])
        errs.append(sum(e) / len(e))
    assert same == 0
    mape = sum(errs) / len(errs)
    assert 0.05 <= mape <= 0.40, mape
    # deterministic per (outlet, day), independent of the prep knob
    d = date(2026, 12, 5)
    a = gt.observe(DEC, d)
    b = gt.observe(DEC.model_copy(update={"knobs": {"prep_portions": 300.0}}), d)
    assert a.values["portions"] == b.values["portions"] and "stockout" in b.values and "stockout" not in a.values
    assert gt.observe(DEC, d) == a


def test_groundtruth_records_shocks():
    gt = HeldOutDemandGroundTruth()
    shocks = [s for i in range(120) for oid in ("hyd-banjara", "hyd-gachibowli")
              for s in gt.observe(SimDecision(decision_type="prep.quantity", outlet_id=oid), date(2026, 8, 24) + timedelta(days=i)).external_shocks]
    assert {"platform_outage", "local_event"} <= set(shocks)


def test_offline_from_cache(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("network used")
    monkeypatch.setattr(urllib.request, "urlopen", boom)
    monkeypatch.setattr(socket.socket, "connect", boom)
    monkeypatch.delenv("DATA_GOV_IN_KEY", raising=False)
    r = sim()
    assert r.prediction.outcomes["portions_p50"] > 0
    HeldOutDemandGroundTruth().observe(DEC, date(2026, 12, 1))
    assert fetch_agmarknet() is None  # no key -> nothing fetched, nothing raised
    wx = CompositeFeed("forecast").get("weather.tmax_c", "dubai", date(2026, 12, 20), date(2026, 12, 22))
    assert len(wx) == 3 and all(v.real and "Open-Meteo" in v.source_ref for v in wx)
    obs = CompositeFeed("observed").get("weather.rain_mm", "hyderabad", date(2026, 9, 1), date(2026, 9, 3))
    assert len(obs) == 3 and "observed" in obs[0].source_ref


def test_mandi_csv_path_real_vs_assumed(tmp_path):
    payload = {"records": [{"arrival_date": "21/12/2026", "commodity": "Onion", "market": "Bowenpally", "modal_price": "2300"},
                           {"arrival_date": "bad", "commodity": "Onion", "modal_price": "x"}]}
    rows = parse_agmarknet(payload, date(2026, 12, 22))
    assert len(rows) == 1 and rows[0]["modal_inr_per_quintal"] == 2300.0
    import csv
    from mycelium.drivers.mandi import CSV_NAME, FIELDS
    with (tmp_path / CSV_NAME).open("w", newline="") as f:
        w = csv.DictWriter(f, FIELDS); w.writeheader(); w.writerows(rows)
    feed = MandiFeed(tmp_path)
    got = feed.get("agmarknet.onion", "hyderabad", date(2026, 12, 22), date(2026, 12, 22))[0]
    assert got.real and got.value == 23.0 and got.unit == "INR/kg"
    stale = feed.get("agmarknet.onion", "hyderabad", date(2027, 1, 20), date(2027, 1, 20))[0]
    assert not stale.real and "ASSUMED" in stale.source_ref
    assert not feed.get("agmarknet.rice", "hyderabad", date(2026, 12, 22), date(2026, 12, 22))[0].real
    assert feed.get("agmarknet.onion", "dubai", date(2026, 12, 22), date(2026, 12, 22)) == []
