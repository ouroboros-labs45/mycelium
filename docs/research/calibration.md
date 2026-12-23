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

---

# v0.2 — pre-registration (written 2026-12-23, BEFORE any v0.2 feature was fitted or any v0.2 number was computed)

**Goal.** Try to honestly beat the seasonal-naive stub on held-out days, with the 60% paired-win-rate promotion bar
(`referee` bar, unchanged) as the verdict. Nothing in `groundtruth/`, `referee/baseline.py` or the bar is touched.

## Contamination disclosure (read first)

The v0.1 section above already used December: Dec 1–14 and Dec 1–21 MAE/win-rate for stub, raw and v0.1 were published, and I
looked at per-outlet / per-weekday *raw* error on Dec 1–14 as a diagnostic. Observed weather ends 2026-12-21, so **there is no
fully virgin window left**. What this pre-registration does to limit the damage: all v0.2 feature selection and hyperparameter tuning
uses data **before 2026-12-01 only** (scratch tooling hard-asserts `day < 2026-12-01`); December is scored once, at the end,
with a configuration frozen in this file first. December remains "seen" at the aggregate-level for v0.1 and the stub, not for any v0.2 model.

## Split

| role | window | use |
|---|---|---|
| train | 2026-08-24 … 2026-10-31 | initial fit for selection experiments |
| validation | 2026-11-01 … 2026-11-30 | tune/select; scored walk-forward (every validation day is forecast from a fit on strictly earlier days, expanding window, refit weekly) |
| **test** | **2026-12-01 … 2026-12-21** (all days with observed weather; 102 non-shocked samples expected) | scored **once** with the frozen config; fit on all of 2026-08-24 … 2026-11-30. Secondary slice: Dec 1–14 (the demo backtest), taken from the same single run. |

Lag features on a test day use observed sales strictly before that day (what the owner knows yesterday — the same information the
stub gets as `history`). No test-day outcome is ever used for that day's own forecast, and no parameter is refit on test days.

## Candidate feature set (the whole menu; nothing outside it will be tried)

All effects act on `ln(observed / raw engine p50)`, with ridge/empirical-Bayes shrinkage; shocked days excluded from fitting.

