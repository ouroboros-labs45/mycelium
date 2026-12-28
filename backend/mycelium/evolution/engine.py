"""OrgEvolution: runs the rules once per window and applies (or queues for the owner) the changes."""

from __future__ import annotations

from datetime import datetime, timedelta

from ..contracts.cell import Autonomy, CellRole, CellStatus
from ..contracts.evolution import (Axis, ControlChange, EvolutionKind, EvolutionRecord, EvolutionStatus, MetricSnapshot,
                                   RuleCheck)
from ..contracts.decision import ApprovalStatus
from ..contracts.common import new_id
from ..contracts.events import EventType
from .metrics import compute_snapshot, last_active, window_decisions
from .rules import federate_v1, hibernate_v1, split_v1

KV_RECORDS = "evolution_records"
KV_META = "evolution_meta"  # record id -> what revert needs (the parent's original runtime kind/role)


class OrgEvolution:
    def __init__(self, org):
        self.org = org

    # ---- persistence -------------------------------------------------------------------------------
    def records(self) -> list[EvolutionRecord]:
        return [EvolutionRecord.model_validate(r) for r in self.org.kv.get(self.org.config.id, KV_RECORDS, [])]

    def get(self, record_id: str) -> EvolutionRecord:
        for r in self.records():
            if r.id == record_id:
                return r
        raise KeyError(record_id)

    def _save(self, rec: EvolutionRecord) -> EvolutionRecord:
        recs = [r for r in self.records() if r.id != rec.id] + [rec]
        recs.sort(key=lambda r: r.created_at)
        self.org.kv.set(self.org.config.id, KV_RECORDS, [r.model_dump(mode="json") for r in recs])
        return rec

    def _meta(self) -> dict:
        return self.org.kv.get(self.org.config.id, KV_META, {})

    # ---- one evaluation window -----------------------------------------------------------------------
    def _reject_reasons(self) -> dict[str, str]:
        return {e.payload.get("decision_id") or e.payload.get("id"): e.payload.get("reason", "")
                for e in self.org.bus.replay(self.org.config.id) if e.type == EventType.DECISION_REJECTED}

    def evaluate(self, end: datetime | None = None, trace: dict | None = None) -> list[EvolutionRecord]:
        """Run every rule over the window ending at ``end`` (default: sim now). Pure: returns PROPOSED records."""
        org, p = self.org, self.org.config.evolution
        end = end or org.clock.now()
        start, prev_start = end - timedelta(days=p.window_days), end - timedelta(days=2 * p.window_days)
        snap, prev = compute_snapshot(org, start, end), compute_snapshot(org, prev_start, start)
        history, reasons, out = self.records(), self._reject_reasons(), []

        def pending() -> int:  # active cells that proposals earlier in this run would add (worker cap)
            return sum(2 if r.kind == EvolutionKind.SPLIT else len(r.subject_cell_ids)
                       for r in out if r.kind in (EvolutionKind.SPLIT, EvolutionKind.FEDERATE))

        for cid, cell in list(org.cells.items()):
            if not org.runtimes[cid].task_prefixes:
                continue  # orchestrator / dept heads do no routed work of their own
            rec = None if not getattr(org.runtimes[cid], "splittable", False) else split_v1(cell=cell, params=p, snap=snap, prev=prev,
                           decs=window_decisions(org.ledger, org.config.id, start, end, cid),
                           prev_decs=window_decisions(org.ledger, org.config.id, prev_start, start, cid),
                           history=history, company_id=org.config.id, now=end, inr_per_usd=org.config.inr_per_usd,
                           reject_reasons=reasons, pending_cells=pending(),
                           trace=None if trace is None else trace.setdefault(cid, {}))
            if rec:
                out.append(rec)
            rec = hibernate_v1(cell=cell, seasonal=bool(getattr(org.runtimes[cid], "seasonal", False)),
                               last_active=last_active(org.ledger, org.config.id, cid, end), params=p, snap=snap,
                               history=history + out, company_id=org.config.id, now=end,
                               inr_per_usd=org.config.inr_per_usd)
            if rec:
                out.append(rec)
        # federate.v1: residency denials grouped by the branch they were for
        denied: dict[str, list] = {}
        for d in window_decisions(org.ledger, org.config.id, start, end):
            if d.approval_status == ApprovalStatus.DENIED and d.policy and any(
                    r.startswith("residency:") for r in d.policy.reasons):
                denied.setdefault(d.proposed_action.target_partition or d.partition_id, []).append(d)
        for pid, ds in denied.items():
            rec = federate_v1(partition_id=pid, partition_residency=org.config.partition(pid).residency.value,
                              denied=ds, cells=org.cells, params=p, snap=snap, history=history + out,
                              company_id=org.config.id, now=end, inr_per_usd=org.config.inr_per_usd,
                              pending_cells=pending())
            if rec:
                out.append(rec)
        return out

    async def run_window(self, end: datetime | None = None) -> list[EvolutionRecord]:
        """Evaluate, then apply rule-approved changes and queue owner-gated ones. Also back-fills
        ``metrics_after`` on changes applied one window ago (did it pay off?)."""
        org, p = self.org, self.org.config.evolution
        end = end or org.clock.now()
        start = end - timedelta(days=p.window_days)
        for r in self.records():
            if r.status == EvolutionStatus.APPLIED and r.metrics_after is None and r.applied_at and r.applied_at <= start:
                self._save(r.model_copy(update={"metrics_after": compute_snapshot(org, start, end)}))
        out = []
        for rec in self.evaluate(end):
            if rec.requires_owner:
                self._save(rec)
                org.emit(EventType.EVOLUTION_PROPOSED, rec.subject_cell_ids[0], rec.model_dump(mode="json"))
                out.append(rec)
            else:
                out.append(await self.apply(rec.model_copy(update={"approved_by": "rule"})))
        return out

    # ---- mutations -----------------------------------------------------------------------------------
    async def approve(self, record_id: str, *, by: str = "owner") -> EvolutionRecord:
        rec = self.get(record_id)
        if rec.status != EvolutionStatus.PROPOSED:
            raise ValueError(f"{record_id} is {rec.status.value}, not proposed")
        stale = self._stale_reason(rec)
        if stale:  # the org moved on since the rule fired: don't apply a change to cells that no longer qualify
            self.reject(record_id, by="system", reason=f"stale: {stale}")
            raise ValueError(f"{record_id} is stale ({stale}); marked rejected")
        return await self.apply(rec.model_copy(update={"approved_by": by}))

    def _stale_reason(self, rec: EvolutionRecord) -> str | None:
        for cid in rec.subject_cell_ids:
            cell = self.org.cells.get(cid)
            if cell is None:
                return f"cell {cid} no longer exists"
            if cell.status != CellStatus.ACTIVE:
                return f"cell {cid} is {cell.status.value}"
            if rec.kind == EvolutionKind.RETIRE:  # proposed for being idle: has it worked since?
                worked = last_active(self.org.ledger, self.org.config.id, cid, self.org.clock.now())
                if worked and worked >= rec.created_at:  # the sim clock may not have moved since
                    return f"cell {cid} has had new work since this was proposed"
        return None

    def reject(self, record_id: str, *, by: str = "owner", reason: str = "") -> EvolutionRecord:
        """Owner says no (or the system finds it stale). Logged; see rules.py for when it may be asked again."""
        rec = self.get(record_id)
        if rec.status != EvolutionStatus.PROPOSED:
            raise ValueError(f"{record_id} is {rec.status.value}, not proposed")
        rec = self._save(rec.model_copy(update={"status": EvolutionStatus.REJECTED, "approved_by": by,
                                                "reason": f"{rec.reason} [rejected by {by}: {reason or 'no reason'}]"}))
        self.org.emit(EventType.EVOLUTION_PROPOSED, rec.subject_cell_ids[0] if rec.subject_cell_ids else None,
                      {**rec.model_dump(mode="json"), "rejected": True})
        return rec

    async def apply(self, rec: EvolutionRecord) -> EvolutionRecord:
        if rec.kind == EvolutionKind.ORG_FISSION:  # v0.2, behind MYCELIUM_FISSION=1; owner-gated (docs/fission.md)
            from ..fission import service
            return service.apply(self.org, rec)
        if rec.kind == EvolutionKind.FEDERATE:
            return self._apply_federate(rec)
        if rec.kind in (EvolutionKind.HIBERNATE, EvolutionKind.RETIRE):
            return self._apply_sleep(rec)
        if rec.kind != EvolutionKind.SPLIT:
            raise NotImplementedError(rec.kind)
        org = self.org
        parent = org.cells[rec.subject_cell_ids[0]]
        kind = org.runtimes[parent.id].kind
        m = rec.metrics_before.cells[parent.id]
        top2 = [c for c, _ in sorted(m.task_clusters.items(), key=lambda x: -x[1])[:2]]
        children = []
        for cluster in top2:
            child = org.spawn_cell(kind, name=f"{parent.name} · {cluster}", role=CellRole.WORKER,
                                   partition_id=parent.partition_id, parent_id=parent.id, model=parent.model,
                                   capabilities=[f"{cap}.{cluster}" for cap in parent.capabilities])
            # children always start at SUGGEST (spec §8), whatever the seed defaults say for the base capability
            child = org.update_cell(child.id, autonomy={c: Autonomy.SUGGEST for c in child.capabilities})
            children.append(child.id)
        meta = self._meta()
        meta[rec.id] = {"parent_kind": kind, "parent_role": parent.role.value}
        org.kv.set(org.config.id, KV_META, meta)
        org.update_cell(parent.id, kind="dept_head", role=CellRole.DEPT_HEAD)
        rec = rec.model_copy(update={"status": EvolutionStatus.APPLIED, "result_cell_ids": children,
                                     "applied_at": org.clock.now()})
        self._save(rec)
        org.emit(EventType.CELL_SPLIT, parent.id, rec.model_dump(mode="json"), parent.partition_id)
        return rec

    def _apply_sleep(self, rec: EvolutionRecord) -> EvolutionRecord:
        """HIBERNATE (seasonal, auto) or RETIRE (owner-approved): the cell stops being routed to. Hibernation is
        lossless: the cell, its dials and its memories stay and WAKE brings it back."""
        org = self.org
        hib = rec.kind == EvolutionKind.HIBERNATE
        cid = rec.subject_cell_ids[0]
        org.update_cell(cid, status=CellStatus.HIBERNATING if hib else CellStatus.RETIRED)
        rec = rec.model_copy(update={"status": EvolutionStatus.APPLIED, "applied_at": org.clock.now()})
        self._save(rec)
        # owner notification: the event carries the full record (reason, checks)
        org.emit(EventType.CELL_HIBERNATED if hib else EventType.CELL_RETIRED, cid, rec.model_dump(mode="json"),
                 org.cells[cid].partition_id)
        return rec

    def wake(self, cell_id: str, task_kind: str) -> EvolutionRecord:
        """A hibernating cell gets the first matching task of a new season: back to ACTIVE. Logged as a WAKE
        record that points at the HIBERNATE it undoes."""
        org = self.org
        org.update_cell(cell_id, status=CellStatus.ACTIVE)
        now = org.clock.now()
        snap = MetricSnapshot(window_start=now, window_end=now, cells={}, active_cells=sum(
            c.status == CellStatus.ACTIVE for c in org.cells.values()))
        old = next((r for r in reversed(self.records()) if r.kind == EvolutionKind.HIBERNATE
                    and r.status == EvolutionStatus.APPLIED and cell_id in r.subject_cell_ids), None)
        name = org.cells[cell_id].name
        rec = EvolutionRecord(
            id=new_id("evo"), company_id=org.config.id, kind=EvolutionKind.WAKE, axis=Axis.DIFFERENTIATION,
            rule_id="wake.v1", status=EvolutionStatus.APPLIED, subject_cell_ids=[cell_id],
            reason=(f"{name} was asleep and a new '{task_kind}' task arrived, so it woke up to take it. "
                    f"Its memory and settings were kept while it slept."),
            metrics_before=snap, approved_by="rule", reverts_id=old.id if old else None, created_at=now, applied_at=now)
        if old:
            self._save(old.model_copy(update={"status": EvolutionStatus.REVERTED}))
        self._save(rec)
        org.emit(EventType.CELL_WOKEN, cell_id,
                 {"kind": "wake", "evolution": rec.model_dump(mode="json")}, org.cells[cell_id].partition_id)
        return rec

    def grow(self, cell_id: str, task, *, helpers_before: int, still_dormant: int) -> EvolutionRecord:
        """grow.v1: the first task of a kind nobody handles starts the helper that does that job (it was only in the
        profile). Applied by rule, stored with the task that caused it. The helper types are predefined; the engine
        decides *when* one is needed, not what kinds exist."""
        org, now = self.org, self.org.clock.now()
        cell = org.cells[cell_id]
        after = sum(c.status == CellStatus.ACTIVE for c in org.cells.values())
        memories = [v for k, v in (task.payload or {}).items() if k.endswith("memory_id") and isinstance(v, str)]
        memories += [m for k, v in (task.payload or {}).items() if k.endswith("memory_ids") and isinstance(v, list) for m in v]
        rec = EvolutionRecord(
            id=new_id("evo"), company_id=org.config.id, kind=EvolutionKind.GROW, axis=Axis.DIFFERENTIATION, rule_id="grow.v1",
            status=EvolutionStatus.APPLIED, subject_cell_ids=[cell_id], result_cell_ids=[cell_id],
            reason=(f"A '{task.kind}' task arrived and no helper on the team does that kind of work, so {cell.name} was started. "
                    f"The team went from {helpers_before} to {after} active helper(s); {still_dormant} helper type(s) are still not needed."),
            checks=[RuleCheck(name="active_helpers_for_this_task", value=0, threshold=1, passed=True)],
            evidence_memory_ids=memories[:8], metrics_before=MetricSnapshot(window_start=now, window_end=now, cells={}, active_cells=helpers_before),
            metrics_after=MetricSnapshot(window_start=now, window_end=now, cells={}, active_cells=after),
            approved_by="rule", created_at=now, applied_at=now, trigger_task_id=task.id, trigger_task_kind=task.kind)
        self._save(rec)
        org.emit(EventType.CELL_GROWN, cell_id, {"kind": "grow", "evolution": rec.model_dump(mode="json")}, cell.partition_id)
        return rec

    def link_decisions(self, record_id: str, decision_ids: list[str]) -> None:
        self._save(self.get(record_id).model_copy(update={"evidence_decision_ids": decision_ids[:20]}))

    def _apply_federate(self, rec: EvolutionRecord) -> EvolutionRecord:
        """Grow one local clone per subject cell inside the branch partition; control of the branch's
        capabilities moves to it (routing prefers a cell whose residency matches the task's branch)."""
        org = self.org
        pid = rec.control_changes[0].capability.split("@", 1)[1]
        label = pid.split(":", 1)[-1]
        orch = org.cell_by_kind("orchestrator")
        made: dict[str, str] = {}
        for cid in rec.subject_cell_ids:
            src = org.cells[cid]
            # dials come from the record, never seed defaults: moved capabilities at their to_level, the rest of
            # the clone's job (same runtime, same branch) starts at SUGGEST until the owner delegates it
            moved = {c.capability.split("@", 1)[0]: c.to_level for c in rec.control_changes if c.from_cell_id == cid}
            caps = list(src.capabilities)
            local = org.spawn_cell(org.runtimes[cid].kind, name=f"{src.name} · {label}", role=src.role,
                                   partition_id=pid, parent_id=orch.id if orch else src.parent_id,
                                   model=src.model, capabilities=caps)
            local = org.update_cell(local.id, autonomy={c: moved.get(c, Autonomy.SUGGEST) for c in caps})
            made[cid] = local.id
        changes = [c.model_copy(update={"to_cell_id": made.get(c.from_cell_id)}) for c in rec.control_changes]
        rec = rec.model_copy(update={"status": EvolutionStatus.APPLIED, "result_cell_ids": list(made.values()),
                                     "control_changes": changes, "applied_at": org.clock.now()})
        self._save(rec)
        org.emit(EventType.CONTROL_CHANGED, rec.result_cell_ids[0],
                 {"kind": "federate", "evolution": rec.model_dump(mode="json")}, pid)
        return rec

    # ---- reclaim.v1: the owner says no twice, the dial steps down -------------------------------------
    RECLAIM_REJECTIONS = 2
    RECLAIM_WINDOW_DAYS = 7
    KV_REJECTIONS = "evolution_rejections"

    def note_rejection(self, rec, reason: str) -> EvolutionRecord | None:
        """Called on every owner rejection. Two owner rejections with a stated reason on the same cell and
        capability inside 7 days step that capability's dial down one level (never below SUGGEST, never up).
        Applied at once by rule: it only makes the organism more careful. The owner can turn the dial back up.
        Splittable cells are skipped: their rejections are split.v1's evidence (specialise first, reclaim later)."""
        org = self.org
        cell = org.cells.get(rec.cell_id)
        if cell is None or not reason.strip():
            return None
        if getattr(org.runtimes.get(rec.cell_id), "splittable", False):
            # fix by specialising before taking control away: split.v1 reads these rejections instead
            return None
        now = org.clock.now()
        key = f"{rec.cell_id}|{rec.capability}"
        book = org.kv.get(org.config.id, self.KV_REJECTIONS, {})
        since = now - timedelta(days=self.RECLAIM_WINDOW_DAYS)
        hist = [h for h in book.get(key, []) if datetime.fromisoformat(h["at"]) >= since]
        hist.append({"decision_id": rec.id, "reason": reason.strip(), "at": now.isoformat()})
        level = cell.dial(rec.capability)
        fire = len(hist) >= self.RECLAIM_REJECTIONS and level > Autonomy.SUGGEST
        book[key] = [] if fire else hist  # hysteresis: a fresh pair of rejections is needed for the next step
        org.kv.set(org.config.id, self.KV_REJECTIONS, book)
        if not fire:
            return None
        to = Autonomy(level - 1)
        reasons = "; ".join(f'"{h["reason"]}"' for h in hist[-self.RECLAIM_REJECTIONS:])
        snap = MetricSnapshot(window_start=since, window_end=now, cells={}, active_cells=sum(
            c.status == CellStatus.ACTIVE for c in org.cells.values()))
        out = EvolutionRecord(
            id=new_id("evo"), company_id=org.config.id, kind=EvolutionKind.RECLAIM, axis=Axis.CONTROL,
            rule_id="reclaim.v1", status=EvolutionStatus.APPLIED, subject_cell_ids=[cell.id],
            control_changes=[ControlChange(capability=rec.capability, from_level=level, to_level=to,
                                           from_cell_id=cell.id, to_cell_id=cell.id)],
            reason=(f"You rejected {cell.name}'s {rec.capability} twice in {self.RECLAIM_WINDOW_DAYS} days "
                    f"({reasons}), so it now needs a step more of your say: {level.name} to {to.name}. "
                    f"Turn the dial back up when you trust it again."),
            checks=[RuleCheck(name="owner rejections in window", value=float(len(hist)),
                              threshold=float(self.RECLAIM_REJECTIONS), passed=True),
                    RuleCheck(name="dial above SUGGEST", value=float(level), threshold=float(Autonomy.SUGGEST),
                              passed=True)],
            evidence_decision_ids=[h["decision_id"] for h in hist[-self.RECLAIM_REJECTIONS:]],
            metrics_before=snap, approved_by="rule", created_at=now, applied_at=now)
        self._save(out)
        org.set_dial(cell.id, rec.capability, to, by="rule", reason=out.reason)
        return out

    def pause_cell(self, cell_id: str, *, by: str = "owner", reason: str = "") -> EvolutionRecord:
        """Owner pauses an active worker helper (lossless HIBERNATE). Logged as an evolution record and can be undone."""
        org = self.org
        cell = org.cells.get(cell_id)
        if cell is None:
            raise KeyError(cell_id)
        if cell.role == CellRole.ORCHESTRATOR:
            raise ValueError("The Coordinator cannot be paused.")
        if cell.status != CellStatus.ACTIVE:
            raise ValueError(f"{cell.name} is {cell.status.value}, not active")
        now = org.clock.now()
        before = sum(c.status == CellStatus.ACTIVE for c in org.cells.values())
        org.update_cell(cell_id, status=CellStatus.HIBERNATING)
        after = sum(c.status == CellStatus.ACTIVE for c in org.cells.values())
        why = reason.strip() or f"{by} paused {cell.name}; its memory and settings are kept while it sleeps."
        rec = EvolutionRecord(
            id=new_id("evo"), company_id=org.config.id, kind=EvolutionKind.HIBERNATE, axis=Axis.DIFFERENTIATION,
            rule_id="owner.pause", status=EvolutionStatus.APPLIED, subject_cell_ids=[cell_id],
            reason=why,
            metrics_before=MetricSnapshot(window_start=now, window_end=now, cells={}, active_cells=before),
            metrics_after=MetricSnapshot(window_start=now, window_end=now, cells={}, active_cells=after),
            approved_by=by, created_at=now, applied_at=now)
        self._save(rec)
        org.emit(EventType.CELL_HIBERNATED, cell_id, rec.model_dump(mode="json"), cell.partition_id)
        return rec

    async def revert(self, record_id: str, reason: str) -> EvolutionRecord:
        """Undo a SPLIT (children retire, parent restored) or a HIBERNATE/pause (helper wakes)."""
        org, old = self.org, self.get(record_id)
        if old.status == EvolutionStatus.APPLIED and old.kind == EvolutionKind.HIBERNATE:
            cid = old.subject_cell_ids[0]
            if cid not in org.cells or org.cells[cid].status != CellStatus.HIBERNATING:
                raise ValueError(f"{record_id} cannot be reverted (helper is no longer asleep)")
            return self.wake(cid, "owner.undo")
        if old.status != EvolutionStatus.APPLIED or old.kind != EvolutionKind.SPLIT:
            raise ValueError(f"{record_id} cannot be reverted ({old.kind.value}, {old.status.value})")
        meta = self._meta().get(record_id, {})
        for cid in old.result_cell_ids:
            org.update_cell(cid, status=CellStatus.RETIRED, merged_into_id=old.subject_cell_ids[0])
        parent_id = old.subject_cell_ids[0]
        org.update_cell(parent_id, kind=meta.get("parent_kind"), role=CellRole(meta.get("parent_role", "worker")))
        now = org.clock.now()
        snap = MetricSnapshot(window_start=now, window_end=now, cells={}, active_cells=sum(
            c.status == CellStatus.ACTIVE for c in org.cells.values()))
        rev = EvolutionRecord(
            id=f"{old.id}_rev", company_id=old.company_id, kind=EvolutionKind.MERGE, axis=old.axis,
            rule_id="revert", status=EvolutionStatus.APPLIED, subject_cell_ids=old.result_cell_ids,
            result_cell_ids=[parent_id], reason=reason, metrics_before=snap, approved_by="owner",
            reverts_id=old.id, created_at=now, applied_at=now)
        self._save(old.model_copy(update={"status": EvolutionStatus.REVERTED}))
        self._save(rev)
        org.emit(EventType.CELL_MERGED, parent_id, rev.model_dump(mode="json"))
        return rev
