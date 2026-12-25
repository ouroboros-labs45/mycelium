"""Pricing what-if: World Engine price.change, held-out ground-truth price response, POST /api/whatif."""

import math
from datetime import date, timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from mycelium.api.routes_whatif import make_router
from mycelium.contracts import OutcomeSource, SimDecision
from mycelium.drivers.state import build_state_snapshot
from mycelium.groundtruth import HeldOutDemandGroundTruth
from mycelium.groundtruth import params as GP
from mycelium.runtime import bootstrap
from mycelium.seed import load_company
from mycelium.world import SegmentDemandWorld
from mycelium.world import params as WP
from mycelium.world.pricing import item_index_of

CO = load_company()
DAY = date(2026, 12, 23)  # Wednesday, no festival
STATE = build_state_snapshot(CO, DAY, 1)
WORLD = SegmentDemandWorld(seed=7)


def price_dec(item="chicken_dum", pct=10.0, outlet="hyd-banjara", **extra):
    return SimDecision(decision_type="price.change", outlet_id=outlet,
                       knobs={"item_index": float(item_index_of(item)), "price_delta_pct": pct, **extra})


def run(item="chicken_dum", pct=10.0, state=STATE, **extra):
    return WORLD.simulate(price_dec(item, pct, **extra), 1, state)


def test_price_rise_lowers_portions_and_raises_margin_per_portion():
    r = run(pct=10)
    o = r.prediction.outcomes
    assert o["portions_p50"] < o["baseline_portions_p50"]
    assert o["portions_delta_p50"] < 0
    assert o["margin_per_portion_inr"] > o["baseline_margin_per_portion_inr"]
    assert o["price_inr"] == pytest.approx(o["baseline_price_inr"] * 1.1, abs=0.01)
    assert o["portions_p10"] <= o["portions_p50"] <= o["portions_p90"]
    # revenue/margin deltas are consistent with portions x price
    assert o["revenue_delta_inr_p50"] == pytest.approx(o["revenue_inr_p50"] - o["baseline_revenue_inr_p50"], abs=0.2)
    assert r.prediction.outcomes["gross_margin_delta_inr_p50"] > 0  # inelastic enough: the rise pays at the margin line
    assert r.prediction.drivers_used and r.narrative == ""


def test_price_cut_raises_portions_and_lowers_margin_per_portion():
    o = run(pct=-10).prediction.outcomes
    assert o["portions_p50"] > o["baseline_portions_p50"]
    assert o["margin_per_portion_inr"] < o["baseline_margin_per_portion_inr"]


def test_zero_change_is_a_noop():
    o = run(pct=0).prediction.outcomes
    assert o["portions_delta_p50"] == 0 and o["revenue_delta_inr_p50"] == 0 and o["gross_margin_delta_inr_p50"] == 0


def test_confidence_falls_with_abs_delta():
    c = {d: run(pct=d).prediction.confidence for d in (0, 5, 10, 20, 30, -10, -30)}
    assert c[0] > c[5] > c[10] > c[20] > c[30]
    assert c[-10] < c[5] and c[-30] < c[-10]
    assert all(0 <= v <= 1 for v in c.values())


def test_assumptions_listed_with_every_segment_elasticity():
    r = run(pct=10)
    text = " | ".join(r.prediction.assumptions)
    for seg, e in WP.SEGMENT_ELASTICITY.items():
        assert f"{seg} {e:g}" in text
    assert "ASSUMED" in text and "no price history" in text
    assert "Monte Carlo" in r.prediction.rationale
    assert r.prediction.confidence < 0.8  # never presented as certain


def test_segment_ordering_and_festival_dampening():
    assert WP.SEGMENT_ELASTICITY["students"] < WP.SEGMENT_ELASTICITY["families"] < WP.SEGMENT_ELASTICITY["office_lunch"] < 0
    assert abs(WP.SEGMENT_ELASTICITY["iftar_crowd"]) <= abs(WP.SEGMENT_ELASTICITY["office_lunch"])
    assert all(m < 1 for m in WP.FESTIVAL_ELASTICITY_MULT.values())


