"""World Engine calibration: learn the model's systematic error from OBSERVED sales, the way a business would.

What it does
------------
The World Engine's prep forecast (`portions_p50`) is wrong in a *systematic* way: some outlets run consistently
above/below the model (outlet bias) and some weekdays are consistently off (weekday shape). Both show up in the
outlet's own sales history. We fit, in log space, on past (forecast, observed) pairs:

    ln(observed / forecast) = outlet_bias[outlet] + weekday_effect[weekday] + noise

and then multiply the engine's p50 by exp(outlet_bias + weekday_effect). Both pieces are shrunk toward 0/the
global mean (empirical-Bayes style), so a small history cannot swing the forecast.

Honesty rules (enforced in code, tested in tests/test_calibration.py)
---------------------------------------------------------------------
* Only OBSERVED outcomes: `fit_calibration` takes (forecast, observed) pairs. It never imports or reads the
  ground-truth package (tests/test_separation.py still passes); whoever calls it supplies the observed sales.
* No lookahead: every observation must be dated strictly before `train_end`, otherwise ValueError. The fit
  carries `train_end`; applying it to a day before `train_end` is tagged "IN-SAMPLE" in the prediction.
* Shocked days (outage, flood...) are excluded from the fit, as the Referee excludes them from scoring.
* Confidence comes from the RESIDUAL SPREAD left after calibration (`sigma`), not a constant: p10/p90 are
  widened/narrowed to what the outlet's own residuals say, and confidence is re-derived from that width.

`CalibratedWorld` wraps any WorldEngine without editing it, so it drops into `run_backtest_detailed(world=...)`.
`SegmentDemandWorld(calibration=...)` (see docs/research/calibration.md) is the cleaner long-term hook.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Sequence
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta

from mycelium.contracts import SimDecision, SimulationResult, StateSnapshot
from mycelium.drivers.cache import location_of_outlet

from . import params as P

Z80 = 1.2815515655446004  # standard normal 90th percentile: p10/p90 = p50 * exp(-/+ Z80 * sigma)
DEFAULT_K_OUTLET = 20.0  # pseudo-observations pulling an outlet's bias toward the global bias
DEFAULT_K_WEEKDAY = 20.0  # pseudo-observations pulling a weekday effect toward 0
DEFAULT_K_SIGMA = 20.0  # pseudo-observations pulling an outlet's residual sd toward the pooled sd
DEFAULT_K_LOCATION_WEEKDAY = P.K_LOCATION_WEEKDAY  # v0.2 only
DEFAULT_CLIP = 0.5  # |ln(observed/forecast)| is clipped here before fitting (robust to wild days)
MIN_SIGMA = 0.03  # floor: never claim a tighter interval than this, whatever the history says


@dataclass(frozen=True)
class CalibrationObs:
    """One past (forecast, observed) pair for an outlet. `predicted` = what the engine said for `day`
    with the drivers known BEFORE `day`; `observed` = the portions actually demanded that day."""

    outlet_id: str
    day: date
    predicted: float
    observed: float
    shocked: bool = False


@dataclass(frozen=True)
class Calibration:
    train_start: date | None
    train_end: date  # exclusive: every training day < train_end; valid for forecasting days >= train_end
    n_obs: int  # observations used (shocked and unusable ones are excluded)
    global_bias: float  # mean ln(observed/forecast) over all outlets
    outlet_bias: dict[str, float]
    outlet_n: dict[str, int]
    weekday_effect: tuple[float, ...]  # Monday..Sunday, ln-scale, added on top of the outlet bias
    outlet_sigma: dict[str, float]  # residual sd of ln(observed/forecast) AFTER calibration (shrunk per outlet)
    sigma_pooled: float
    k_outlet: float = DEFAULT_K_OUTLET
    k_weekday: float = DEFAULT_K_WEEKDAY
    notes: list[str] = field(default_factory=list)
    # v0.2 additions (defaults reproduce v0.1 exactly, and old persisted dicts still load)
    version: str = "v0.1"
    location_weekday_effect: dict[str, tuple[float, ...]] = field(default_factory=dict)  # city -> Mon..Sun, ln-scale
    k_location_weekday: float = DEFAULT_K_LOCATION_WEEKDAY

    # ---- use ----------------------------------------------------------------------------------------------
    def log_adjustment(self, outlet_id: str, day: date) -> float:
        adj = self.outlet_bias.get(outlet_id, self.global_bias) + self.weekday_effect[day.weekday()]
        lw = self.location_weekday_effect.get(location_of_outlet(outlet_id))
        return adj + (lw[day.weekday()] if lw else 0.0)

    def factor(self, outlet_id: str, day: date) -> float:
        """Multiplier for the engine's p50 on `day`."""
        return math.exp(self.log_adjustment(outlet_id, day))

    def sigma(self, outlet_id: str) -> float:
        return self.outlet_sigma.get(outlet_id, self.sigma_pooled)

    def in_sample(self, day: date) -> bool:
        return day < self.train_end

    # ---- persistence (plain JSON-able dict, e.g. for the store) -------------------------------------------
    def to_dict(self) -> dict:
        d = asdict(self)
        d["train_start"] = self.train_start.isoformat() if self.train_start else None
        d["train_end"] = self.train_end.isoformat()
        d["weekday_effect"] = list(self.weekday_effect)
        d["location_weekday_effect"] = {k: list(v) for k, v in self.location_weekday_effect.items()}
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "Calibration":
        d = dict(d)
        d["train_start"] = date.fromisoformat(d["train_start"]) if d.get("train_start") else None
        d["train_end"] = date.fromisoformat(d["train_end"])
        d["weekday_effect"] = tuple(d["weekday_effect"])
        d["location_weekday_effect"] = {k: tuple(v) for k, v in d.get("location_weekday_effect", {}).items()}
        return cls(**d)

    def summary(self) -> str:
        w = " ".join(f"{x:+.3f}" for x in self.weekday_effect)
        b = ", ".join(f"{o} x{math.exp(v):.3f} (n={self.outlet_n.get(o, 0)}, sd {self.sigma(o):.3f})"
                      for o, v in sorted(self.outlet_bias.items()))
        lw = "".join(f"; {c} extra weekday effects (ln, Mon..Sun): " + " ".join(f"{x:+.3f}" for x in v)
                     for c, v in sorted(self.location_weekday_effect.items()))
        return (f"[{self.version}] trained on {self.n_obs} observed outlet-days {self.train_start}..{self.train_end - timedelta(days=1)}; "
                f"outlet factors: {b}; weekday effects (ln, Mon..Sun): {w}{lw}")


