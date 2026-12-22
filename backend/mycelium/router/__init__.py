"""Router v0: per decision type, act on the LLM or on the World Engine, decided by the Referee's scoreboard.

Rules (contracts/router.py RouterParams):
- no sim for the type -> LLM_ONLY
- fewer than promote_min_samples scored pairs -> SHADOW (LLM acts, world logged)
- world win rate >= promote_min_win_rate -> WORLD_PRIMARY; once promoted it stays until the rate drops below
  demote_win_rate (hysteresis, so a noisy week does not flip it back and forth)
- exploration: on a small reversible decision (caller says safe_to_explore) the router sometimes picks the
  non-default side, so the loser keeps getting scored. Deterministic per decision key, so replays agree.
The mode per type is persisted in kv, which makes the hysteresis survive restarts.
"""
from __future__ import annotations

import hashlib

from ..contracts import Prediction, PredictionSource, RouteDecision, RouteMode, RouterParams, Scoreboard

KV_KEY = "router_modes"


class ScoreboardRouter:
    def __init__(self, params: RouterParams | None = None, *, kv=None, company_id: str | None = None):
        self.params = params or RouterParams()
        self.kv, self.company_id = kv, company_id
        self._modes: dict[str, str] = dict(kv.get(company_id, KV_KEY, {}) or {}) if kv else {}

    def mode_of(self, decision_type: str) -> RouteMode:
        return RouteMode(self._modes.get(decision_type, RouteMode.SHADOW))

    def _set_mode(self, decision_type: str, mode: RouteMode) -> None:
        if self._modes.get(decision_type) != mode.value:
            self._modes[decision_type] = mode.value
            if self.kv:
                self.kv.set(self.company_id, KV_KEY, self._modes)

    def route(self, decision_type: str, llm_pred: Prediction | None, sim_pred: Prediction | None,
              scoreboard: Scoreboard, *, safe_to_explore: bool = False, key: str = "") -> RouteDecision:
        p = self.params
        if sim_pred is None:
            return RouteDecision(decision_type=decision_type, selected=PredictionSource.LLM, mode=RouteMode.LLM_ONLY,
                                 rationale="no World Engine model for this decision type yet")
        if llm_pred is None:
            return RouteDecision(decision_type=decision_type, selected=PredictionSource.WORLD,
                                 mode=RouteMode.WORLD_PRIMARY, rationale="no LLM prediction available")
        # the incumbent is only an LLM once a real one is wired: the seasonal-naive stand-in is named as what it is
        stub = any(a.startswith("STUB BASELINE") for a in llm_pred.assumptions)
        who = "Baseline (stub)" if stub else "LLM"
        row = scoreboard.row(decision_type)
        n = row.sample_count if row else 0  # the referee already leaves shocked samples out of sample_count
        rate = row.world_win_rate if row else None
        prev = self.mode_of(decision_type)
        if n < p.promote_min_samples or rate is None:
            mode = RouteMode.SHADOW
            why = f"only {n} scored pairs (< {p.promote_min_samples}): {who} acts, World Engine shadows"
        elif prev == RouteMode.WORLD_PRIMARY and rate >= p.demote_win_rate:
            mode = RouteMode.WORLD_PRIMARY
            why = (f"World wins {rate:.0%} of {n} pairs; stays primary until it drops below "
                   f"{p.demote_win_rate:.0%} (hysteresis)")
        elif rate >= p.promote_min_win_rate:
            mode = RouteMode.WORLD_PRIMARY
            why = f"World wins {rate:.0%} of {n} pairs (>= {p.promote_min_win_rate:.0%}): promoted"
        else:
            mode = RouteMode.SHADOW
            why = (f"World wins {rate:.0%} of {n} pairs (< {p.promote_min_win_rate:.0%} needed): "
                   f"{who} keeps acting, World keeps shadowing")
        self._set_mode(decision_type, mode)
        selected = PredictionSource.WORLD if mode == RouteMode.WORLD_PRIMARY else PredictionSource.LLM
        explored = False
        if safe_to_explore and key:
            u = int(hashlib.sha1(f"{decision_type}:{key}".encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
            if u < p.explore_rate:
                selected = PredictionSource.LLM if selected == PredictionSource.WORLD else PredictionSource.WORLD
                explored = True
                why += f"; EXPLORING the other side on this small reversible decision (rate {p.explore_rate:.0%})"
        return RouteDecision(decision_type=decision_type, selected=selected, mode=mode, explored=explored,
                             rationale=why)
