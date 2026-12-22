"""NaiveBaseline: the "LLM" side of the scoreboard while real LLM calls are on hold.

*** THIS IS A STUB. *** It is NOT a language model. It stands in for "what an LLM would guess without local
data": a base volume times a generic day-of-week factor, deliberately ignoring weather, cricket, festivals and
Ramadan (the things only the World Engine's real drivers know about). The Prediction it returns has
source=PredictionSource.LLM (the contract enum has no separate stub value, so the stub is labelled in
`rationale` ("[llm_stub] ...") and `assumptions`, and the UI must show it). When real LLM calls land, replace
this class with one that calls the model; the Referee and backtest do not change.

Being fair to the stub: it may look at the outlet's own past sales (`history`), which a real LLM would only
see if we put them in the prompt. That makes it a stronger rival than "no local data at all", so beating it
means something. With no history it falls back to a generic volume guess.

The day-of-week factors below are generic restaurant knowledge (weekends busier), chosen without looking at
the ground-truth generator's table.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date

from mycelium.contracts.decision import Prediction, PredictionSource

STUB_LABEL = "llm_stub"
DEFAULT_BASE_GUESS = 400.0  # portions/day for an outlet we know nothing about
# Monday=0 .. Sunday=6: generic "weekends are busier" guess
WEEKDAY_FACTOR = (0.95, 0.95, 0.95, 1.00, 1.10, 1.25, 1.20)
MAX_HISTORY_DAYS = 28  # how far back the stub looks


class NaiveBaseline:
    name = STUB_LABEL

    def __init__(self, default_base: float = DEFAULT_BASE_GUESS, weekday_factor: tuple[float, ...] = WEEKDAY_FACTOR):
        self.default_base, self.weekday_factor = default_base, weekday_factor

    def base_volume(self, day: date, history: Mapping[date, float] | None) -> tuple[float, int]:
        """(base portions/day with the day-of-week effect removed, number of history days used)."""
        past = sorted((d, v) for d, v in (history or {}).items() if d < day)[-MAX_HISTORY_DAYS:]
        if not past:
            return self.default_base, 0
        return sum(v / self.weekday_factor[d.weekday()] for d, v in past) / len(past), len(past)

    def predict_prep(self, outlet_id: str, day: date, history: Mapping[date, float] | None = None) -> Prediction:
        """`history`: {day -> portions actually demanded} for this outlet; only days before `day` are used."""
        base, n = self.base_volume(day, history)
        f = self.weekday_factor[day.weekday()]
        p50 = round(base * f, 1)
        basis = (f"mean of the last {n} observed days with the weekday effect removed" if n
                 else f"generic guess {self.default_base:g} (no history)")
        return Prediction(
            source=PredictionSource.LLM,
            outcomes={"portions_p50": p50},
            confidence=0.3,
            horizon_days=1,
            drivers_used=[],
            assumptions=[
                f"STUB BASELINE ({STUB_LABEL}), not a real LLM call: real LLM calls are not wired yet",
                f"Base volume = {basis}; day-of-week factor {f:g} (generic, not fitted)",
                "Ignores weather, cricket, festivals and Ramadan by design",
            ],
            rationale=f"[{STUB_LABEL}] {outlet_id} {day}: base {base:.0f} x weekday factor {f:g} = {p50:g} portions "
                      f"(seasonal-naive stand-in for an LLM without local data)",
        )
