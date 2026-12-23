"""Glue between fission and the org: propose (EvolutionRecord), apply on approval, read back."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

from ..contracts.common import new_id
from ..contracts.evolution import (Axis, EvolutionKind, EvolutionRecord, EvolutionStatus, MetricSnapshot,
                                   RuleCheck)
from ..contracts.events import EventType
from . import engine, fission_enabled
from .models import FissionPlan, FissionReport

KV_PLANS = "fission_plans"  # record id -> plan
KV_REPORTS = "fission_reports"  # record id -> report (preview at propose time, executed report after apply)
EVIDENCE_CAP = 25


def out_dir_for(org, record_id: str) -> Path:
    base = os.environ.get("MYCELIUM_FISSION_DIR")
    if base:
        return Path(base) / record_id
    if org.db.path == ":memory:":
        return Path(tempfile.mkdtemp(prefix="fission_")) / record_id
    return Path(org.db.path).parent / "fission" / record_id


def preview(org, plan: FissionPlan) -> FissionReport:
    return engine.preview(plan, org.db, org.config)


def _evidence(rep: FissionReport) -> list[str]:
    ids = [p.item_id for p in rep.placements if p.action.value in ("PRIVATE", "REDACT") or "blocked" in (p.a, p.b)]
    return ids[:EVIDENCE_CAP]


def propose(org, plan: FissionPlan) -> EvolutionRecord:
    from ..evolution import OrgEvolution

    rep = engine.preview(plan, org.db, org.config)
    if not rep.ok:
        raise ValueError("fission plan is not clean: " + "; ".join(rep.errors[:3]))
    now = org.clock.now()
    accounted = sum(sum(s.values()) for s in rep.per_side.values()) / 2
    orch = org.cell_by_kind("orchestrator")
    rid = new_id("evo")
    reason = (f"Split {plan.company_id} into {plan.side_a.name} and {plan.side_b.name}: {rep.total_items} memory items, "
              + ", ".join(f"{n} {a}" for a, n in rep.counts.items() if n) + f"; {rep.defaulted_private} defaulted to PRIVATE, "
              f"{len(rep.redactions)} redacted, {len(rep.blocked)} blocked by residency. Nothing is written until the owner approves.")
    rec = EvolutionRecord(
        id=rid, company_id=org.config.id, kind=EvolutionKind.ORG_FISSION, axis=Axis.DIFFERENTIATION,
        rule_id="fission.v0", status=EvolutionStatus.PROPOSED,
        subject_cell_ids=[orch.id] if orch else [], reason=reason,
        checks=[RuleCheck(name="items_accounted", value=accounted, threshold=rep.total_items,
                          passed=accounted == rep.total_items),
                RuleCheck(name="residency_violations", value=0, threshold=0, passed=True)],
        evidence_memory_ids=_evidence(rep),
        metrics_before=MetricSnapshot(window_start=now, window_end=now, cells={}, active_cells=sum(
            c.status.value == "active" for c in org.cells.values())),
        requires_owner=True, created_at=now)
    plans = org.kv.get(org.config.id, KV_PLANS, {})
    reps = org.kv.get(org.config.id, KV_REPORTS, {})
    plans[rid], reps[rid] = plan.model_dump(mode="json"), rep.model_dump(mode="json")
    org.kv.set(org.config.id, KV_PLANS, plans)
    org.kv.set(org.config.id, KV_REPORTS, reps)
    OrgEvolution(org)._save(rec)
    org.emit(EventType.EVOLUTION_PROPOSED, rec.subject_cell_ids[0] if rec.subject_cell_ids else None,
             rec.model_dump(mode="json"))
    return rec


def load(org, record_id: str) -> tuple[FissionPlan, FissionReport]:
    plans = org.kv.get(org.config.id, KV_PLANS, {})
    reps = org.kv.get(org.config.id, KV_REPORTS, {})
    if record_id not in plans:
        raise KeyError(record_id)
    return FissionPlan.model_validate(plans[record_id]), FissionReport.model_validate(reps[record_id])


def apply(org, rec: EvolutionRecord) -> EvolutionRecord:
    """Called by OrgEvolution.apply for kind org.fission, after owner approval."""
    from ..evolution import OrgEvolution

    if not fission_enabled():
        raise ValueError("fission is disabled (MYCELIUM_FISSION != 1)")
    if rec.approved_by != "owner":
        raise ValueError("org.fission needs the owner's approval")
    plan, proposed = load(org, rec.id)
    fresh = engine.preview(plan, org.db, org.config, fission_id=rec.id)
    if fresh.plan_digest != proposed.plan_digest:
        raise ValueError("memory changed since this was proposed; propose again")
    report = engine.execute(plan, org.db, org.config, out_dir_for(org, rec.id), fission_id=rec.id, approved_by="owner")
    reps = org.kv.get(org.config.id, KV_REPORTS, {})
    reps[rec.id] = report.model_dump(mode="json")
    org.kv.set(org.config.id, KV_REPORTS, reps)
    return OrgEvolution(org)._save(rec.model_copy(update={"status": EvolutionStatus.APPLIED,
                                                          "applied_at": org.clock.now()}))
