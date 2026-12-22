"""Backtest: replay N past days through the full pre-registration loop and return the Scoreboard.

Per day and outlet:  build_state_snapshot (FORECAST drivers: what was known before the day) ->
SegmentDemandWorld.simulate('prep.quantity') -> NaiveBaseline.predict_prep -> referee.log_predictions ->
HeldOutDemandGroundTruth.observe (OBSERVED drivers: what actually happened) -> referee.record_outcome.

Why the world engine does not get the observed series: it has to decide before the day, on forecasts. The
ground truth reads the observed series (its default feed) because it is describing what really happened.

The baseline's history for a day is the ground truth's actuals for the previous `history_days` days (the owner
knows yesterday's sales). Those are NOT scored, only used as input, and never include the day being predicted.

Idempotent: decision ids are deterministic (`bt:<company>:<outlet>:<day>`), so re-running an overlapping window
reuses the stored pre-registered predictions instead of adding duplicate samples. The scoreboard returned is for
THIS run's decisions only; `referee.scoreboard()` is everything ever logged.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Callable

from mycelium.contracts import CompanyConfig, EventType, SimDecision
from mycelium.contracts.referee import Scoreboard
from mycelium.drivers.cache import location_of_outlet
from mycelium.drivers.state import build_state_snapshot
from mycelium.drivers.state import outlet_ids as company_outlet_ids
from mycelium.groundtruth import HeldOutDemandGroundTruth
from mycelium.store.sqlite import Database
from mycelium.world import SegmentDemandWorld

from .baseline import NaiveBaseline
from .sqlite_referee import SqliteReferee

DECISION_TYPE = "prep.quantity"
Emit = Callable[[EventType, str, dict], None]  # same shape as store.sqlite.Emit: (type, company_id, payload)


@dataclass
class BacktestRun:
    scoreboard: Scoreboard
    decision_ids: list[str] = field(default_factory=list)
    n_scored: int = 0  # samples scored in this run (new + reused)
    n_new: int = 0  # newly pre-registered + scored in this run
    n_reused: int = 0  # already in the referee from an earlier run
    skipped_days: list[str] = field(default_factory=list)  # no observed weather cached: not invented, skipped


def _has_observed_weather(truth, outlet: str, day: date) -> bool:
    feed = getattr(truth, "feed", None)
    if feed is None:
        return True
    return bool(feed.get("weather.tmax_c", location_of_outlet(outlet), day, day))


def sales_history(outlet_id: str, day: date, today: date, days: int = 28, truth=None) -> dict[date, float]:
    """The owner's sales ledger for the ``days`` days that are already over (or ending) by ``today`` and before
    ``day``. A forecast for a far-off day must not see sales that have not happened yet."""
    truth = truth or HeldOutDemandGroundTruth()
    decision = SimDecision(decision_type=DECISION_TYPE, outlet_id=outlet_id)
    end = min(day - timedelta(days=1), today)
    history: dict[date, float] = {}
    for i in range(days):
        d = end - timedelta(days=i)
        try:
            history[d] = truth.observe(decision, d).values["portions"]
        except Exception:  # no observed series that day
            continue
    return history


def run_backtest_detailed(company: CompanyConfig, db: Database, start_day: date, days: int = 28,
                          outlet_ids: list[str] | None = None, *, referee: SqliteReferee | None = None,
                          world=None, truth=None, baseline: NaiveBaseline | None = None, emit: Emit | None = None,
                          history_days: int = 28, include_shocked: bool = False) -> BacktestRun:
    referee = referee or SqliteReferee(db, company.id)
    world = world or SegmentDemandWorld(n_samples=500, seed=7)
    truth = truth or HeldOutDemandGroundTruth()
    baseline = baseline or NaiveBaseline()
    outlets = outlet_ids or company_outlet_ids(company)
    known = set(company_outlet_ids(company))
    if bad := [o for o in outlets if o not in known]:
        raise ValueError(f"unknown outlet ids {bad}; company has {sorted(known)}")
    actuals: dict[tuple[str, date], float] = {}  # ground-truth demand cache, used as baseline history

    def demand(outlet: str, d: date) -> float:
        if (outlet, d) not in actuals:
            actuals[(outlet, d)] = truth.observe(SimDecision(decision_type=DECISION_TYPE, outlet_id=outlet), d).values["portions"]
        return actuals[(outlet, d)]

    run = BacktestRun(scoreboard=Scoreboard())
    for k in range(days):
        day = start_day + timedelta(days=k)
        todo = [o for o in outlets if _has_observed_weather(truth, o, day)]
        if not todo:
            run.skipped_days.append(day.isoformat())
            continue
        state = build_state_snapshot(company, day, 1)
        for outlet in todo:
            did = f"bt:{company.id}:{outlet}:{day.isoformat()}"
            decision = SimDecision(decision_type=DECISION_TYPE, outlet_id=outlet)
            if referee.has_outcome(did):
                run.n_reused += 1
            else:
                if not referee.has_prediction(did):
                    sim = world.simulate(decision, 1, state)
                    history = {day - timedelta(days=i): demand(outlet, day - timedelta(days=i))
                               for i in range(1, history_days + 1)}
                    llm = baseline.predict_prep(outlet, day, history)
                    referee.log_predictions(did, DECISION_TYPE, llm, sim.prediction)  # BEFORE the outcome
                outcome = truth.observe(decision, day)
                referee.record_outcome(did, outcome)
                run.n_new += 1
                if emit:
                    emit(EventType.OUTCOME_OBSERVED, company.id, {
                        "decision_id": did, "decision_type": DECISION_TYPE, "outlet_id": outlet,
                        "day": day.isoformat(), "backtest": True, "source": str(outcome.source),
                        "actual_portions": outcome.values.get("portions"), "shocks": outcome.external_shocks,
                        "partition_id": f"branch:{outlet}"})
            run.decision_ids.append(did)
    run.n_scored = len(run.decision_ids)
    if not run.decision_ids:
        raise ValueError(f"no observed weather cached for {start_day}..{start_day + timedelta(days=days - 1)}; "
                         "pick days inside the cache (see backend/data/drivers)")
    run.scoreboard = referee.scoreboard(DECISION_TYPE, include_shocked=include_shocked, decision_ids=run.decision_ids)
    return run


def run_backtest(company: CompanyConfig, db: Database, start_day: date, days: int = 28,
                 outlet_ids: list[str] | None = None, **kw) -> Scoreboard:
    """Convenience wrapper: see run_backtest_detailed for kwargs. Returns just the Scoreboard."""
    return run_backtest_detailed(company, db, start_day, days, outlet_ids, **kw).scoreboard
