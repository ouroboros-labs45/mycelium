"""Evolution rules v1 (docs/interfaces-v0.md §8). Each rule is a pure function returning a PROPOSED
EvolutionRecord (with every threshold it checked) or None. v0 implements split.v1; merge/retire,
delegate and reclaim follow the same shape.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime

from ..contracts.cell import Cell, CellRole
from ..contracts.common import new_id
from ..contracts.config import EvolutionParams
from ..contracts.decision import ApprovalStatus, DecisionRecord
from ..contracts.evolution import (Axis, EvolutionKind, EvolutionRecord, EvolutionStatus, MetricSnapshot,
                                   RuleCheck)
from .metrics import cluster_of, override_rate

# ASSUMED economics for the gain/cost check (labelled in the record's reason; tune per company later).
OWNER_MINUTES_PER_OVERRIDE = 6.0  # owner reads the draft, rejects it, re-negotiates by phone
OWNER_INR_PER_MINUTE = 8.0  # ~INR 480/hour of a small-business owner's time
CELL_OVERHEAD_INR_PER_DAY = 15.0  # orchestration + memory reads for one more cell (est.)
SPECIALIST_TOKEN_OVERHEAD = 0.25  # two narrower prompts cost ~25% more tokens than one broad one
QUALITY_DROP_MIN = 0.15  # worst-cluster override rate must rise >= 15 pts vs the previous window
MAX_EVIDENCE_DECISIONS = 12


def _shares(clusters: dict[str, int]) -> list[tuple[str, float]]:
    total = sum(clusters.values()) or 1
    return sorted(((k, v / total) for k, v in clusters.items()), key=lambda x: -x[1])


def _by_cluster(decs: list[DecisionRecord]) -> dict[str, list[DecisionRecord]]:
    out: dict[str, list[DecisionRecord]] = defaultdict(list)
    for d in decs:
        out[cluster_of(d)].append(d)
    return out


def split_v1(*, cell: Cell, params: EvolutionParams, snap: MetricSnapshot, prev: MetricSnapshot | None,
             decs: list[DecisionRecord], prev_decs: list[DecisionRecord], history: list[EvolutionRecord],
             company_id: str, now: datetime, inr_per_usd: float,
             reject_reasons: dict[str, str] | None = None) -> EvolutionRecord | None:
    """SPLIT a worker into its top-2 task clusters when the work clearly pulls two ways AND quality or
    budget says one generalist is no longer enough AND it pays for itself."""
    m = snap.cells.get(cell.id)
    if m is None or m.tasks == 0 or cell.status != "active" or cell.role not in (CellRole.WORKER, CellRole.DEPT_HEAD):
        return None
    shares = _shares(m.task_clusters)
    if len(shares) < 2:
        return None
    (c1, s1), (c2, s2) = shares[0], shares[1]
    checks = [RuleCheck(name="tasks_in_window", value=m.tasks, threshold=params.split_min_tasks,
                        passed=m.tasks >= params.split_min_tasks),
              RuleCheck(name="top2_min_cluster_share", value=round(s2, 3), threshold=params.split_min_cluster_share,
                        passed=s2 >= params.split_min_cluster_share)]

    # sustained: the same two clusters were both big enough in the previous window(s)
    pm = prev.cells.get(cell.id) if prev else None
    if params.split_sustain_windows > 1:
        prev_sh = dict(_shares(pm.task_clusters)) if pm else {}
        sustained = min(prev_sh.get(c1, 0.0), prev_sh.get(c2, 0.0))
        checks.append(RuleCheck(name="sustained_prev_window_share", value=round(sustained, 3),
                                threshold=params.split_min_cluster_share,
                                passed=sustained >= params.split_min_cluster_share))

    # quality degrading (override rate up in the worst cluster) OR over token budget
    cur, old = _by_cluster(decs), _by_cluster(prev_decs)
    worst, drop, worst_rate = None, 0.0, 0.0
    for c in (c1, c2):
        r_now, r_old = override_rate(cur.get(c, [])), override_rate(old.get(c, []))
        if r_now is not None and (r_now - (r_old or 0.0)) >= drop:
            worst, drop, worst_rate = c, r_now - (r_old or 0.0), r_now
    days = max((snap.window_end - snap.window_start).total_seconds() / 86400, 1e-9)
    over_budget = m.tokens / days > cell.token_budget_daily
    checks.append(RuleCheck(name="quality_drop_worst_cluster", value=round(drop, 3), threshold=QUALITY_DROP_MIN,
                            passed=drop >= QUALITY_DROP_MIN or over_budget))

    # gain / cost in INR per day
    overrides = [d for d in cur.get(worst, []) if d.approval_status == ApprovalStatus.REJECTED] if worst else []
    gain = len(overrides) / days * OWNER_MINUTES_PER_OVERRIDE * OWNER_INR_PER_MINUTE
    cost = 2 * CELL_OVERHEAD_INR_PER_DAY + m.cost_usd / days * SPECIALIST_TOKEN_OVERHEAD * inr_per_usd
    ratio = gain / cost if cost else 0.0
    checks.append(RuleCheck(name="gain_per_cost", value=round(ratio, 2), threshold=params.split_min_gain_per_cost,
                            passed=ratio >= params.split_min_gain_per_cost))

    # worker cap: the parent stays (as dept head) and two children are added
    checks.append(RuleCheck(name="active_cells_after", value=snap.active_cells + 2, threshold=params.max_cells,
                            passed=snap.active_cells + 2 <= params.max_cells))

    # cooldown: no restructure touching this cell in the last N windows
    last = max((h.applied_at or h.created_at for h in history if cell.id in h.subject_cell_ids + h.result_cell_ids
                and h.status == EvolutionStatus.APPLIED), default=None)
    windows_since = ((now - last).total_seconds() / 86400 / params.window_days) if last else 99.0
    checks.append(RuleCheck(name="windows_since_last_restructure", value=round(windows_since, 1),
                            threshold=params.cooldown_windows, passed=windows_since >= params.cooldown_windows))

    if not all(c.passed for c in checks):
        return None

    requires_owner = cell.role == CellRole.DEPT_HEAD and "dept_head.split" in params.owner_approval_for
    sample = overrides[:MAX_EVIDENCE_DECISIONS]
    ev_mem = list(dict.fromkeys(mid for d in sample for mid in d.evidence_memory_ids[:2]))[:20]
    reasons = [(reject_reasons or {}).get(d.id) for d in sample]
    reasons = [r for r in reasons if r]
    reason = (
        f"{cell.name} handled {m.tasks} tasks this week, split between '{c1}' ({s1:.0%}) and '{c2}' ({s2:.0%}), "
        f"for {params.split_sustain_windows} weeks running. In '{worst}' the owner overrode "
        f"{worst_rate:.0%} of its proposals (up {drop * 100:.0f} pts on last week)"
        + (f", e.g. \"{reasons[0]}\"" if reasons else "")
        + f". One generalist is no longer enough, so it splits into '{c1}' and '{c2}' specialists that start at "
        f"SUGGEST and earn autonomy back. Estimated gain ~INR {gain:,.0f}/day of owner time vs ~INR {cost:,.0f}/day "
        f"added cost (ratio {ratio:.1f}; assumed INR {OWNER_INR_PER_MINUTE:.0f}/min owner time, "
        f"{OWNER_MINUTES_PER_OVERRIDE:.0f} min/override, INR {CELL_OVERHEAD_INR_PER_DAY:.0f}/day per cell)."
    )
    return EvolutionRecord(
        id=new_id("evo"), company_id=company_id, kind=EvolutionKind.SPLIT, axis=Axis.DIFFERENTIATION,
        rule_id="split.v1", subject_cell_ids=[cell.id], reason=reason, checks=checks,
        evidence_memory_ids=ev_mem, evidence_decision_ids=[d.id for d in sample], metrics_before=snap,
        est_reward_gain=round(gain, 2), est_added_cost_usd_per_day=round(cost / inr_per_usd, 4),
        requires_owner=requires_owner, created_at=now)


# ---- federate.v1 (axis 2: control moves to where the data must live) -------------------------------------
FEDERATE_MIN_DENIALS = 2  # residency denials in one window before the organism asks to grow a local cell
LOCAL_CELL_INR_PER_DAY = 15.0  # same assumed overhead as any extra cell


def federate_v1(*, partition_id: str, partition_residency: str, denied: list[DecisionRecord],
                cells: dict[str, Cell], params: EvolutionParams, snap: MetricSnapshot,
                history: list[EvolutionRecord], company_id: str, now: datetime,
                inr_per_usd: float) -> EvolutionRecord | None:
    """A branch whose data residency differs from the cells serving it keeps getting its decisions DENIED by
    PolicyGuard. Propose a local cell in that branch's partition that takes over control of those capabilities
    for that branch (docs/interfaces-v0.md §8 FEDERATE). Always owner-gated."""
    if any(h.kind == EvolutionKind.FEDERATE and h.status in (EvolutionStatus.PROPOSED, EvolutionStatus.APPLIED)
           and f"[{partition_id}]" in h.reason for h in history):
        return None
    by_cell: dict[str, list[DecisionRecord]] = defaultdict(list)
    for d in denied:
        by_cell[d.cell_id].append(d)
    subjects = [cid for cid in by_cell if cid in cells]
    n_new = len(subjects)
    checks = [
        RuleCheck(name="residency_denials_in_window", value=len(denied), threshold=FEDERATE_MIN_DENIALS,
                  passed=len(denied) >= FEDERATE_MIN_DENIALS),
        RuleCheck(name="active_cells_after", value=snap.active_cells + n_new, threshold=params.max_cells,
                  passed=snap.active_cells + n_new <= params.max_cells),
    ]
    if not subjects or not all(c.passed for c in checks):
        return None
    from ..contracts.evolution import ControlChange
    from ..contracts.cell import Autonomy
    changes = []
    for cid in subjects:
        caps = sorted({d.proposed_action.capability for d in by_cell[cid]})
        for cap in caps:
            lvl = cells[cid].dial(cap)
            changes.append(ControlChange(capability=f"{cap}@{partition_id}", from_level=lvl,
                                         to_level=Autonomy.SUGGEST, from_cell_id=cid, to_cell_id=None))
    names = ", ".join(cells[c].name for c in subjects)
    sample = denied[:MAX_EVIDENCE_DECISIONS]
    cost = LOCAL_CELL_INR_PER_DAY * n_new
    reason = (
        f"[{partition_id}] {len(denied)} decisions for this branch were blocked by PolicyGuard this week "
        f"because {names} live in another data-residency zone and {partition_residency} data must stay in "
        f"{partition_residency}. Instead of moving the data, the organism grows a local cell inside "
        f"{partition_id} ({partition_residency}) and moves control of "
        f"{', '.join(sorted({c.capability.split('@')[0] for c in changes}))} for this branch to it. "
        f"The local cell starts at SUGGEST; only allow-listed aggregates flow back to global. "
        f"Added cost ~INR {cost:,.0f}/day (assumed). Owner approval required."
    )
    return EvolutionRecord(
        id=new_id("evo"), company_id=company_id, kind=EvolutionKind.FEDERATE, axis=Axis.CONTROL,
        rule_id="federate.v1", subject_cell_ids=subjects, control_changes=changes, reason=reason, checks=checks,
        evidence_memory_ids=list(dict.fromkeys(m for d in sample for m in d.evidence_memory_ids[:2]))[:20],
        evidence_decision_ids=[d.id for d in sample], metrics_before=snap, est_reward_gain=0.0,
        est_added_cost_usd_per_day=round(cost / inr_per_usd, 4), requires_owner=True, created_at=now)


# ---- retire.v1 / hibernate (axis 1: a cell with nothing to do stops costing anything) --------------------
HIBERNATE_OVERHEAD_INR_PER_DAY = CELL_OVERHEAD_INR_PER_DAY  # saved while the cell sleeps (assumed, same as any cell)


def hibernate_v1(*, cell: Cell, seasonal: bool, last_active: datetime | None, params: EvolutionParams,
                 snap: MetricSnapshot, history: list[EvolutionRecord], company_id: str, now: datetime,
                 inr_per_usd: float) -> EvolutionRecord | None:
    """retire.v1 (docs/interfaces-v0.md §8): no tasks for ``retire_idle_windows`` windows.
    Seasonal cell -> HIBERNATE (auto-applied, the owner is notified; it wakes on the first matching task).
    Anything else -> RETIRE proposal that needs the owner.
    A cell that never did any work is left alone (new cells are not 'idle')."""
    if cell.status != "active" or cell.role != CellRole.WORKER or last_active is None:
        return None
    idle = (now - last_active).total_seconds() / 86400 / params.window_days
    idle_windows = int(idle + 1e-9)  # whole windows with nothing
    checks = [RuleCheck(name="idle_windows", value=float(idle_windows), threshold=float(params.retire_idle_windows),
                        passed=idle_windows >= params.retire_idle_windows)]
    last = max((h.applied_at or h.created_at for h in history if cell.id in h.subject_cell_ids + h.result_cell_ids
                and h.status == EvolutionStatus.APPLIED), default=None)
    windows_since = ((now - last).total_seconds() / 86400 / params.window_days) if last else 99.0
    checks.append(RuleCheck(name="windows_since_last_restructure", value=round(windows_since, 1),
                            threshold=params.cooldown_windows, passed=windows_since >= params.cooldown_windows))
    pending = any(h.status == EvolutionStatus.PROPOSED and cell.id in h.subject_cell_ids
                  and h.kind in (EvolutionKind.RETIRE, EvolutionKind.HIBERNATE) for h in history)
    checks.append(RuleCheck(name="no_open_proposal", value=float(pending), threshold=0.0, passed=not pending))
    if not all(c.passed for c in checks):
        return None
    kind = EvolutionKind.HIBERNATE if seasonal else EvolutionKind.RETIRE
    saved = HIBERNATE_OVERHEAD_INR_PER_DAY
    since = last_active.strftime("%d %b")
    reason = (
        f"{cell.name} has had no tasks since {since} ({idle_windows} windows in a row; the rule needs "
        f"{params.retire_idle_windows}). "
        + ("Its work is seasonal, so it goes to sleep instead of being deleted: nothing is lost, it costs nothing "
           "while asleep, and it wakes up automatically on the first matching task of the next season. "
           "Applied automatically; you are being told, not asked."
           if seasonal else
           "Its work is not seasonal, so there is no reason to keep paying for it. Retiring needs your approval.")
        + f" Saves ~INR {saved:,.0f}/day of cell overhead (assumed).")
    return EvolutionRecord(
        id=new_id("evo"), company_id=company_id, kind=kind, axis=Axis.DIFFERENTIATION, rule_id="retire.v1",
        subject_cell_ids=[cell.id], reason=reason, checks=checks, metrics_before=snap,
        est_reward_gain=0.0, est_added_cost_usd_per_day=round(-saved / inr_per_usd, 4),
        requires_owner=not seasonal, created_at=now)
