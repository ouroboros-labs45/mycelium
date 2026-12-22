"""Evolution engine v1: window metrics -> rules (split.v1) -> EvolutionRecords -> org changes.

See docs/interfaces-v0.md §8. Records and window snapshots persist in the KV store, so the org graph
and its reasons survive a restart, and every change carries the evidence that triggered it.
"""

from .engine import OrgEvolution
from .metrics import compute_snapshot
from .rules import split_v1

__all__ = ["OrgEvolution", "compute_snapshot", "split_v1"]