| id | feature | note |
|---|---|---|
| F0 | outlet bias + weekday effect | = v0.1, the reference |
| F1 | autoregressive level: lag-1 residual, lag-7 residual, EWMA(α) of past residuals (α ∈ {0.1, 0.2, 0.3}), per outlet | needs an observed-sales ledger (`ledger(outlet, day)`, past days only) |
| F2 | weather: forecast rain (saturating at 15 mm) and tmax, global slope + per-outlet slope shrunk to global | forecast drivers only, as the engine sees them |
| F3 | rain × delivery-share interaction: rain × (engine's delivery share of the p50) | rain should hurt dine-in and help delivery; the engine's segment breakdown gives each outlet-day's mix |
| F4 | outlet × weekday effect, shrunk | v0.1 CV said no help; re-checked on the new split |
| F5 | per-segment multipliers: obs ≈ Σ m_s · segment_s (ridge toward m_s = 1), segments from the engine's own breakdown | "per-segment calibration with shrinkage" |
| F6 | festival / cricket / holiday effects | **cannot be fitted**: the cached calendar is real only from 2026-12-01 and cricket from 2026-12-13, so train+validation has no variation. Stays inactive (engine prior unchanged). Listed so nobody thinks it was forgotten |
| I1 | interval: Gaussian log-sd from residuals (v0.1 method) | |
| I2 | interval: empirical p10/p90 of standardised walk-forward out-of-sample residuals | picked only if validation coverage is closer to 80% |

## Selection rule (validation only)

1. Candidate = a subset of F1–F5 (on top of F0) + hyperparameters (shrinkage k ∈ {5, 10, 20, 40}, ridge λ, α). Coarse grid, no continuous search.
2. Score = walk-forward validation MAE of the calibrated p50 over all outlets (non-shocked), against the stub's validation MAE on the same days.
3. A feature stays only if dropping it raises validation MAE by ≥ 0.3 portions. Otherwise it is dropped (simplest model wins ties).
4. Intervals: I2 over I1 only if |coverage − 0.80| is smaller by ≥ 0.02 on validation.
5. The chosen config is written back into this file under "Frozen v0.2 configuration" **before** the test run.

## What will be reported (whatever comes out)

Test window, v0.1 vs v0.2 vs stub: pooled MAE, paired win rate (and a bootstrap CI), p10–p90 coverage, Dec 1–14 and Dec 1–21.
Verdict: **v0.2 clears the 60% bar only if its paired win rate on the test window ≥ 0.60.** If it does not, the table says so.

## v0.2 — validation results and frozen configuration (written BEFORE the test window was scored)

Validation = Nov 1–30 (n = 139 non-shocked samples), walk-forward, weekly refit on strictly earlier days. Stub MAE on the same
days: **57.36**. MAE in portions; "win" = share of samples where the calibrated p50 is closer to actual than the stub.

| candidate (on top of F0 = v0.1) | val MAE | Δ vs F0 | win vs stub | kept? |
|---|---|---|---|---|
| F0 = v0.1 (real `fit_calibration`) | 55.34 | — | 0.568 | reference |
| F1 lag-1 / lag-7 residuals | 55.58 | +0.28 | 0.561 | no |
| F1 EWMA(α=0.2) level | 55.42 | +0.08 | 0.568 | no |
| F2 rain + tmax (global) | 55.63 | +0.33 | 0.547 | no |
| F2 + per-outlet rain slope | 55.59 | +0.29 | 0.554 | no |
| F3 rain × delivery share | 55.63 | +0.33 | 0.547 | no |
| F4 outlet × weekday (k=40; k=5 gives 56.27) | 55.42 | +0.12 | 0.540 | no |
| F5 per-segment multipliers | 55.28 | −0.02 | 0.561 | no (< 0.3) |
| F7 engine-deviation slope (post-hoc, see below) | 55.29 | −0.01 | 0.561 | no |
| **F4L location × weekday** (post-hoc, see below), real `fit_calibration(version="v0.2")`, k = 5/10/20/40 | 54.83 / 54.76 / **54.75** / 54.80 | −0.6 | 0.525 / 0.532 / 0.554 / 0.561 | **yes, k = 20** |

(The F1–F5/F7 rows were run with a throwaway joint-ridge harness, not shipped; F0 there is 55.30. The shipped fit is the sequential
empirical-Bayes one.) Validation p10–p90 coverage (nominal 0.80): v0.1 0.755, v0.2 0.755. Interval method I2 (empirical
quantiles) was **not built**: coverage is within 0.05 of nominal and the extra machinery was not worth it; I1 (Gaussian log-sd from
residuals) stays.

What the residual diagnostics said (train + validation, before Dec 1): residual autocorrelation lag-1 0.07, lag-2 −0.01, lag-7
−0.02 (nothing for F1 to use); residual vs rain −0.07, vs tmax +0.05; weekly mean residual flat (no level drift). The one
real pattern: the engine treats Sat/Sun as the weekend in every city, while **Dubai's residuals are strongly positive on Fri/Sat**
(t ≈ +5.3, +3.0 vs the Hyderabad outlets' Mon/Tue-heavy negatives). That is what F4L captures with 14 shrunk numbers instead of 35.

### Post-hoc amendments (disclosed)

* **F7** (slope of ln demand on the engine's deviation from its outlet mean) and **F4L** (location × weekday) were **not** in the
  original menu. They were added after the residual diagnostics above, which looked at all pre-December data **including the
  validation window**, so the validation score of F4L is partly in-sample *for the idea* (not for the fitted numbers, which are
  walk-forward). Treat the −0.6 MAE as optimistic. No test-window data was used.
* Hyper-parameters `k_outlet = k_weekday = 20` were **left at v0.1's values** (chosen by walk-forward CV in v0.1). A 4×4 grid on
  validation showed (k_outlet, k_weekday) = (40, 5) at 54.3, but spread across the grid was ±1 MAE on n = 139 and the best cell had the
  *lowest* win rate (0.525): that is noise-mining, so it was not adopted.

### Frozen v0.2 configuration

`fit_calibration(obs, train_end, version="v0.2")`: ln(obs/p50) = outlet bias (k=20) + weekday effect (k=20) + **location × weekday
effect (k=20, on what the first two leave)**, shocked days excluded, clip ±0.5, Gaussian log-sd intervals (I1, dof-corrected for 14
extra parameters). **Fit on all of 2026-08-24 … 2026-11-30** (455 usable outlet-days, same as v0.1). Rejected and not shipped:
F1, F2, F3, F5, F7, outlet × weekday. F6 (festival/cricket/holiday) not learnable from pre-December data.

---

## v0.2 — TEST-WINDOW RESULT (scored once, frozen config, nothing tuned on it)

Reproduce: `cd backend && ../.venv/bin/python ../docs/research/calibration_eval.py` (writes `calibration_results.json`; `--validation` reproduces the Nov table without reading any December day).
Fit window for both v0.1 and v0.2: 2026-08-24 … 2026-11-30 (455 outlet-days). MAE in portions, shocked days excluded. "Win" is the referee's paired
win rate vs the seasonal-naive stub (`world_win_rate`); the bootstrap CI is on the same quantity recomputed per sample (ties and rounding make it differ by ≤ 0.01).

| window | system | MAE | win rate vs stub | p10–p90 coverage (target 0.80) |
|---|---|---|---|---|
| **Dec 1–14** (n = 68) | seasonal-naive stub | 57.15 | — | — |
| | raw engine | 64.53 | 0.412 | 0.603 |
| | v0.1 calibrated | 55.61 | 0.559 | 0.779 |
| | **v0.2 calibrated** | **54.03** | **0.581** (bootstrap 0.574, 95% CI [0.456, 0.691]) | 0.750 |
| **Dec 1–21** (n = 102) | seasonal-naive stub | 58.86 | — | — |
| | raw engine | 67.15 | 0.397 | 0.559 |
| | v0.1 calibrated | 57.91 | 0.510 | 0.775 |
| | **v0.2 calibrated** | **56.21** | **0.524** (bootstrap 0.520, 95% CI [0.422, 0.618]) | 0.765 |

Paired MAE differences (bootstrap, 5000 resamples): v0.2 − stub = −3.13 [−7.84, +1.52] on Dec 1–14 and −2.65 [−6.52, +1.13] on Dec 1–21;
v0.2 − v0.1 = −1.59 [−3.75, +0.59] and −1.70 [−3.44, +0.08].

### Verdict

**v0.2 does NOT clear the 60% promotion bar.** Test-window paired win rate is 0.581 on Dec 1–14 and 0.524 on Dec 1–21; the
lower end of both confidence intervals is far below 0.60 and the upper end barely reaches it. The bar, the baseline and the ground truth were not touched.

What is true, honestly stated:

* v0.2 has the lowest MAE of all four systems in both windows (−1.6 to −1.7 portions vs v0.1; −2.7 to −3.1 vs the stub). Both
  MAE intervals include 0 (v0.2 − v0.1 on Dec 1–21 only just: upper bound +0.08), so this is "probably better, not demonstrated".
* The gain over v0.1 comes almost entirely from **Dubai** (Dec 1–14 MAE 43.66 → 38.01 vs stub 39.20; the raw engine treats Sat/Sun as the weekend
  in every city, Dubai's real peak is Fri/Sat). Hyderabad outlets move by ≤ 1.3 portions, and hyd-banjara got slightly *worse* (84.32 → 85.41; stub 82.01).
* The engine still loses to the stub in hyd-banjara in both windows, and the win-rate bar fails because a calibrated model with an
  MAE edge of ~3 portions at a per-day noise of ~55 wins only ~52–58% of days. The noise floor is not far below the stub's MAE (≈ 51 for an oracle that knew the
  residual sd), so there is little headroom for a 60% win rate on this data size.
* Everything the residual diagnostics could not support was rejected: lag-1/lag-7/EWMA (autocorrelation ≈ 0), weather and rain × delivery-share
  (|corr| < 0.08), per-segment multipliers, outlet × weekday. Festival / cricket / holiday effects (F6) were not learnable from pre-December data
  (real calendar starts Dec 1, cricket Dec 13), so they stay at the engine prior. Whether they help in Jan–Feb is untested.
* Coverage: v0.2 is slightly *under* v0.1 (0.750 vs 0.779 on 68 days), both below the 0.80 target; I2 (empirical quantile intervals) was not built.
* Rolling-origin (14-day windows, refit before each): v0.2 ≤ v0.1 in all five windows, v0.2 < stub in 2 of 5 (Nov 2–15, Dec 1–14) and within 0.1 in a third (Oct 19: 41.85 vs 41.90).

### Caveats

1. December had been seen at aggregate level for v0.1 and the stub before this pre-registration (disclosed at the top); no v0.2 model saw a December day.
2. F4L (location × weekday) was added post-hoc after looking at pre-December residuals, validation window included; its validation gain is optimistic.
   The test window is the honest read: it held up (−1.6 MAE vs v0.1), with the caveat of a single 3-week window and n = 68–102.
3. 102 test samples is small: a 0.60 bar sits inside the 95% interval of every win rate here, so "fails the bar" really means "not demonstrated to pass it".

### To reach 60% honestly (not done here)

More history (each added week narrows the intervals), real festival/cricket variation once Dec–Mar calendars carry data, and an engine-side fix for the
Fri/Sat weekend in Dubai (Gulf weekend) rather than a calibration patch. None of these is a calibration trick; all of them need new data or an engine change the brief did not ask for.

---

# v0.3 — pre-registration (written 2026-12-23, BEFORE any v0.3 number was computed)

**Hypothesis.** The v0.2 gain over v0.1 is almost entirely Dubai (the engine flags Sat/Sun as the weekend in every city; Dubai's
real peak is Fri/Sat). If the *engine itself* knows the local weekend, the plain v0.1 calibration (outlet bias + weekday effect)
should capture that gain without a post-hoc location × weekday term, and the engine should be right for a reason rather than patched.

**The one change.** `SegmentDemandWorld(local_weekend=True)`: the weekend flag follows the location's country, derived from config
(`drivers.cache.LOCATIONS[loc]["country"]`, which mirrors the seed branch residency IN / UAE) via `params.WEEKEND_DAYS_BY_COUNTRY`
= `{"IN": Sat/Sun, "AE": Fri/Sat}`; no outlet ids are hard-coded. Default stays `False` (Sat/Sun everywhere), so raw / v0.1 / v0.2 are unchanged.
Calibration `version="v0.3"` = the v0.1 fit structure (no location term) applied on top of that engine; `CalibratedWorld` refuses to wrap a
v0.3 calibration around an engine without `local_weekend`. Nothing else changes: same k = 20/20, clip ±0.5, I1 intervals, fit window
2026-08-24 … 2026-11-30, referee, stub and 60% bar untouched. No hyper-parameter is tuned.

**Candidates scored (fixed in advance).**
| id | system | role |
|---|---|---|
| S | seasonal-naive stub | referee baseline |
| V1 | raw engine + v0.1 calibration | reference |
| V2 | raw engine + v0.2 calibration | reference (v0.2 verdict stands as published) |
| **V3** | **local-weekend engine + v0.3 calibration** | **the promotion candidate** |
| V3L | local-weekend engine + v0.2 calibration (adds location × weekday on top) | diagnostic only, never promotable: answers "does it double count?" |

**Metrics.** Paired win rate vs stub (referee's `world_win_rate`, plus bootstrap CI), MAE, p10–p90 coverage (nominal 0.80); per-location table
(Dubai vs Hyderabad outlets).
**Windows.** Test: Dec 1–14 and Dec 1–21 (same as v0.2). Validation (sanity only, walk-forward weekly refit, strictly earlier days): Nov 1–30.
**Verdict rule.** V3 is promoted (default flips from v0.1) **only if its paired win rate ≥ 0.60 on the test window(s)**. Otherwise v0.1 stays the default and the table says so.
**Procedure.** Validate on pre-December data only → freeze (this config, written below) → score the test window ONCE.

**Contamination.** Same as v0.2: December is "seen" at aggregate level for S, raw and V1, and the Fri/Sat idea itself came from pre-December
residuals plus the v0.2 Dec result (the Dubai gain was visible there). So the *hypothesis* is not independent of December, even though no V3 number existed before this section was written. Treat a pass as weaker evidence than a virgin window would give.

## v0.3 — validation results and frozen configuration (written BEFORE the test window was scored)

Nov 1–30, n = 139 non-shocked samples, walk-forward weekly refit on strictly earlier days (`calibration_eval.py --validation-v03`; no December day read). Stub MAE 57.36. MAE in portions.

| system | MAE | win vs stub | coverage | Dubai MAE | Hyderabad MAE |
|---|---|---|---|---|---|
| raw engine | 58.51 | 0.518 | – | 39.69 | 63.25 |
| raw, local weekend | 58.89 | 0.525 | – | 41.60 | 63.25 |
| V1 (v0.1) | 55.34 | 0.568 | 0.755 | 38.17 | 59.68 |
| V2 (v0.2) | 54.75 | 0.554 | 0.755 | 37.90 | 58.99 |
| **V3 (local-weekend engine + v0.3)** | 55.82 | 0.540 | 0.763 | 42.65 | 59.15 |
| V3L (V3 engine + location × weekday) | 55.12 | 0.540 | 0.755 | 40.49 | 58.81 |

Reading: on validation the local-weekend engine is **worse for Dubai**, not better (raw 39.69 → 41.60; calibrated V3 42.65 vs V1 38.17). The hypothesis is not supported before
touching the test window: moving the engine's weekend multipliers (weekend families ×2.10, late-night ×1.60, office lunch ×0.35) onto Fri/Sat over-corrects, because Dubai's real
Fri/Sat lift is smaller than the engine's Sat/Sun weekend step. Hyderabad rows differ from V1 only through the shared outlet/weekday fit, not the engine.
Per the pre-registration nothing is tuned: **frozen = V3 as specified above** (`SegmentDemandWorld(local_weekend=True)` + `fit_calibration(version="v0.3")`, k = 20/20, fit 2026-08-24 … 2026-11-30). The test window is now scored once.

## v0.3 — TEST-WINDOW RESULT (scored once, frozen config, nothing tuned on it)

Reproduce: `cd backend && ../.venv/bin/python ../docs/research/calibration_eval.py --test-v03` (writes `calibration_results_v03.json`). Same fit window (2026-08-24 … 2026-11-30, 455 outlet-days) for every row. MAE in portions, shocked days excluded; win = referee paired win rate vs the stub.

| window | system | MAE | win vs stub | coverage (0.80) | Dubai MAE (stub) win | Hyderabad MAE (stub) win |
|---|---|---|---|---|---|---|
| **Dec 1–14** (n = 68; Dubai 14, Hyd 54) | stub | 57.15 | – | – | 39.20 | 61.81 |
| | raw engine | 64.53 | 0.412 | – | 44.99 · 0.429 | 69.59 · 0.407 |
| | raw, local weekend | 62.10 | 0.441 | – | 33.19 · 0.571 | 69.59 · 0.407 |
| | V1 v0.1 | 55.61 | 0.559 | 0.779 | 43.66 · 0.500 | 58.71 · 0.574 |
| | V2 v0.2 | 54.03 | 0.581 | 0.750 | 38.01 · 0.643 | 58.18 · 0.565 |
| | **V3 (promotion candidate)** | **53.05** | **0.559** (boot. 0.559, CI [0.441, 0.676]) | 0.765 | 32.84 · 0.643 | 58.29 · 0.537 |
| | V3L (diagnostic) | 52.42 | 0.610 (boot. 0.603, CI [0.485, 0.721]) | 0.779 | 31.25 · 0.786 | 57.91 · 0.565 |
| **Dec 1–21** (n = 102; Dubai 21, Hyd 81) | stub | 58.86 | – | – | 33.89 | 65.34 |
| | raw engine | 67.15 | 0.397 | – | 40.75 · 0.357 | 74.00 · 0.407 |
| | raw, local weekend | 65.17 | 0.426 | – | 31.11 · 0.500 | 74.00 · 0.407 |
| | V1 v0.1 | 57.91 | 0.510 | 0.775 | 39.87 · 0.381 | 62.58 · 0.543 |
| | V2 v0.2 | 56.21 | 0.524 | 0.765 | 35.29 · 0.571 | 61.63 · 0.512 |
| | **V3 (promotion candidate)** | **56.26** | **0.510** (boot. 0.510, CI [0.412, 0.608]) | 0.775 | 32.58 · 0.476 | 62.40 · 0.518 |
| | V3L (diagnostic) | 55.15 | 0.554 (boot. 0.549, CI [0.451, 0.647]) | 0.794 | 30.72 · 0.667 | 61.49 · 0.525 |

Paired MAE differences (bootstrap, 5000): V3 − stub = −4.10 [−9.86, +1.92] (Dec 1–14), −2.60 [−7.46, +2.18] (Dec 1–21); V3 − V1 = −2.56 [−7.25, +1.67] and −1.65 [−5.85, +2.20]; V3 − V2 = −0.97 [−5.07, +3.00] and +0.05 [−3.46, +3.55].

### Verdict

**V3 does NOT clear the 60% bar** (0.559 on Dec 1–14, 0.510 on Dec 1–21). v0.1 stays the default; v0.2 and v0.3 stay opt-in. `local_weekend` is off by default.
Nothing in the table is significant: every MAE interval includes 0 and every win-rate interval includes both 0.50 and (barely) 0.60.

* **Is the Dubai gain from v0.2 captured by the engine? Mostly, yes, on MAE.** The local-weekend engine alone cuts Dubai raw MAE 44.99 → 33.19 (Dec 1–14) and 40.75 → 31.11 (Dec 1–21), *without any calibration* — better than v0.2's calibrated Dubai (38.01, 35.29) — and beats the stub's Dubai MAE (39.20) in the first window. V3 Dubai: 32.84 / 32.58. Overall MAE: V3 ≈ V2 (53.05 vs 54.03; 56.26 vs 56.21).
* **Does v0.3 + location × weekday double count?** Not visibly harmful: V3L (engine weekend **and** the v0.2 location term) is the best row on MAE (52.42, 55.15) and Dubai win rate, so the location term still carries real residual shape beyond the weekend flag (e.g. Fri/Sat magnitude, other weekday shape). That is the opposite of redundancy. But V3L is a diagnostic fixed in advance as non-promotable and was not the pre-registered candidate; its 0.610 on Dec 1–14 (bootstrap 0.603, CI [0.485, 0.721]) is one window, falls to 0.554 on Dec 1–21, and **must not be read as clearing the bar**.
* **Validation and test disagreed on the engine change.** In November the local-weekend engine made Dubai *worse* (raw 39.69 → 41.60; V3 42.65 vs V1 38.17); in December it made Dubai much *better*. With 14–21 Dubai test samples (and ~30 in validation) that is within noise of a single outlet, and the engine's weekend multipliers (families ×2.10, late-night ×1.60, office ×0.35) look too large for Dubai's Fri/Sat lift, so the evidence for "Fri/Sat flag, engine multipliers as-is" is mixed. A follow-up would give the Gulf weekend its own (smaller) segment multipliers rather than reusing the Hyderabad ones.
* Hyderabad is not touched by the engine change (raw-loc = raw there). The V3 vs V1 Hyderabad differences (58.29 vs 58.71, 62.40 vs 62.58) come only from the shared outlet/weekday fit changing once Dubai residuals shrink.
* Coverage: V3 0.765 / 0.775, still under the 0.80 target; I2 not built.

### Caveats
1. Small n (68 / 102; Dubai 14 / 21 is one outlet). A 0.60 bar sits inside every win-rate CI, so "fails" means "not demonstrated to pass".
2. The hypothesis was motivated by v0.2's December Dubai result, so a pass would have been weaker evidence than a virgin window gives; no V3 number existed when this section was pre-registered. The result does not need that discount: it missed.
3. No December day was used to choose anything for V3. The V3L row is reported because the brief asked about double counting, not because it was selected.
