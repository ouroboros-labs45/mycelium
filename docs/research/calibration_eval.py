"""Reproduce the numbers in docs/research/calibration.md.   Run: cd backend && ../.venv/bin/python ../docs/research/calibration_eval.py

Train window ends BEFORE the evaluation window; the fit never sees a test day. The held-out ground truth is used
here only as the business's "sales ledger" (what was actually sold), via its public `observe`, from OUTSIDE world/.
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


def main():
    raw = SegmentDemandWorld(n_samples=500, seed=7)
    obs = collect_observations(raw, co, ledger, TRAIN_START, TRAIN_END)
    cal = fit_calibration(obs, TRAIN_END)
    cw = CalibratedWorld(raw, cal)
    print("CALIBRATION:", cal.summary())
    out = {"calibration": cal.to_dict(), "windows": {}}
    for label, start, days in (("test 14d (Dec 1-14)", TEST_START, 14), ("test 21d (Dec 1-21)", TEST_START, 21)):
        outlets = outlet_ids(co)
        rows = {}
        for name, w in (("raw", raw), ("cal", cw)):
            r, _ = score(w, None, start, days)
            rows[name] = r.row(T)
        print(f"\n== {label}: n={rows['raw'].sample_count} (shocked excluded: {rows['raw'].shocked_count})")
        print(f"{'outlet':16s} {'n':>3s} {'stub':>7s} {'world raw':>10s} {'world cal':>10s} {'win raw':>8s} {'win cal':>8s}")
        for o in [None] + outlets:
            a, _ = score(raw, [o] if o else None, start, days)
            b, _ = score(cw, [o] if o else None, start, days)
            a, b = a.row(T), b.row(T)
            print(f"{(o or 'ALL'):16s} {a.sample_count:3d} {a.llm_mae:7.2f} {a.world_mae:10.2f} {b.world_mae:10.2f} {a.world_win_rate:8.3f} {b.world_win_rate:8.3f}")
            out["windows"].setdefault(label, {})[o or "ALL"] = dict(n=a.sample_count, stub=a.llm_mae, raw=a.world_mae, cal=b.world_mae, win_raw=a.world_win_rate, win_cal=b.world_win_rate)
        pr, pc = per_sample(raw, start, days), per_sample(cw, start, days)
        for name, d in (("cal - stub", [c[2] - c[1] for c in pc]), ("cal - raw world", [c[2] - r[2] for c, r in zip(pc, pr)]),
                        ("raw world - stub", [r[2] - r[1] for r in pr])):
            mean, lo, hi, pneg = paired_bootstrap(d)
            print(f"  paired MAE diff {name:18s}: {mean:+.2f}  95% CI [{lo:+.2f}, {hi:+.2f}]  P(diff<0)={pneg:.3f}")
            out["windows"][label][f"diff {name}"] = dict(mean=mean, lo=lo, hi=hi, p_neg=pneg)
        for name, w in (("raw", raw), ("cal", cw)):
            c, cf, n = coverage_and_conf(w, outlets, start, days)
            print(f"  {name}: p10-p90 coverage {c:.3f} (target 0.80), mean confidence {cf:.3f}, n={n}")
            out["windows"][label][f"coverage_{name}"] = dict(coverage=c, confidence=cf, n=n)
    # rolling origin: refit on everything before each window, score the next 14 days (no fit ever sees its own test days).
    # NOTE hyperparameters (k=20/20) were picked by walk-forward CV inside Oct 5..Nov 29, so only the Dec 1 window above is untouched.
    print("\n== rolling origin, 14-day windows, refit before each window")
    print(f"{'window':24s} {'n':>3s} {'stub':>7s} {'raw':>7s} {'cal':>7s}  train_n")
    roll = []
    for start in (date(2026, 10, 5), date(2026, 10, 19), date(2026, 11, 2), date(2026, 11, 16), date(2026, 12, 1)):
        c = fit_calibration([o for o in obs if o.day < start], start)
        a = score(raw, None, start, 14)[0].row(T)
        b = score(CalibratedWorld(raw, c), None, start, 14)[0].row(T)
        print(f"{start}..{start + timedelta(days=13)}  {a.sample_count:3d} {a.llm_mae:7.2f} {a.world_mae:7.2f} {b.world_mae:7.2f}  {c.n_obs}")
        roll.append(dict(start=start, n=a.sample_count, stub=a.llm_mae, raw=a.world_mae, cal=b.world_mae, train_n=c.n_obs))
    out["rolling"] = roll
    json.dump(out, open("../docs/research/calibration_results.json", "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
