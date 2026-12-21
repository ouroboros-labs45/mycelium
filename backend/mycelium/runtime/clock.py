"""Sim clock persisted in the KV store so a restart resumes at the same sim time."""

from __future__ import annotations

from datetime import datetime, timedelta

from ..contracts.common import Clock


class SimClock(Clock):
    def __init__(self, kv, company_id: str, start: datetime):
        self.kv, self.company_id = kv, company_id
        saved = kv.get(company_id, "sim_clock")
        self._now = datetime.fromisoformat(saved) if saved else start
        if not saved:
            self._save()

    def _save(self) -> None:
        self.kv.set(self.company_id, "sim_clock", self._now.isoformat())

    def now(self) -> datetime:
        return self._now

    def set(self, when: datetime) -> None:
        self._now = when
        self._save()

    def advance(self, **delta) -> datetime:
        self.set(self._now + timedelta(**delta))
        return self._now
