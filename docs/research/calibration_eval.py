"""Reproduce the numbers in docs/research/calibration.md.   Run: cd backend && ../.venv/bin/python ../docs/research/calibration_eval.py

Train window ends BEFORE the evaluation window; the fit never sees a test day. The held-out ground truth is used
here only as the business's "sales ledger" (what was actually sold), via its public `observe`, from OUTSIDE world/.

v0.2 (pre-registered in calibration.md): the same single fit window (Aug 24..Nov 30) feeds BOTH calibrations:
  v0.1 = fit_calibration(obs, TRAIN_END)                  (outlet bias + weekday)
  v0.2 = fit_calibration(obs, TRAIN_END, version="v0.2")  (+ location x weekday)
The test window (Dec 1..21, with Dec 1..14 as a slice) is scored by this script once with these frozen fits; nothing was
tuned on it. Validation (Nov 1..30, walk-forward) is reproduced by `--validation`, which never touches a December day.
"""
from __future__ import annotations

import json
import math
import sys
from datetime import date, timedelta

from mycelium.contracts import SimDecision
from mycelium.drivers.state import outlet_ids
from mycelium.groundtruth import HeldOutDemandGroundTruth
from mycelium.referee.backtest import run_backtest_detailed
from mycelium.seed import load_company
from mycelium.store import Database
from mycelium.world import SegmentDemandWorld
from mycelium.world.calibration import CalibratedWorld, collect_observations, fit_calibration

TRAIN_START, TRAIN_END = date(2026, 8, 24), date(2026, 12, 1)  # first day with observed weather .. first test day
TEST_START, TEST_DAYS = date(2026, 12, 1), 14
T = "prep.quantity"
co, truth = load_company(), HeldOutDemandGroundTruth()


def ledger(outlet: str, day: date):
    o = truth.observe(SimDecision(decision_type=T, outlet_id=outlet), day)
    return o.values["portions"], bool(o.external_shocks)


def score(world, outlets, start, days):
    run = run_backtest_detailed(co, Database(":memory:"), start, days, outlets, world=world)
    return run.scoreboard, run


def per_sample(world, start, days):
    """[(outlet, day, stub_abs_err, world_abs_err)] for non-shocked samples, read back from the Referee tables."""
    from mycelium.contracts import Outcome, Prediction
    db = Database(":memory:")
    run = run_backtest_detailed(co, db, start, days, None, world=world)
    out = []
    for did in run.decision_ids:
        p = db.execute("SELECT llm_json, world_json FROM referee_predictions WHERE decision_id=?", (did,)).fetchone()
        o = Outcome.model_validate_json(db.execute("SELECT json FROM referee_outcomes WHERE decision_id=?", (did,)).fetchone()["json"])
        if o.external_shocks:
            continue
        a = o.values["portions"]
        out.append((did, abs(Prediction.model_validate_json(p["llm_json"]).outcomes["portions_p50"] - a),
                    abs(Prediction.model_validate_json(p["world_json"]).outcomes["portions_p50"] - a)))
    return out


def paired_bootstrap(diffs, n=5000, seed=1):
    import random
    rng = random.Random(seed)
    m = [sum(rng.choice(diffs) for _ in diffs) / len(diffs) for _ in range(n)]
    m.sort()
    return sum(diffs) / len(diffs), m[int(0.025 * n)], m[int(0.975 * n)], sum(x < 0 for x in m) / n


def coverage_and_conf(world, outlets, start, days):
    """share of non-shocked actuals inside the world's [p10, p90], and mean confidence."""
    from mycelium.drivers.state import build_state_snapshot
    hit = n = 0
    conf = []
    for k in range(days):
        d = start + timedelta(days=k)
        st = build_state_snapshot(co, d, 1)
        for o in outlets:
            a, shocked = ledger(o, d)
            if shocked:
                continue
            p = world.simulate(SimDecision(decision_type=T, outlet_id=o), 1, st).prediction
            hit += p.outcomes["portions_p10"] <= a <= p.outcomes["portions_p90"]
            n += 1
            conf.append(p.confidence)
    return hit / n, sum(conf) / len(conf), n


