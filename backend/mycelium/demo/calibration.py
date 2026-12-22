"""Demo wiring for World Engine calibration.

The business's *sales ledger* (what was actually sold per outlet-day) is, in this SYNTHETIC demo, the held-out
ground-truth generator's public `observe`. A real deployment plugs its POS / aggregator sales history in here.
Only this demo module touches groundtruth; world/ never does (tests/test_separation.py).
"""

from __future__ import annotations

from datetime import date

from ..contracts import SimDecision
from ..groundtruth import HeldOutDemandGroundTruth
from ..world import SegmentDemandWorld
from ..world.calibration import Calibration, CalibratedWorld, collect_observations, fit_calibration

KV_KEY = "world_calibration"
TRAIN_START, TRAIN_END = date(2026, 8, 24), date(2026, 12, 1)  # first day with observed weather .. first test day


def _raw(org):
    w = getattr(org, "world", None)
    w = getattr(w, "inner", w) if isinstance(w, CalibratedWorld) else w
    return w if w is not None else SegmentDemandWorld(n_samples=500, seed=7)


def fit_and_install(org, *, train_start: date = TRAIN_START, train_end: date = TRAIN_END) -> Calibration:
    truth = HeldOutDemandGroundTruth()

    def ledger(outlet: str, day: date):
        o = truth.observe(SimDecision(decision_type="prep.quantity", outlet_id=outlet), day)
        return o.values["portions"], bool(o.external_shocks)

    raw = _raw(org)
    cal = fit_calibration(collect_observations(raw, org.config, ledger, train_start, train_end), train_end)
    org.kv.set(org.config.id, KV_KEY, cal.to_dict())
    org.world = CalibratedWorld(raw, cal)
    return cal


def restore(org) -> Calibration | None:
    """Re-install a previously fitted calibration after a restart (no ground truth needed)."""
    d = org.kv.get(org.config.id, KV_KEY, None)
    if not d:
        return None
    cal = Calibration.from_dict(d)
    org.world = CalibratedWorld(_raw(org), cal)
    return cal
