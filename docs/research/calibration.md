# World Engine calibration: honest results

**Question.** On the Referee backtest the raw World Engine lost to the naive seasonal stub (MAE 64.5 vs 57.2, n=68).
Can we fix that by learning from the outlet's own observed sales, without touching the ground truth?

**Short answer.** Calibration removes most of the engine's systematic error and makes it **roughly tie the stub**.
It does **not** convincingly beat it. The improvement over the raw engine is statistically clear; the edge over the
stub is not.

Code: `backend/mycelium/world/calibration.py` · tests: `backend/tests/test_calibration.py` ·
reproduce: `cd backend && ../.venv/bin/python ../docs/research/calibration_eval.py` (raw numbers in `calibration_results.json`).

## What it is

In log space, fit on past pairs (engine forecast for that day, portions actually sold):

```
ln(observed / forecast) = outlet_bias[outlet] + weekday_effect[weekday] + noise
```

* Forecast p50 is multiplied by `exp(outlet_bias + weekday_effect)`.
* Both pieces are shrunk (empirical Bayes, 20 pseudo-observations each): outlet bias toward the global bias, weekday
  effect toward 0. A thin history cannot swing the forecast.
* Shocked days (outage, flood) are excluded from the fit, as the Referee excludes them from scoring.
* Residual spread after calibration (per outlet, shrunk to the pooled value, degrees-of-freedom corrected) gives
  `sigma`. **p10/p90 = p50 · exp(∓1.2816 σ)**, and stockout/waste are re-derived from that same lognormal.
  Confidence = the engine's own `(1 − rel_width) · (0.4 + 0.6 · real_share)` with the calibrated width. Nothing is a constant.

## Rules kept

| Rule | How |
|---|---|
| Never import/copy ground-truth code or numbers | `calibration.py` imports nothing from `mycelium.groundtruth` (test + `test_separation.py`). The ground truth is used only as the "sales ledger" (`observe`) by the eval script/tests, outside `world/`. |
| Learn only from observed outcomes | `fit_calibration` takes `(forecast, observed)` pairs only. |
| Train window ends before the test window | `train_end` is exclusive; any observation dated on/after it raises `ValueError("lookahead…")`. `collect_observations` never asks the ledger for a day ≥ `train_end` (tested with a spy). |
| Honest confidence | derived from residual spread; test checks it moves with sigma and that p10–p90 covers ~80% on held-out days. |
| In-sample use is visible | A forecast for a day before `train_end` gets an `IN-SAMPLE` line in `assumptions`. |

## Setup (the clean headline)

* **Train:** 2026-08-24 … 2026-11-30 (first day with observed weather → day before the test window), 455 usable outlet-days.
* **Test:** 2026-12-01 … 2026-12-14 (the backtest you already run), n = 68 after excluding 2 shocked samples. Frozen fit, never refit on test days.
* Hyperparameters (shrinkage 20/20, no recency decay, no per-outlet weekday) were chosen by **walk-forward CV inside the train
  window only** (origins 5 Oct … 23 Nov). Same CV window: raw 58.3 → bias-only 54.2 → bias+weekday 51.2.
  Per-outlet×weekday and recency half-lives did not help (differences ≤ 0.1, noise).

Fitted (all from sales before Dec 1):

| outlet | n | factor on p50 | residual σ |
|---|---|---|---|
| dubai-karama | 94 | ×1.034 | 0.150 |
| hyd-banjara | 93 | ×0.931 | 0.167 |
| hyd-gachibowli | 86 | ×1.039 | 0.144 |
| hyd-kondapur | 91 | ×0.946 | 0.137 |
| hyd-tolichowki | 91 | ×0.891 | 0.159 |

Weekday effects (ln, Mon…Sun): −0.056 −0.053 −0.027 −0.008 **+0.090** +0.013 +0.046. The engine under-forecasts Fridays and
over-forecasts Mon/Tue.

## Results: Dec 1–14 (n = 68), MAE in portions (lower is better)

| outlet | n | stub | world raw | **world calibrated** | win rate raw → cal |
|---|---|---|---|---|---|
| **ALL** | 68 | 57.15 | 64.53 | **55.61** | 0.412 → **0.559** |
| hyd-banjara | 13 | 82.01 | 93.41 | 84.32 | 0.385 → 0.462 |
| hyd-gachibowli | 13 | 81.12 | 89.31 | **72.80** | 0.538 → 0.615 |
| hyd-tolichowki | 14 | 53.21 | 58.72 | **49.15** | 0.357 → 0.643 |
| hyd-kondapur | 14 | 33.73 | 40.05 | **31.41** | 0.357 → 0.571 |
| dubai-karama | 14 | 39.20 | 44.99 | 43.66 | 0.429 → 0.500 |

Wider check, Dec 1–21 (n = 102, same frozen fit): stub 58.86 · raw 67.15 · **calibrated 57.91** · win rate 0.397 → 0.510.

### How sure are we? (paired bootstrap over samples, 5000 resamples)

| comparison | Dec 1–14 | Dec 1–21 |
|---|---|---|
| calibrated − raw world | **−8.9** [−16.2, −1.4] | **−9.2** [−15.3, −3.2] |
| calibrated − stub | −1.5 [−5.2, +2.3] | −1.0 [−3.9, +2.2] |
| raw world − stub | +7.4 [+0.6, +14.3] | +8.3 [+2.6, +14.2] |