# ======================================================================================================
# fitting
# ======================================================================================================
def _usable(o: CalibrationObs) -> bool:
    return (not o.shocked and o.predicted > 0 and o.observed > 0
            and math.isfinite(o.predicted) and math.isfinite(o.observed))


def fit_calibration(observations: Iterable[CalibrationObs], train_end: date, *, k_outlet: float = DEFAULT_K_OUTLET,
                    k_weekday: float = DEFAULT_K_WEEKDAY, k_sigma: float = DEFAULT_K_SIGMA,
                    clip: float = DEFAULT_CLIP, min_obs: int = 14, version: str | None = None,
                    k_location_weekday: float = DEFAULT_K_LOCATION_WEEKDAY) -> Calibration:
    """Fit outlet bias + weekday effect (+ residual spread) from past observations.

    `version` "v0.1" (default, `params.CALIBRATION_VERSION`) = outlet bias + weekday effect. "v0.2" additionally fits a
    location x weekday effect (shrunk toward 0 with `k_location_weekday`) on what the first two leave over.

    "v0.3" fits the same terms as v0.1 but is meant for an engine with `local_weekend=True` (observations must be collected
    from that engine; `CalibratedWorld` refuses a mismatch). No location x weekday term: the engine owns the weekend now.

    `train_end` is EXCLUSIVE and must be the first day the calibration will be used on (or earlier). Any
    observation dated on/after it raises ValueError: that is lookahead, and we refuse to fit on it.
    """
    version = version or P.CALIBRATION_VERSION
    if version not in P.CALIBRATION_VERSIONS:
        raise ValueError(f"unknown calibration version {version!r}; use one of {P.CALIBRATION_VERSIONS}")
    obs = list(observations)
    late = [o for o in obs if o.day >= train_end]
    if late:
        raise ValueError(f"lookahead: {len(late)} observation(s) dated on/after train_end={train_end} "
                         f"(first: {min(o.day for o in late)}); calibration may only learn from the past")
    use = [o for o in obs if _usable(o)]
    if len(use) < min_obs:
        raise ValueError(f"need at least {min_obs} usable observations to calibrate, got {len(use)} "
                         f"({len(obs) - len(use)} dropped as shocked/invalid)")
    e = [max(-clip, min(clip, math.log(o.observed / o.predicted))) for o in use]
    g = sum(e) / len(e)
    outlets = sorted({o.outlet_id for o in use})
    n_o = {oid: sum(1 for o in use if o.outlet_id == oid) for oid in outlets}
    bias = {oid: (sum(x for x, o in zip(e, use) if o.outlet_id == oid) + k_outlet * g) / (n_o[oid] + k_outlet)
            for oid in outlets}
    wd = []
    for w in range(7):
        r = [x - bias[o.outlet_id] for x, o in zip(e, use) if o.day.weekday() == w]
        wd.append(sum(r) / (len(r) + k_weekday))
    lw: dict[str, tuple[float, ...]] = {}
    if version == "v0.2":
        for city in sorted({location_of_outlet(oid) for oid in outlets}):
            cells = []
            for w in range(7):
                r = [x - bias[o.outlet_id] - wd[w] for x, o in zip(e, use)
                     if o.day.weekday() == w and location_of_outlet(o.outlet_id) == city]
                cells.append(sum(r) / (len(r) + k_location_weekday))
            lw[city] = tuple(cells)
    adj = lambda x, o: x - bias[o.outlet_id] - wd[o.day.weekday()] - (lw[location_of_outlet(o.outlet_id)][o.day.weekday()] if lw else 0.0)  # noqa: E731
    # residual spread after calibration; mean-zero by construction up to shrinkage, so sd = rms
    resid = [adj(x, o) for x, o in zip(e, use)]
    dof = max(len(use) - len(outlets) - 7 - 7 * len(lw), 1)  # parameters spent on the fit: in-sample residuals run small
    pooled = max(math.sqrt(sum(r * r for r in resid) / dof), MIN_SIGMA)
    sig = {}
    for oid in outlets:
        rr = [r for r, o in zip(resid, use) if o.outlet_id == oid]
        s2 = (sum(r * r for r in rr) * len(use) / dof + k_sigma * pooled**2) / (len(rr) + k_sigma)
        sig[oid] = max(math.sqrt(s2), MIN_SIGMA)
    return Calibration(train_start=min(o.day for o in use), train_end=train_end, n_obs=len(use), global_bias=g,
                       outlet_bias=bias, outlet_n=n_o, weekday_effect=tuple(wd), outlet_sigma=sig,
                       sigma_pooled=pooled, k_outlet=k_outlet, k_weekday=k_weekday,
                       notes=[f"{len(obs) - len(use)} shocked/invalid observations excluded"],
                       version=version, location_weekday_effect=lw, k_location_weekday=k_location_weekday)