def test_item_elasticity_differs_and_sides_work():
    veg = run("veg_biryani", 20).prediction.outcomes
    mutton = run("mutton_dum", 20).prediction.outcomes
    assert veg["portions_delta_p50"] / veg["baseline_portions_p50"] < mutton["portions_delta_p50"] / mutton["baseline_portions_p50"]
    side = run("double_ka_meetha", 10).prediction.outcomes
    assert side["portions_delta_p50"] < 0 and side["other_items_portions_delta_p50"] == 0  # no cannibalisation for sides


def test_cannibalisation_goes_to_other_biryanis():
    up = run(pct=20).prediction.outcomes
    assert up["other_items_portions_delta_p50"] > 0 and up["other_items_margin_delta_inr_p50"] > 0
    assert up["net_gross_margin_delta_inr_p50"] > up["gross_margin_delta_inr_p50"]


def test_competitor_promo_knob_changes_result_and_is_disclosed():
    base, promo = run(pct=10), run(pct=10, competitor_promo=1.0)
    assert promo.prediction.outcomes["portions_p50"] < base.prediction.outcomes["portions_p50"]
    assert any("promo" in a.lower() for a in promo.prediction.assumptions)
    assert "platform.competitor_promo" in promo.prediction.drivers_used


def test_deterministic_and_validation():
    assert run(pct=10).prediction.outcomes == run(pct=10).prediction.outcomes
    for bad in (31, -31, float("nan")):
        with pytest.raises(ValueError):
            run(pct=bad)
    with pytest.raises(ValueError):
        item_index_of("pizza")
    with pytest.raises(ValueError):
        WORLD.simulate(SimDecision(decision_type="price.change", outlet_id="hyd-banjara", knobs={"price_delta_pct": 5.0}), 1, STATE)
    with pytest.raises(ValueError):  # menu is INR/Hyderabad only in v0
        WORLD.simulate(price_dec(outlet="dubai-karama"), 1, build_state_snapshot(CO, DAY, 1))
    assert item_index_of("Chicken Dum Biryani") == item_index_of("chicken_dum")


# ---- held-out ground truth ---------------------------------------------------------------------
GT = HeldOutDemandGroundTruth()


def gt_obs(item="chicken_dum", pct=10.0, day=DAY, **extra):
    return GT.observe(price_dec(item, pct, **extra), day)


def test_ground_truth_price_change_outcome_shape():
    out = gt_obs(pct=10)
    assert out.source is OutcomeSource.GROUND_TRUTH_GENERATOR
    for k in ("portions", "revenue_inr", "gross_margin_inr"):
        assert k in out.values
    assert isinstance(out.external_shocks, list)
    assert out.values["revenue_inr"] == pytest.approx(out.values["portions"] * out.values["price_inr"], rel=1e-3)
    assert gt_obs(pct=10).values == out.values  # deterministic
    with pytest.raises(ValueError):
        gt_obs(pct=45)
    with pytest.raises(ValueError):
        GT.observe(price_dec(outlet="dubai-karama"), DAY)


def test_ground_truth_response_is_kinked_not_constant_elasticity():
    days = [DAY + timedelta(days=i) for i in range(40)]
    def drop(pct):
        b = sum(gt_obs(pct=0, day=d, competitor_promo=0.0).values["portions"] for d in days)
        return 1 - sum(gt_obs(pct=pct, day=d, competitor_promo=0.0).values["portions"] for d in days) / b
    d10, d20, d30 = drop(10), drop(20), drop(30)
    assert 0 < d10 < d20 < d30
    # constant elasticity would lose the same LOG demand per 10% step; this one is steeper once past the tolerance
    # band and the kink, so each further step costs more log-demand than the first
    l = [math.log(1 - d) for d in (d10, d20, d30)]
    first = -l[0]
    assert (l[0] - l[1]) > 1.3 * first and (l[1] - l[2]) > 1.3 * first
    assert drop(-10) < 0  # a cut sells more...
    assert -drop(-20) < 2 * -drop(-10)  # ...with diminishing returns