Read this as: raw engine was significantly **worse** than the stub; calibrated engine is significantly **better than raw**
and **statistically indistinguishable from the stub** (point estimate slightly better, interval straddles 0).
Win rate 0.56 on n = 68 is within noise of 0.5.

### Rolling origin (refit before every window, 14-day windows)

| window | n | stub | raw | calibrated | train n |
|---|---|---|---|---|---|
| Oct 5–18 | 67 | 48.45 | 60.39 | 51.35 | 191 |
| Oct 19–Nov 1 | 63 | 41.90 | 52.69 | 41.93 | 258 |
| Nov 2–15 | 65 | 60.83 | 63.15 | 56.24 | 321 |
| Nov 16–29 | 64 | 54.94 | 56.58 | 55.21 | 386 |
| Dec 1–14 | 68 | 57.15 | 64.53 | 55.61 | 455 |

Calibrated beats raw in **5/5** windows; vs the stub it wins 2, ties 2, loses 1 (the earliest, with the least training data).
Caveat: the hyperparameters were picked inside Oct 5–Nov 29, so only the Dec 1 row is untouched by selection.

### Interval honesty (share of actuals inside [p10, p90]; nominal 80%)

| | raw engine | calibrated |
|---|---|---|
| Dec 1–14 | 0.603 | **0.779** |
| Dec 1–21 | 0.559 | **0.775** |
| mean confidence | 0.530 / 0.553 | 0.461 / 0.476 |

The raw engine was overconfident (its interval is much narrower than the real day-to-day noise). Calibrated confidence is
**lower**, not higher, because the honest residual spread (log-sd ≈ 0.15) is wider than the simulator's. That is the correct
direction; do not "fix" it.

## Why not more?

After calibration the residuals are essentially uncorrelated with every driver in the feeds (|corr| ≤ 0.08 for rain, tmax,
weekend, onion, rice; feast/party/Ramadan/cricket are zero or constant in this window so nothing is learnable). What is left is
mostly irreducible count noise in the held-out process (σ ≈ 0.15 in log terms ≈ 55 portions at 400/day). The stub's own MAE is
near that floor, which is why there is little left to win. Dubai stays slightly worse than the stub (43.7 vs 39.2) and Banjara
about even (84.3 vs 82.0). Bias and weekday shape is all that is honestly learnable from ~100 days of sales at this noise level.
More data helps only through shrinkage (rolling origin: error falls as train n grows).

## Caveats

* Everything is a **synthetic** company with a synthetic ground truth. "Learns from observed sales" means learns from that
  generator's output via `observe`, nothing about real restaurants.
* Before I fixed the model design I looked at per-outlet and per-weekday *raw* error on the Dec 1–14 window as a diagnostic. I did
  not tune any hyperparameter on it (selection used train-window walk-forward CV only), but it is not a blind first look.
* n = 68 samples, 5 outlets. Do not quote the win rate without the interval.

## Wiring: the exact hook

Nothing in `engine.py`, `cells/`, `api/` or `referee/` was edited. Calibration is a drop-in wrapper around the unmodified engine.

```python
from mycelium.world.calibration import CalibratedWorld, collect_observations, fit_calibration

raw = SegmentDemandWorld(n_samples=500, seed=7)
# ledger(outlet, day) -> (portions_sold, shocked) | None  : the business's sales history
obs = collect_observations(raw, company, ledger, first_sales_day, train_end)   # train_end = first day we forecast
cal = fit_calibration(obs, train_end)                                           # persist with cal.to_dict()/Calibration.from_dict
org.world = CalibratedWorld(raw, cal)
```

`org.world` is already the single seam: `cells/prep_forecaster.py::_world()` does `getattr(ctx.org, "world", None)` and
`api/routes_referee.py` passes `world=getattr(org, "world", None)` into `run_backtest_detailed`. So set `org.world` once at
bootstrap (with `train_end = 2026-12-01` for the demo) and both the Prep Forecaster and the Referee backtest use it.
`routes_whatif.py:85` builds its own `SegmentDemandWorld`; it only does `price.change`, which `CalibratedWorld` passes through unchanged.

Things to know when wiring:

1. **Stale predictions.** `run_backtest_detailed` is idempotent by decision id: a persistent DB that already holds raw-world
   predictions for `bt:…:2026-12-01…` will *reuse* them and the scoreboard will not change. Use a fresh DB (or new ids) to see the effect.
2. **Keep backtests on days ≥ `train_end`.** Earlier days still work but are tagged `IN-SAMPLE` and would flatter the score.
   The API default (`start_day = 2026-12-01`) is exactly right for `train_end = 2026-12-01`.
3. **Prep Forecaster effect.** `prep = p50 + 0.5·(p90 − p50)`; the calibrated p90 is wider (p90 ≈ +22% over p50 vs ≈ +16% before, measured on Dec 1–14), so
   prep rises ≈ 3% for the same p50. That is the honest spread, but it moves waste/stockout numbers in the UI.
4. `train_end` must be a real "today": rebuild the calibration as new sales arrive (cheap: ~5 s for 455 days × 5 outlets).

Optional cleaner hook (not done, your call): `SegmentDemandWorld.__init__(..., calibration=None)` and, in `simulate`, scale each
day's `seg_means` by `calibration.factor(outlet, ctx.day)` and replace the Monte Carlo spread with `calibration.sigma(outlet)`.
That would make waste/stockout come from the Monte Carlo itself rather than the wrapper's lognormal formulas and would scale
segments exactly. The wrapper is verified end to end today, so I'd only do this if the segment breakdown matters.