# ======================================================================================================
# building the training set from the engine's own past forecasts + observed sales
# ======================================================================================================
Observe = Callable[[str, date], "tuple[float, bool] | None"]  # (outlet, day) -> (observed portions, shocked) | None


def collect_observations(world, company, observe: Observe, start: date, train_end: date,
                         outlet_ids: Sequence[str] | None = None) -> list[CalibrationObs]:
    """Replay the engine's forecast for each day in [start, train_end) and pair it with the observed sales.

    `observe` is supplied by the caller (the business's sales ledger); this module never reads ground truth.
    The forecast uses the state snapshot built from FORECAST drivers (what was known before the day), exactly
    as the backtest does. Days `observe` returns None for are skipped (no sales record, no observed weather).
    """
    from mycelium.drivers.state import build_state_snapshot, outlet_ids as company_outlets  # late: avoid import cycles

    outlets = list(outlet_ids or company_outlets(company))
    out: list[CalibrationObs] = []
    day = start
    while day < train_end:
        state = None
        for oid in outlets:
            seen = observe(oid, day)
            if seen is None:
                continue
            state = state or build_state_snapshot(company, day, 1)
            p50 = world.simulate(SimDecision(decision_type="prep.quantity", outlet_id=oid), 1, state
                                 ).prediction.outcomes["portions_p50"]
            out.append(CalibrationObs(oid, day, float(p50), float(seen[0]), bool(seen[1])))
        day += timedelta(days=1)
    return out