def test_ground_truth_differs_from_the_sim():
    days = [DAY + timedelta(days=i) for i in range(20)]
    def sim_drop(pct):
        out = []
        for d in days:
            o = WORLD.simulate(price_dec(pct=pct), 1, build_state_snapshot(CO, d, 1)).prediction.outcomes
            out.append(o["portions_delta_p50"] / o["baseline_portions_p50"])
        return sum(out) / len(out)
    def gt_drop(pct):
        return sum(gt_obs(pct=pct, day=d, competitor_promo=0.0).values["portions"] / gt_obs(pct=0, day=d, competitor_promo=0.0).values["portions"] - 1 for d in days) / len(days)
    for pct in (-20, 30):
        s, g = sim_drop(pct), gt_drop(pct)
        assert s != pytest.approx(g, abs=0.02)  # different processes, the Referee has something to catch
        assert (s < 0) == (g < 0)  # but the same sign of response


def test_ground_truth_item_order_matches_the_sim_menu():
    assert GP.PRICE_ITEMS == WP.ITEM_IDS
    for it in WP.ITEMS:
        assert GP.PRICE_ITEM[it.id][0] == it.price_inr  # same menu price (the one fact both sides share)


# ---- POST /api/whatif --------------------------------------------------------------------------
@pytest.fixture()
def client(tmp_path):
    org = bootstrap(load_company(), tmp_path / "w.db")
    app = FastAPI()
    app.include_router(make_router(lambda: org))
    with TestClient(app) as c:
        c.org = org
        yield c
    org.close()


def test_whatif_price_change_route_is_pure(client):
    org = client.org
    before = (len(org.ledger.list(org.config.id)), len(org.bus.replay(org.config.id, since_seq=0)))
    r = client.post("/api/whatif", json={"decision_type": "price.change", "outlet_id": "hyd-banjara", "day": "2026-12-23",
                                         "knobs": {"item": "chicken_dum", "price_delta_pct": 10}})
    assert r.status_code == 200, r.text
    j = r.json()
    o = j["prediction"]["outcomes"]
    assert o["portions_delta_p50"] < 0 and o["margin_per_portion_inr"] > o["baseline_margin_per_portion_inr"]
    assert j["simulation"]["prediction"]["outcomes"] == o and j["prediction"]["assumptions"]
    d = j["drivers"]
    assert d and set(d[0]) >= {"driver", "kind", "location", "day", "value", "unit", "real", "source_ref", "label", "used"}
    assert any(x["used"] for x in d) and any(not x["used"] for x in d)
    after = (len(org.ledger.list(org.config.id)), len(org.bus.replay(org.config.id, since_seq=0)))
    assert before == after  # nothing written


def test_whatif_prep_quantity_route(client):
    r = client.post("/api/whatif", json={"decision_type": "prep.quantity", "outlet_id": "hyd-banjara", "day": "2026-12-23",
                                         "knobs": {"prep_portions": 200}})
    assert r.status_code == 200, r.text
    o = r.json()["prediction"]["outcomes"]
    assert "portions_p50" in o
    promo = client.post("/api/whatif", json={"decision_type": "prep.quantity", "outlet_id": "hyd-banjara",
                                             "day": "2026-12-23", "knobs": {"competitor_promo": True}}).json()
    base = client.post("/api/whatif", json={"decision_type": "prep.quantity", "outlet_id": "hyd-banjara",
                                            "day": "2026-12-23", "knobs": {}}).json()
    assert promo["prediction"]["outcomes"]["portions_p50"] < base["prediction"]["outcomes"]["portions_p50"]


def test_whatif_route_errors(client):
    post = lambda **b: client.post("/api/whatif", json=b)
    knobs = {"item": "chicken_dum", "price_delta_pct": 10}
    assert post(decision_type="nope", outlet_id="hyd-banjara").status_code == 422
    assert post(decision_type="price.change", outlet_id="mars-base", knobs=knobs).status_code == 404
    assert post(decision_type="price.change", outlet_id="hyd-banjara", knobs={"item": "pizza", "price_delta_pct": 5}).status_code == 422
    assert post(decision_type="price.change", outlet_id="hyd-banjara", knobs={"item": "chicken_dum", "price_delta_pct": 99}).status_code == 422
    assert post(decision_type="price.change", outlet_id="hyd-banjara", knobs={"price_delta_pct": 5}).status_code == 422
    assert post(decision_type="price.change", outlet_id="dubai-karama", knobs=knobs).status_code == 422
