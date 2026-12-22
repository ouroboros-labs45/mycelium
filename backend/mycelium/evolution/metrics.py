"""Per-cell window metrics from the decision ledger (sim time). Pure reads, no side effects."""

from __future__ import annotations

from collections import Counter
from datetime import datetime

from ..contracts.decision import ApprovalStatus, DecisionRecord
from ..contracts.evolution import CellMetrics, MetricSnapshot

DECIDED_OK = {ApprovalStatus.APPROVED, ApprovalStatus.EXECUTED}


def cluster_of(rec: DecisionRecord) -> str:
    """Task cluster label. v1: the cell's own label in params.cluster, else the decision type
    (friend-a sign-off: kind prefix + LLM label)."""
    return str(rec.proposed_action.params.get("cluster") or rec.decision_type)


def window_decisions(ledger, company_id: str, start: datetime, end: datetime, cell_id: str | None = None,
                     limit: int = 5000) -> list[DecisionRecord]:
    return [d for d in ledger.list(company_id, cell_id=cell_id, limit=limit) if start <= d.created_at < end]


def last_active(ledger, company_id: str, cell_id: str, before: datetime, limit: int = 5000) -> datetime | None:
    """Sim time of the cell's most recent decision at or before ``before`` (None: it never did any work)."""
    return max((d.created_at for d in ledger.list(company_id, cell_id=cell_id, limit=limit)
                if d.created_at <= before), default=None)


def override_rate(decs: list[DecisionRecord]) -> float | None:
    decided = [d for d in decs if d.approval_status in DECIDED_OK | {ApprovalStatus.REJECTED}]
    if not decided:
        return None
    return sum(d.approval_status == ApprovalStatus.REJECTED for d in decided) / len(decided)


def cell_metrics(cell_id: str, decs: list[DecisionRecord]) -> CellMetrics:
    decided = [d for d in decs if d.approval_status in DECIDED_OK | {ApprovalStatus.REJECTED}]
    ok = sum(d.approval_status in DECIDED_OK for d in decided)
    return CellMetrics(
        cell_id=cell_id, tasks=len(decs), task_clusters=dict(Counter(cluster_of(d) for d in decs)),
        approval_rate=(ok / len(decided)) if decided else None, override_rate=override_rate(decs),
        incidents=sum(d.approval_status == ApprovalStatus.DENIED for d in decs),
        tokens=sum(d.token_cost for d in decs), cost_usd=round(sum(d.cost_usd for d in decs), 6),
        reward=round(sum(float(d.reward_estimate.get("margin", 0.0)) for d in decs
                         if d.approval_status in DECIDED_OK | {ApprovalStatus.AUTO}), 2))


def compute_snapshot(org, start: datetime, end: datetime) -> MetricSnapshot:
    decs = window_decisions(org.ledger, org.config.id, start, end)
    by_cell: dict[str, list[DecisionRecord]] = {cid: [] for cid in org.cells}
    for d in decs:
        by_cell.setdefault(d.cell_id, []).append(d)
    days = max((end - start).total_seconds() / 86400, 1e-9)
    cells = {cid: cell_metrics(cid, ds) for cid, ds in by_cell.items()}
    return MetricSnapshot(window_start=start, window_end=end, cells=cells,
                          org_tokens_per_day=round(sum(m.tokens for m in cells.values()) / days, 1),
                          active_cells=sum(c.status == "active" for c in org.cells.values()))