def win_rate_bootstrap(wins, n=5000, seed=1):
    """wins: list of 0/1 per paired sample. Returns (rate, lo, hi) of a percentile bootstrap."""
    import random
    rng = random.Random(seed)
    m = sorted(sum(rng.choice(wins) for _ in wins) / len(wins) for _ in range(n))
    return sum(wins) / len(wins), m[int(0.025 * n)], m[int(0.975 * n)]


def validation():
    """Nov 1..30, walk-forward weekly refit on strictly earlier days, v0.1 vs v0.2 vs stub. Guard: no December day is read."""
    from mycelium.referee.baseline import NaiveBaseline
    from mycelium.world.calibration import Z80
    val_start, val_end = date(2026, 11, 1), date(2026, 12, 1)
    raw = SegmentDemandWorld(n_samples=500, seed=7)
    obs = collect_observations(raw, co, ledger, TRAIN_START, val_end)
    assert all(o.day < val_end for o in obs)
    y = {(o.outlet_id, o.day): o.observed for o in obs}
    nb = NaiveBaseline()
    print(f"{'config':28s} {'MAE':>7s} {'stub':>7s} {'win':>6s} {'cov':>6s}  n")
    res = {}
    for label, kw in (("v0.1", dict(version="v0.1")), *(("v0.2 k_lw=%d" % k, dict(version="v0.2", k_location_weekday=k)) for k in (5, 10, 20, 40))):
        e = s_ = w = hit = n = 0
        d0 = val_start
        while d0 < val_end:
            cal = fit_calibration([o for o in obs if o.day < d0], d0, **kw)
            for o in obs:
                if not (d0 <= o.day < min(d0 + timedelta(days=7), val_end)) or o.shocked:
                    continue
                p, sg = o.predicted * cal.factor(o.outlet_id, o.day), cal.sigma(o.outlet_id)
                hist = {o.day - timedelta(days=i): y[(o.outlet_id, o.day - timedelta(days=i))] for i in range(1, 29) if (o.outlet_id, o.day - timedelta(days=i)) in y}
                st_ = nb.predict_prep(o.outlet_id, o.day, hist).outcomes["portions_p50"]
                a, b = abs(p - o.observed), abs(st_ - o.observed)
                e += a; s_ += b; w += a < b; n += 1
                hit += p * math.exp(-Z80 * sg) <= o.observed <= p * math.exp(Z80 * sg)
            d0 += timedelta(days=7)
        print(f"{label:28s} {e / n:7.2f} {s_ / n:7.2f} {w / n:6.3f} {hit / n:6.3f}  {n}")
        res[label] = dict(mae=e / n, stub=s_ / n, win=w / n, coverage=hit / n, n=n)
    return res


