"""Referee: independent scorer (pre-registered predictions, honest scoreboard) + the LLM stub baseline + backtest."""

from .baseline import NaiveBaseline
from .sqlite_referee import (DisallowedOutcomeSource, PreRegistrationError, RefereeError, SqliteReferee)
from .targets import TARGETS, Target

__all__ = ["NaiveBaseline", "SqliteReferee", "RefereeError", "PreRegistrationError", "DisallowedOutcomeSource",
           "TARGETS", "Target"]
