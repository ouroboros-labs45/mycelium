"""SqliteReferee: pre-registered predictions, outcomes from allowed sources only, per-decision-type scoreboard.

Tables (created here, own namespace, CREATE TABLE IF NOT EXISTS):
  referee_predictions(decision_id PK, company_id, decision_type, llm_json, world_json, logged_at)
  referee_outcomes(decision_id PK, company_id, observed_at, shocked, json, recorded_at)

Rules enforced:
  * pre-registration: record_outcome() without an earlier log_predictions() for the decision raises.
  * predictions and outcomes are immutable: a second log/record for the same decision raises.
  * outcome.source must be in ALLOWED_OUTCOME_SOURCES (never the simulator).
  * a decision type must have a declared scoring target (see targets.TARGETS).

Scoring (see ``scoreboard``): absolute error on the target key. ``llm_mae`` / ``world_mae`` are each averaged over
the samples where that source made a prediction; ``world_win_rate`` over samples where BOTH did (a tie counts
as half a win). Samples whose outcome has external_shocks are counted in ``shocked_count`` and excluded from
everything else unless ``include_shocked=True`` (then they also count in ``sample_count``).
"""

from __future__ import annotations

from collections.abc import Collection
from datetime import datetime, timezone

from mycelium.contracts.decision import Outcome, Prediction, PredictionSource
from mycelium.contracts.referee import ALLOWED_OUTCOME_SOURCES, Scoreboard, ScoreRow
from mycelium.store.sqlite import Database

from .targets import TARGETS, Target

SCHEMA = """
CREATE TABLE IF NOT EXISTS referee_predictions (
  decision_id TEXT PRIMARY KEY, company_id TEXT NOT NULL, decision_type TEXT NOT NULL,
  llm_json TEXT, world_json TEXT, logged_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS referee_pred_company ON referee_predictions(company_id, decision_type);
CREATE TABLE IF NOT EXISTS referee_outcomes (
  decision_id TEXT PRIMARY KEY, company_id TEXT NOT NULL, observed_at TEXT NOT NULL, shocked INTEGER NOT NULL,
  json TEXT NOT NULL, recorded_at TEXT NOT NULL);
"""


class RefereeError(ValueError):
    pass


class PreRegistrationError(RefereeError):
    """Outcome offered for a decision whose predictions were not logged first."""