def validation_v03():
    """v0.3 sanity on Nov 1..30 (pre-December only): V1/V2 on the raw engine vs V3/V3L on the local-weekend engine, walk-forward weekly refit."""
    from mycelium.referee.baseline import NaiveBaseline
    from mycelium.world.calibration import Z80
    val_start, val_end = date(2026, 11, 1), date(2026, 12, 1)
    raw, loc = SegmentDemandWorld(n_samples=500, seed=7), SegmentDemandWorld(n_samples=500, seed=7, local_weekend=True)
    obs_r = collect_observations(raw, co, ledger, TRAIN_START, val_end)
    obs_l = collect_observations(loc, co, ledger, TRAIN_START, val_end)
    assert all(o.day < val_end for o in obs_r + obs_l)
    y = {(o.outlet_id, o.day): o.observed for o in obs_r}
    nb = NaiveBaseline()
    print(f"{'system':8s} {'MAE':>7s} {'stub':>7s} {'win':>6s} {'cov':>6s}  n   (Dubai MAE / Hyd MAE)")
    res = {}
    for label, obs, kw in (("raw", obs_r, None), ("raw-loc", obs_l, None), ("V1", obs_r, dict(version="v0.1")), ("V2", obs_r, dict(version="v0.2")),
                           ("V3", obs_l, dict(version="v0.3")), ("V3L", obs_l, dict(version="v0.2"))):
        e = s_ = w = hit = n = 0
        by = {"dubai": [0.0, 0], "hyderabad": [0.0, 0]}
        d0 = val_start
        while d0 < val_end:
            cal = fit_calibration([o for o in obs if o.day < d0], d0, **kw) if kw else None
            for o in obs:
                if not (d0 <= o.day < min(d0 + timedelta(days=7), val_end)) or o.shocked:
                    continue
                p, sg = (o.predicted * cal.factor(o.outlet_id, o.day), cal.sigma(o.outlet_id)) if cal else (o.predicted, 0.0)
                hist = {o.day - timedelta(days=i): y[(o.outlet_id, o.day - timedelta(days=i))] for i in range(1, 29) if (o.outlet_id, o.day - timedelta(days=i)) in y}
                st_ = nb.predict_prep(o.outlet_id, o.day, hist).outcomes["portions_p50"]
                a, b = abs(p - o.observed), abs(st_ - o.observed)
                e += a; s_ += b; w += a < b; n += 1
                c = "dubai" if o.outlet_id.startswith("dubai") else "hyderabad"
                by[c][0] += a; by[c][1] += 1
                hit += (p * math.exp(-Z80 * sg) <= o.observed <= p * math.exp(Z80 * sg)) if cal else 0
            d0 += timedelta(days=7)
        print(f"{label:8s} {e / n:7.2f} {s_ / n:7.2f} {w / n:6.3f} {hit / n:6.3f}  {n}  ({by['dubai'][0] / by['dubai'][1]:.2f} / {by['hyderabad'][0] / by['hyderabad'][1]:.2f})")
        res[label] = dict(mae=e / n, stub=s_ / n, win=w / n, coverage=hit / n, n=n, dubai_mae=by["dubai"][0] / by["dubai"][1], hyd_mae=by["hyderabad"][0] / by["hyderabad"][1])
    return res


