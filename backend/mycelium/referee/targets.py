"""What the Referee scores per decision type: which predicted key is compared with which actual key.

The error metric is the absolute error |predicted - actual| on ONE declared numeric target per decision
type. To score a new decision type, add a line to ``TARGETS`` (nothing else in the Referee changes).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Target:
    prediction_key: str  # key in Prediction.outcomes
    outcome_key: str  # key in Outcome.values
    unit: str = ""


TARGETS: dict[str, Target] = {
    # World Engine's median demand vs the portions actually sold/demanded that day
    "prep.quantity": Target("portions_p50", "portions", "portions"),
    # price.change (later): predicted demand at the new price vs the actual demand, e.g.
    #   "price.change": Target("demand_units", "demand_units", "units"),
}