class DisallowedOutcomeSource(RefereeError):
    """Outcome source is not one of ALLOWED_OUTCOME_SOURCES (e.g. it came from the simulator)."""


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class SqliteReferee:
    def __init__(self, db: Database, company_id: str, targets: dict[str, Target] | None = None):
        self.db, self.company_id = db, company_id
        self.targets = targets if targets is not None else TARGETS
        with db.lock:
            db.conn.executescript(SCHEMA)

    # ------------------------------------------------------------------ pre-registration
    def log_predictions(self, decision_id: str, decision_type: str, llm_pred: Prediction | None,
                        sim_pred: Prediction | None) -> None:
        if decision_type not in self.targets:
            raise RefereeError(f"no scoring target declared for decision type {decision_type!r} "
                               f"(known: {sorted(self.targets)}); add it to referee.targets.TARGETS")
        if llm_pred is None and sim_pred is None:
            raise RefereeError("log_predictions needs at least one prediction")
        if llm_pred is not None and llm_pred.source != PredictionSource.LLM:
            raise RefereeError(f"llm_pred must have source=llm, got {llm_pred.source!r}")
        if sim_pred is not None and sim_pred.source != PredictionSource.WORLD:
            raise RefereeError(f"sim_pred must have source=world, got {sim_pred.source!r}")
        with self.db.lock:
            if self.has_prediction(decision_id):
                raise RefereeError(f"{decision_id} is already pre-registered; predictions are immutable")
            self.db.execute(
                "INSERT INTO referee_predictions VALUES (?,?,?,?,?,?)",
                (decision_id, self.company_id, decision_type,
                 llm_pred.model_dump_json() if llm_pred else None,
                 sim_pred.model_dump_json() if sim_pred else None, _now()))

    def record_outcome(self, decision_id: str, outcome: Outcome) -> None:
        if outcome.source not in ALLOWED_OUTCOME_SOURCES:
            raise DisallowedOutcomeSource(
                f"outcome source {outcome.source!r} not allowed; allowed: "
                f"{sorted(str(s) for s in ALLOWED_OUTCOME_SOURCES)}")
        with self.db.lock:
            if not self.has_prediction(decision_id):
                raise PreRegistrationError(f"no predictions logged for {decision_id}: log_predictions must come first")
            if self.has_outcome(decision_id):
                raise RefereeError(f"{decision_id} already has an outcome; outcomes are immutable")
            self.db.execute(
                "INSERT INTO referee_outcomes VALUES (?,?,?,?,?,?)",
                (decision_id, self.company_id, outcome.observed_at.isoformat(), int(bool(outcome.external_shocks)),
                 outcome.model_dump_json(), _now()))

    def has_prediction(self, decision_id: str) -> bool:
        return self.db.execute("SELECT 1 FROM referee_predictions WHERE decision_id=? AND company_id=?",
                               (decision_id, self.company_id)).fetchone() is not None

    def has_outcome(self, decision_id: str) -> bool:
        return self.db.execute("SELECT 1 FROM referee_outcomes WHERE decision_id=? AND company_id=?",
                               (decision_id, self.company_id)).fetchone() is not None

    # ------------------------------------------------------------------ scoring
    def scoreboard(self, decision_type: str | None = None, *, since: datetime | None = None,
                   include_shocked: bool = False, decision_ids: Collection[str] | None = None) -> Scoreboard:
        """``since`` filters on outcome.observed_at. ``decision_ids`` (extra, not in the Protocol) restricts the
        board to one batch, e.g. a single backtest run. A named ``decision_type`` always gets a row (zeros if empty)."""
        sql = ("SELECT p.decision_id, p.decision_type, p.llm_json, p.world_json, o.json AS outcome_json "
               "FROM referee_predictions p JOIN referee_outcomes o ON o.decision_id=p.decision_id "
               "WHERE p.company_id=?")
        params: list = [self.company_id]
        if decision_type is not None:
            sql += " AND p.decision_type=?"
            params.append(decision_type)
        rows = self.db.execute(sql + " ORDER BY p.rowid", tuple(params)).fetchall()
        wanted = set(decision_ids) if decision_ids is not None else None
        since = _aware(since) if since else None

        acc: dict[str, dict] = {}
        if decision_type is not None:
            acc[decision_type] = self._blank()
        for r in rows:
            if wanted is not None and r["decision_id"] not in wanted:
                continue
            t = self.targets.get(r["decision_type"])
            if t is None:
                continue
            out = Outcome.model_validate_json(r["outcome_json"])
            if since and _aware(out.observed_at) < since:
                continue
            actual = out.values.get(t.outcome_key)
            llm = self._predicted(r["llm_json"], t)
            world = self._predicted(r["world_json"], t)
            if actual is None or (llm is None and world is None):
                continue  # unscorable: no actual, or neither prediction carried the target key
            a = acc.setdefault(r["decision_type"], self._blank())
            if out.external_shocks:
                a["shocked"] += 1
                if not include_shocked:
                    continue
            a["n"] += 1
            a["start"] = min(a["start"], out.observed_at, key=_aware) if a["start"] else out.observed_at
            a["end"] = max(a["end"], out.observed_at, key=_aware) if a["end"] else out.observed_at
            if llm is not None:
                a["llm"].append(abs(llm - actual))
            if world is not None:
                a["world"].append(abs(world - actual))
            if llm is not None and world is not None:
                a["pairs"].append(1.0 if abs(world - actual) < abs(llm - actual)
                                  else 0.5 if abs(world - actual) == abs(llm - actual) else 0.0)
        mean = lambda xs: sum(xs) / len(xs) if xs else None  # noqa: E731
        return Scoreboard(rows={
            dt: ScoreRow(decision_type=dt, sample_count=a["n"], shocked_count=a["shocked"],
                         llm_mae=_r(mean(a["llm"])), world_mae=_r(mean(a["world"])),
                         world_win_rate=_r(mean(a["pairs"])), window_start=a["start"], window_end=a["end"])
            for dt, a in acc.items()})

    def calibration(self, decision_type: str = "prep.quantity", *, include_shocked: bool = False,
                    decision_ids: Collection[str] | None = None,
                    quantiles: tuple[tuple[float, str], ...] = ((0.1, "portions_p10"), (0.5, "portions_p50"),
                                                                (0.9, "portions_p90"))) -> dict:
        """Quantile reliability of the World Engine: for each stated quantile q, the share of actuals that fell at
        or below the predicted value. A calibrated forecaster lands near q (p10 → 10%, p90 → 90%), and its p10–p90
        band covers ~80%. Read alongside ``n``: with a few dozen samples, ±10 pts is noise."""
        t = self.targets.get(decision_type)
        rows = self.db.execute(
            "SELECT p.decision_id, p.world_json, o.json AS outcome_json FROM referee_predictions p "
            "JOIN referee_outcomes o ON o.decision_id=p.decision_id WHERE p.company_id=? AND p.decision_type=? "
            "AND p.world_json IS NOT NULL ORDER BY p.rowid", (self.company_id, decision_type)).fetchall()
        wanted = set(decision_ids) if decision_ids is not None else None
        below = {q: 0 for q, _ in quantiles}
        n = inside = 0
        for r in rows:
            if t is None or (wanted is not None and r["decision_id"] not in wanted):
                continue
            out = Outcome.model_validate_json(r["outcome_json"])
            if out.external_shocks and not include_shocked:
                continue
            actual = out.values.get(t.outcome_key)
            pred = Prediction.model_validate_json(r["world_json"]).outcomes
            if actual is None or any(pred.get(k) is None for _, k in quantiles):
                continue
            n += 1
            for q, k in quantiles:
                below[q] += float(actual) <= float(pred[k])
            lo, hi = float(pred[quantiles[0][1]]), float(pred[quantiles[-1][1]])
            inside += lo <= float(actual) <= hi
        return {
            "decision_type": decision_type, "n": n, "source": "world",
            "points": [{"stated": q, "key": k, "observed": _r(below[q] / n) if n else None} for q, k in quantiles],
            "band": {"stated": round(quantiles[-1][0] - quantiles[0][0], 4), "observed": _r(inside / n) if n else None},
        }

    @staticmethod
    def _blank() -> dict:
        return {"n": 0, "shocked": 0, "llm": [], "world": [], "pairs": [], "start": None, "end": None}

    @staticmethod
    def _predicted(raw: str | None, t: Target) -> float | None:
        if raw is None:
            return None
        v = Prediction.model_validate_json(raw).outcomes.get(t.prediction_key)
        return None if v is None else float(v)


def _r(x: float | None) -> float | None:
    return None if x is None else round(x, 4)