def main_v03():
    """v0.3 TEST: scored once with the frozen config. V3 = local-weekend engine + v0.3 cal; V3L = same engine + v0.2 cal (diagnostic)."""
    raw, loc = SegmentDemandWorld(n_samples=500, seed=7), SegmentDemandWorld(n_samples=500, seed=7, local_weekend=True)
    obs_r = collect_observations(raw, co, ledger, TRAIN_START, TRAIN_END)
    obs_l = collect_observations(loc, co, ledger, TRAIN_START, TRAIN_END)
    cals = {"V1": (CalibratedWorld(raw, fit_calibration(obs_r, TRAIN_END)), None),
            "V2": (CalibratedWorld(raw, fit_calibration(obs_r, TRAIN_END, version="v0.2")), None),
            "V3": (CalibratedWorld(loc, fit_calibration(obs_l, TRAIN_END, version="v0.3")), None),
            "V3L": (CalibratedWorld(loc, fit_calibration(obs_l, TRAIN_END, version="v0.2")), None)}
    worlds = {"raw": raw, "raw-loc": loc, **{k: v[0] for k, v in cals.items()}}
    out = {"windows": {}}
    for label, days in (("Dec 1-14", 14), ("Dec 1-21", 21)):
        outlets = outlet_ids(co)
        print(f"\n== {label}")
        out["windows"][label] = {}
        for name, w in worlds.items():
            groups = {"ALL": None, "dubai": [o for o in outlets if o.startswith("dubai")], "hyderabad": [o for o in outlets if not o.startswith("dubai")]}
            for g, ol in groups.items():
                row = score(w, ol, TEST_START, days)[0].row(T)
                cov = coverage_and_conf(w, ol or outlets, TEST_START, days)[0] if name.startswith("V") else None
                print(f"  {name:8s} {g:10s} n={row.sample_count:3d} stub {row.llm_mae:6.2f} MAE {row.world_mae:6.2f} win {row.world_win_rate:.3f} cov {cov if cov is None else round(cov, 3)}")
                out["windows"][label][f"{name}|{g}"] = dict(n=row.sample_count, stub=row.llm_mae, mae=row.world_mae, win=row.world_win_rate, coverage=cov)
        for name in ("V1", "V2", "V3", "V3L"):
            pp = per_sample(worlds[name], TEST_START, days)
            rate, lo, hi = win_rate_bootstrap([1 if c[2] < c[1] else 0 for c in pp])
            print(f"  {name} bootstrap paired win rate {rate:.3f} [{lo:.3f}, {hi:.3f}] n={len(pp)}")
            out["windows"][label][f"winboot_{name}"] = dict(rate=rate, lo=lo, hi=hi, n=len(pp))
        pv3, pv1, pv2 = (per_sample(worlds[n], TEST_START, days) for n in ("V3", "V1", "V2"))
        for nm, a, b in (("V3 - stub", [c[2] - c[1] for c in pv3], None), ("V3 - V1", [x[2] - y[2] for x, y in zip(pv3, pv1)], None), ("V3 - V2", [x[2] - y[2] for x, y in zip(pv3, pv2)], None)):
            m, lo, hi, pn = paired_bootstrap(a)
            print(f"  paired MAE diff {nm}: {m:+.2f} [{lo:+.2f}, {hi:+.2f}]")
            out["windows"][label][f"diff {nm}"] = dict(mean=m, lo=lo, hi=hi)
    json.dump(out, open("../docs/research/calibration_results_v03.json", "w"), indent=1, default=str)