# ======================================================================================================
# applying it
# ======================================================================================================
def _phi(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def _lognormal_stockout(prep: float, p50: float, sigma: float) -> float:
    """P(demand > prep) for demand ~ lognormal(median p50, log-sd sigma)."""
    if prep <= 0:
        return 1.0
    return 1 - _phi(math.log(prep / p50) / sigma)


class CalibratedWorld:
    """Wraps a WorldEngine; for 'prep.quantity' it shifts p50 by the fitted factor and re-derives p10/p90,
    stockout, waste and confidence from the calibrated residual spread. Other decision types pass through.

    Known simplification: the wrapper post-processes the inner result, so the segment breakdown is scaled
    uniformly and horizon > 1 uses the mean of the per-day factors with the single-day sigma (conservative).
    """

    def __init__(self, inner, calibration: Calibration):
        if calibration.version == "v0.3" and not getattr(inner, "local_weekend", False):
            raise ValueError("calibration v0.3 was fitted on an engine with a local weekend: wrap SegmentDemandWorld(local_weekend=True)")
        self.inner, self.calibration = inner, calibration

    def __getattr__(self, name):  # n_samples, seed, ... stay readable
        return getattr(self.inner, name)

    def simulate(self, decision: SimDecision, horizon_days: int, state: StateSnapshot) -> SimulationResult:
        if decision.decision_type != "prep.quantity":
            return self.inner.simulate(decision, horizon_days, state)
        cal = self.calibration
        horizon = max(int(horizon_days), 1)
        day0 = state.sim_time.date()
        res = self.inner.simulate(decision, horizon_days, state)
        raw = res.prediction.outcomes
        f = sum(cal.factor(decision.outlet_id, day0 + timedelta(days=k)) for k in range(horizon)) / horizon
        sigma = cal.sigma(decision.outlet_id)
        p50 = raw["portions_p50"] * f
        p10, p90 = p50 * math.exp(-Z80 * sigma), p50 * math.exp(Z80 * sigma)
        cap = raw.get("capacity_portions")
        prep_knob = decision.knobs.get("prep_portions")
        prep = float(prep_knob) if prep_knob is not None else float(round(p50))
        eff_prep = min(prep, cap) if cap is not None else prep
        out = dict(raw)
        out.update(portions_p10=round(p10, 1), portions_p50=round(p50, 1), portions_p90=round(p90, 1),
                   prep_portions=round(prep, 1), stockout_prob=round(_lognormal_stockout(eff_prep, p50, sigma), 3))
        waste_portions = max(eff_prep - p50, 0.0)  # median waste: waste is decreasing in demand, so median(waste)=waste(median)
        out["waste_kg_if_prep_p50"] = round(waste_portions * P.PORTION_KG, 2)
        if "waste_cost_inr_if_prep_p50" in raw:
            # INR per wasted portion from the engine's own recipe/price numbers: probe with a prep that surely wastes
            probe = self.inner.simulate(decision.model_copy(update={"knobs": {**decision.knobs, "prep_portions": math.ceil(raw["portions_p90"] * 1.5) + 50.0}}),
                                        horizon_days, state).prediction.outcomes
            wk = probe.get("waste_kg_if_prep_p50", 0.0)
            if wk > 0:
                out["waste_cost_inr_if_prep_p50"] = round(waste_portions * P.PORTION_KG * probe["waste_cost_inr_if_prep_p50"] / wk, 1)
        rel_cal = (p90 - p10) / max(p50, 1.0)
        rel_raw = (raw["portions_p90"] - raw["portions_p10"]) / max(raw["portions_p50"], 1.0)
        # engine confidence = (1 - rel_width) * (0.4 + 0.6 * real_share): keep the real_share part, swap the width
        conf = res.prediction.confidence * (max(1 - rel_cal, 0.0) / (1 - rel_raw) if rel_raw < 1 else 0.0)
        note = (f"CALIBRATED on observed sales {cal.train_start}..{cal.train_end - timedelta(days=1)} "
                f"(n={cal.n_obs}): p50 x{f:.3f} (outlet bias x{math.exp(cal.outlet_bias.get(decision.outlet_id, cal.global_bias)):.3f} "
                f"and weekday effect{' incl. location x weekday' if cal.location_weekday_effect else ''}; calibration {cal.version}), interval from the outlet's residual spread (log-sd {sigma:.3f}), not the simulator's")
        assumptions = list(res.prediction.assumptions) + [note]
        if cal.in_sample(day0):
            assumptions.append(f"IN-SAMPLE: {day0} is inside the calibration training window (ends before {cal.train_end}); "
                               "do not use this forecast to judge accuracy")
        pred = res.prediction.model_copy(update={
            "outcomes": out, "confidence": round(min(max(conf, 0.0), 1.0), 3), "assumptions": assumptions,
            "rationale": res.prediction.rationale + f"; calibrated x{f:.3f} (log-sd {sigma:.3f})"})
        segments = {n: {k: round(v * f, 1) for k, v in s.items()} for n, s in res.segments.items()}
        return res.model_copy(update={"prediction": pred, "segments": segments})