def main():
    raw = SegmentDemandWorld(n_samples=500, seed=7)
    obs = collect_observations(raw, co, ledger, TRAIN_START, TRAIN_END)
    cal = fit_calibration(obs, TRAIN_END)
    cal2 = fit_calibration(obs, TRAIN_END, version="v0.2")
    cw, cw2 = CalibratedWorld(raw, cal), CalibratedWorld(raw, cal2)
    print("CALIBRATION v0.1:", cal.summary())
    print("CALIBRATION v0.2:", cal2.summary())
    out = {"calibration": cal.to_dict(), "calibration_v02": cal2.to_dict(), "windows": {}}
    worlds = (("raw", raw), ("cal", cw), ("cal2", cw2))
    for label, start, days in (("test 14d (Dec 1-14)", TEST_START, 14), ("test 21d (Dec 1-21)", TEST_START, 21)):
        outlets = outlet_ids(co)
        rows = {}
        for name, w in worlds:
            r, _ = score(w, None, start, days)
            rows[name] = r.row(T)
        print(f"\n== {label}: n={rows['raw'].sample_count} (shocked excluded: {rows['raw'].shocked_count})")
        print(f"{'outlet':16s} {'n':>3s} {'stub':>7s} {'raw':>7s} {'v0.1':>7s} {'v0.2':>7s} {'win raw':>8s} {'win v0.1':>9s} {'win v0.2':>9s}")
        for o in [None] + outlets:
            a, b, c2 = (score(w, [o] if o else None, start, days)[0].row(T) for _, w in worlds)
            print(f"{(o or 'ALL'):16s} {a.sample_count:3d} {a.llm_mae:7.2f} {a.world_mae:7.2f} {b.world_mae:7.2f} {c2.world_mae:7.2f} {a.world_win_rate:8.3f} {b.world_win_rate:9.3f} {c2.world_win_rate:9.3f}")
            out["windows"].setdefault(label, {})[o or "ALL"] = dict(n=a.sample_count, stub=a.llm_mae, raw=a.world_mae, cal=b.world_mae, cal2=c2.world_mae,
                                                                  win_raw=a.world_win_rate, win_cal=b.world_win_rate, win_cal2=c2.world_win_rate)
        pr, pc, p2 = per_sample(raw, start, days), per_sample(cw, start, days), per_sample(cw2, start, days)
        for name, d in (("cal - stub", [c[2] - c[1] for c in pc]), ("cal - raw world", [c[2] - r[2] for c, r in zip(pc, pr)]),
                        ("raw world - stub", [r[2] - r[1] for r in pr]), ("cal2 - stub", [c[2] - c[1] for c in p2]),
                        ("cal2 - cal", [c[2] - b[2] for c, b in zip(p2, pc)])):
            mean, lo, hi, pneg = paired_bootstrap(d)
            print(f"  paired MAE diff {name:18s}: {mean:+.2f}  95% CI [{lo:+.2f}, {hi:+.2f}]  P(diff<0)={pneg:.3f}")
            out["windows"][label][f"diff {name}"] = dict(mean=mean, lo=lo, hi=hi, p_neg=pneg)
        for name, pp in (("v0.1", pc), ("v0.2", p2)):
            rate, lo, hi = win_rate_bootstrap([1 if c[2] < c[1] else 0 for c in pp])
            print(f"  {name} paired win rate vs stub {rate:.3f}  95% CI [{lo:.3f}, {hi:.3f}]  (promotion bar 0.60)  n={len(pp)}")
            out["windows"][label][f"winrate_{name}"] = dict(rate=rate, lo=lo, hi=hi, n=len(pp), bar=0.60, clears_bar=rate >= 0.60)
        for name, w in worlds:
            c, cf, n = coverage_and_conf(w, outlets, start, days)
            print(f"  {name}: p10-p90 coverage {c:.3f} (target 0.80), mean confidence {cf:.3f}, n={n}")
            out["windows"][label][f"coverage_{name}"] = dict(coverage=c, confidence=cf, n=n)
    # rolling origin: refit on everything before each window, score the next 14 days (no fit ever sees its own test days).
    # NOTE hyperparameters (k=20/20) were picked by walk-forward CV inside Oct 5..Nov 29, so only the Dec 1 window above is untouched.
    print("\n== rolling origin, 14-day windows, refit before each window")
    print(f"{'window':24s} {'n':>3s} {'stub':>7s} {'raw':>7s} {'v0.1':>7s} {'v0.2':>7s}  train_n")
    roll = []
    for start in (date(2026, 10, 5), date(2026, 10, 19), date(2026, 11, 2), date(2026, 11, 16), date(2026, 12, 1)):
        c = fit_calibration([o for o in obs if o.day < start], start)
        c2 = fit_calibration([o for o in obs if o.day < start], start, version="v0.2")
        a = score(raw, None, start, 14)[0].row(T)
        b = score(CalibratedWorld(raw, c), None, start, 14)[0].row(T)
        b2 = score(CalibratedWorld(raw, c2), None, start, 14)[0].row(T)
        print(f"{start}..{start + timedelta(days=13)}  {a.sample_count:3d} {a.llm_mae:7.2f} {a.world_mae:7.2f} {b.world_mae:7.2f} {b2.world_mae:7.2f}  {c.n_obs}")
        roll.append(dict(start=start, n=a.sample_count, stub=a.llm_mae, raw=a.world_mae, cal=b.world_mae, cal2=b2.world_mae, train_n=c.n_obs))
    out["rolling"] = roll
    json.dump(out, open("../docs/research/calibration_results.json", "w"), indent=1, default=str)


if __name__ == "__main__":
    if "--validation-v03" in sys.argv:
        validation_v03()
    elif "--test-v03" in sys.argv:
        main_v03()
    elif "--validation" in sys.argv:
        validation()
    else:
        main()
