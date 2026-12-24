"""The organism runtime: wires stores, cells and PolicyGuard; the only place side effects happen.

Flow:  task -> Orchestrator routes -> cell.handle() PROPOSES DecisionRecords -> ledger + evidence links
       -> RuntimeContext.execute(): PolicyGuard -> AUTO (cell.apply) | PENDING (owner) | DENIED
       Owner: approve() / reject() / set_dial().  Everything persists in SQLite, so a restart resumes.
"""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from ..contracts.cell import Autonomy, Cell, CellRole, CellStatus, Task
from ..contracts.common import Residency, new_id, utcnow
from ..contracts.config import CompanyConfig
from ..contracts.decision import ApprovalStatus, CostEntry, DecisionRecord
from ..contracts.events import Event, EventType
from ..contracts.hivemind import MemoryItem, Modality, ResidencyViolation
from ..contracts.policy import ConfigPolicyGuard, Executor, Verdict
from ..store import Database, SqliteCostLedger, SqliteDecisionLedger, SqliteEventBus, SqliteHivemind, SqliteKV
from .clock import SimClock


FEEDBACK_KIND = "owner_feedback"
FEEDBACK_INDEX_KEY = "owner_feedback_index"


class UnknownTask(LookupError):
    pass


def _make_hivemind(db: Database, config: CompanyConfig, emit, db_path: str | Path):
    """SQLite by default. ``MYCELIUM_HIVEMIND=meko`` puts the hivemind on Meko (ContextCon), one datapack
    per residency per company. Needs ``MEKO_TOKEN`` (``meko token``); ``MEKO_URL`` defaults to
    http://127.0.0.1:7777. The client's sidecar index sits next to the DB (override: ``MEKO_SIDECAR``)."""
    if os.environ.get("MYCELIUM_HIVEMIND", "sqlite").strip().lower() == "meko":
        from ..store.meko import MekoHivemind  # late import: the default path never loads the Meko client
        from ..store.meko_local import MekoLocalClient

        sidecar = os.environ.get("MEKO_SIDECAR") or (
            ":memory:" if str(db_path) == ":memory:" else f"{db_path}.meko-sidecar"
        )
        return MekoHivemind(MekoLocalClient(sidecar_path=sidecar), config.partitions, emit,
                            namespace_prefix=f"mycelium-{config.id}")
    return SqliteHivemind(db, config.partitions, emit)


class ReadLoggingHivemind:
    """What a cell sees as ``ctx.hivemind``: the shared Hivemind (SQLite or Meko), plus a log of every memory
    item the cell read, and who wrote it. That log is the "who read whose memory" evidence; it lives in the
    organism's SQLite db whatever the memory backend is. Writes and everything else pass straight through."""

    def __init__(self, inner, org: "Organism", reader_cell_id: str):
        self._inner, self._org, self._reader = inner, org, reader_cell_id
        # MYCELIUM_MEMORY=isolated is the "before" arm of the shared-memory benchmark: each cell sees only raw
        # ingest and what it wrote itself, as if every agent had its own private memory.
        self._isolated = os.environ.get("MYCELIUM_MEMORY", "shared").lower() == "isolated"

    def _visible(self, item) -> bool:
        if not self._isolated or item.author_cell_id in (None, self._reader, "system"):
            return True
        author = self._org.cells.get(item.author_cell_id)
        return author is not None and author.role.value == "orchestrator"

    def __getattr__(self, name):
        return getattr(self._inner, name)

    def _log(self, items, op: str) -> None:
        if not items:
            return
        now, db = self._org.clock.now().isoformat(), self._org.db
        rows = [(self._org.config.id, self._reader, it.id, it.author_cell_id, it.kind, op, now) for it in items]
        with db.lock:  # one transaction per call: per-row autocommits doubled the story's runtime
            own = not db.conn.in_transaction
            if own:
                db.conn.execute("BEGIN")
            db.conn.executemany("INSERT INTO memory_reads VALUES (?,?,?,?,?,?,?)", rows)
            if own:
                db.conn.execute("COMMIT")

    def read(self, memory_id: str, requester_partition: str):
        item = self._inner.read(memory_id, requester_partition)
        if not self._visible(item):
            raise KeyError(memory_id)  # isolated memory: another cell's item does not exist for this one
        self._log([item], "read")
        return item

    def query(self, *args, **kwargs):
        items = [it for it in self._inner.query(*args, **kwargs) if self._visible(it)]
        self._log(items, "query")
        return items


class RuntimeContext:
    """CellContext implementation handed to a cell for one task."""

    def __init__(self, org: "Organism", cell: Cell):
        self.org, self.cell, self.company_id = org, cell, org.config.id

    hivemind = property(lambda self: ReadLoggingHivemind(self.org.hivemind, self.org, self.cell.id))
    bus = property(lambda self: self.org.bus)
    world = property(lambda self: self.org.world)
    guard = property(lambda self: self.org.guard)
    costs = property(lambda self: self.org.costs)
    clock = property(lambda self: self.org.clock)
    config = property(lambda self: self.org.config)

    def now(self) -> datetime:
        return self.org.clock.now()

    def record_cost(self, *, model: str, tokens_in: int = 0, tokens_out: int = 0, cost_usd: float = 0.0,
                    decision_id: str | None = None, purpose: str = "") -> CostEntry:
        entry = CostEntry(id=new_id("cost"), company_id=self.company_id, cell_id=self.cell.id,
                          decision_id=decision_id, model=model, tokens_in=tokens_in, tokens_out=tokens_out,
                          cost_usd=cost_usd, wall_time=utcnow(), purpose=purpose)
        self.org.costs.record(entry)
        self.org.emit(EventType.COST_RECORDED, self.cell.id, entry.model_dump(mode="json"))
        return entry

    async def execute(self, decision: DecisionRecord) -> DecisionRecord:
        return await self.org.execute(decision)


class Organism:
    def __init__(self, config: CompanyConfig, db_path: str | Path = ":memory:", *, world=None,
                 sim_start: datetime | None = None, runtimes: dict[str, type] | None = None):
        from ..cells import RUNTIMES  # late import: cells depend on runtime-free contracts only

        self.config = config
        self.db = Database(db_path)
        self.kv = SqliteKV(self.db)
        self.bus = SqliteEventBus(self.db)
        self.clock = SimClock(self.kv, config.id, sim_start or utcnow())
        self.hivemind = _make_hivemind(self.db, config, self.bus.emitter(self.clock.now), db_path)
        self.ledger = SqliteDecisionLedger(self.db)
        self.costs = SqliteCostLedger(self.db)
        self.guard = ConfigPolicyGuard(config)
        self.world = world
        self.runtime_types = runtimes or RUNTIMES
        self.cells: dict[str, Cell] = {}
        self.runtimes: dict[str, object] = {}
        self._grown: dict[str, str] = {}  # task id -> GROW record it caused (to link the decisions it produced)
        for raw in self.kv.get(config.id, "cells", []):
            self._attach(Cell.model_validate(raw["cell"]), raw["kind"])

    # ------------------------------------------------------------------ cells
    def _attach(self, cell: Cell, kind: str) -> None:
        self.cells[cell.id] = cell
        self.runtimes[cell.id] = self.runtime_types[kind](cell)

    def _save_cells(self) -> None:
        self.kv.set(self.config.id, "cells", [
            {"kind": self.runtimes[c.id].kind, "cell": c.model_dump(mode="json")} for c in self.cells.values()])

    def default_dials(self, capabilities: list[str]) -> dict[str, Autonomy]:
        dials = {}
        for cap in capabilities:
            match = [p for p in self.config.autonomy_defaults if cap.startswith(p)]
            dials[cap] = self.config.autonomy_defaults[max(match, key=len)] if match else Autonomy.SUGGEST
        return dials

    def spawn_cell(self, kind: str, *, name: str, role: CellRole, partition_id: str, capabilities: list[str],
                   parent_id: str | None = None, cell_id: str | None = None, model: str | None = None) -> Cell:
        """Create a cell. Used by bootstrap now and by the evolution engine (SPLIT/FEDERATE) later."""
        self.config.partition(partition_id)  # raises on unknown partition
        extra = {"model": model} if model else {}
        cell = Cell(id=cell_id or new_id("cell"), company_id=self.config.id, name=name, role=role,
                    parent_id=parent_id, partition_id=partition_id, capabilities=capabilities,
                    autonomy=self.default_dials(capabilities), **extra)
        self._attach(cell, kind)
        self._save_cells()
        return cell

    def update_cell(self, cell_id: str, *, kind: str | None = None, **updates) -> Cell:
        """Change a cell's fields and/or runtime kind (used by evolution: a split parent becomes a dept head)."""
        cell = self.cells[cell_id].model_copy(update=updates)
        self._attach(cell, kind or self.runtimes[cell_id].kind)
        self._save_cells()
        return cell

    def cell_by_kind(self, kind: str) -> Cell | None:
        return next((self.cells[i] for i, rt in self.runtimes.items() if rt.kind == kind), None)

    def set_dial(self, cell_id: str, capability: str, level: Autonomy, *, by: str = "owner", reason: str = "") -> Cell:
        """Owner turns the autonomy dial (axis 2). Logged as control.changed for the glass box."""
        cell = self.cells[cell_id]
        before = cell.dial(capability)
        cell = cell.model_copy(update={"autonomy": {**cell.autonomy, capability: Autonomy(level)}})
        self.cells[cell_id] = cell
        self.runtimes[cell_id].cell = cell
        self._save_cells()
        self.emit(EventType.CONTROL_CHANGED, cell_id, {
            "capability": capability, "from": before.name, "to": Autonomy(level).name, "by": by,
            "reason": reason or f"{by} set the dial"})
        return cell

    # ------------------------------------------------------------------ events
    def emit(self, etype: EventType, source_cell_id: str | None, payload: dict, partition_id: str = "global") -> Event:
        return self.bus.publish_nowait(Event(id=new_id("evt"), company_id=self.config.id, type=etype,
                                             source_cell_id=source_cell_id, partition_id=partition_id,
                                             payload=payload, sim_time=self.clock.now()))

    # ------------------------------------------------------------------ memory in
    def ingest(self, items: list[MemoryItem], actor_cell_id: str | None = None) -> list[str]:
        """Front-door data load (orders, payouts, driver data). Idempotent on item id."""
        actor = actor_cell_id or (self.cell_by_kind("orchestrator") or Cell.model_construct(id="system")).id
        out = []
        for item in items:
            try:
                self.hivemind.read(item.id, item.partition_id)
                out.append(item.id)  # already there (restart / re-seed)
            except KeyError:
                out.append(self.hivemind.write(item, actor))
        return out

    # ------------------------------------------------------------------ tasks
    def _task_residency(self, task: Task):
        p = task.payload or {}
        branch = p.get("outlet_id") or p.get("branch_id")
        if not branch:
            return None
        try:
            return self.config.partition(f"branch:{branch}").residency
        except (KeyError, ValueError):
            return None

    def _check_outlet(self, task: Task) -> None:
        """Reject an unknown outlet before any cell runs: decisions are stored before the policy guard looks."""
        p = task.payload or {}
        for key in ("outlet_id", "branch_id"):
            if p.get(key) is None:
                continue
            try:
                self.config.partition(f"branch:{p[key]}")
            except (KeyError, ValueError):
                raise ValueError(f"unknown outlet {p[key]!r}") from None

    def _wake_for(self, task: Task) -> list[Cell]:
        """No active cell matches: a hibernating one that does is woken (evolution WAKE) and takes the task."""
        for cid, rt in self.runtimes.items():
            if self.cells[cid].status == CellStatus.HIBERNATING and any(task.kind.startswith(p) for p in rt.task_prefixes):
                accepts = getattr(rt, "accepts", None)
                if accepts is None or accepts(task):
                    from ..evolution.engine import OrgEvolution  # lazy: evolution imports the runtime package
                    OrgEvolution(self).wake(cid, task.kind)
                    return [self.cells[cid]]
        return []

    def dormant_specs(self) -> list[dict]:
        """Helper types that exist in the business profile but are not started yet (start-from-one mode only)."""
        return self.kv.get(self.config.id, "dormant_specs", []) or []

    def _grow_for(self, task: Task) -> list[Cell]:
        """Nobody active or asleep does this job: if the profile has a helper type for it that is not started yet,
        start it now (evolution GROW, stored with the task that caused it). Only data decides: no task, no helper."""
        dormant = self.dormant_specs()
        for spec in dormant:
            if any(task.kind.startswith(p) for p in self.runtime_types[spec["kind"]].task_prefixes):
                from ..evolution.engine import OrgEvolution  # lazy: evolution imports the runtime package
                from .bootstrap import spawn_spec
                rest = [d for d in dormant if d["id"] != spec["id"]]
                orch = self.cell_by_kind("orchestrator")
                before = sum(c.status == CellStatus.ACTIVE for c in self.cells.values())
                cell = spawn_spec(self, orch, spec)
                self.kv.set(self.config.id, "dormant_specs", rest)
                rec = OrgEvolution(self).grow(cell.id, task, helpers_before=before, still_dormant=len(rest))
                self._grown[task.id] = rec.id
                return [cell]
        return []

    def route(self, task: Task) -> Cell:
        """First active cell whose prefixes match and that accepts the task. If the task names a branch, a cell
        living in that branch's residency zone wins (FEDERATE moves control there)."""
        matches = []
        for cid, rt in self.runtimes.items():
            if self.cells[cid].status == CellStatus.ACTIVE and any(task.kind.startswith(p) for p in rt.task_prefixes):
                accepts = getattr(rt, "accepts", None)
                if accepts is None or accepts(task):
                    matches.append(self.cells[cid])
        if not matches:
            matches = self._wake_for(task)
        if not matches:
            matches = self._grow_for(task)
        if not matches:
            raise UnknownTask(f"no active cell handles {task.kind!r}")
        want = self._task_residency(task)
        if want is not None:
            local = [c for c in matches if self.config.partition(c.partition_id).residency == want]
            if local:
                return local[0]
        return matches[0]

    async def submit(self, task: Task) -> list[DecisionRecord]:
        self._check_outlet(task)
        cell = self.route(task)
        orch = self.cell_by_kind("orchestrator")
        self.emit(EventType.TASK_RECEIVED, orch.id if orch else None,
                  {"task": task.model_dump(mode="json"), "routed_to": cell.id, "routed_to_name": cell.name},
                  task.partition_id)
        ctx = RuntimeContext(self, cell)
        proposed = await self.runtimes[cell.id].handle(task, ctx)
        done = []
        for rec in proposed:
            rec = self._recall_feedback(rec, ctx)
            self.ledger.put(rec)
            if rec.evidence_memory_ids:
                self.hivemind.link(rec.id, rec.evidence_memory_ids)
            self.emit(EventType.DECISION_PROPOSED, rec.cell_id, _brief(rec), rec.partition_id)
            done.append(await ctx.execute(rec))
        if task.id in self._grown:
            from ..evolution.engine import OrgEvolution
            OrgEvolution(self).link_decisions(self._grown.pop(task.id), [d.id for d in done])
        return done

    # ------------------------------------------------------------------ learning from the owner
    def _remember_rejection(self, rec: DecisionRecord, reason: str) -> None:
        """An owner's stated reason becomes memory, in the decision's own partition, so it outlives the ledger row."""
        partition = self.config.partition(rec.partition_id)
        if not reason.strip() or partition.residency == Residency.GLOBAL:  # free text never goes GLOBAL
            return
        mem_id = new_id("mem")
        self.hivemind.write(MemoryItem(
            id=mem_id, company_id=rec.company_id, partition_id=rec.partition_id,
            residency=partition.residency, modality=Modality.TEXT, kind=FEEDBACK_KIND,
            content=f"owner rejected {rec.capability} {_subject_words(rec)}: {reason.strip()}",
            metadata={"capability": rec.capability, "decision_id": rec.id, "reason": reason.strip(),
                      "subject": _subject(rec)},
            source_ref=f"owner:{rec.id}", author_cell_id=rec.cell_id, created_at=self.clock.now()), rec.cell_id)
        # newest-wins index, persisted in kv: proposals look it up instead of searching memory every time
        index = self.kv.get(self.config.id, FEEDBACK_INDEX_KEY, {})
        index[_feedback_key(rec)] = mem_id
        self.kv.set(self.config.id, FEEDBACK_INDEX_KEY, index)

    def _recall_feedback(self, rec: DecisionRecord, ctx: RuntimeContext) -> DecisionRecord:
        """Before a proposal reaches the owner, look up what they said the last time they rejected this kind of
        action here, and show it with the proposal. It informs the owner; it does not change the action."""
        mem_id = self.kv.get(self.config.id, FEEDBACK_INDEX_KEY, {}).get(_feedback_key(rec))
        if mem_id is None:  # no rejection on record for this capability + subject: no lookup at all
            return rec
        try:
            last = ctx.hivemind.read(mem_id, rec.partition_id)  # logged like any other memory read
        except (KeyError, ResidencyViolation):
            return rec
        return rec.model_copy(update={
            "rationale": f'{rec.rationale} You rejected one like this before: "{last.metadata["reason"]}".',
            "evidence_memory_ids": [*rec.evidence_memory_ids, last.id]})

    async def execute(self, rec: DecisionRecord) -> DecisionRecord:
        """PolicyGuard gate. The ONLY path from a proposal to a side effect."""
        cell = self.cells[rec.cell_id]
        verdict = self.guard.check(cell, rec.proposed_action)
        rec = rec.model_copy(update={"policy": verdict})
        if verdict.verdict == Verdict.DENY:
            rec = rec.model_copy(update={"approval_status": ApprovalStatus.DENIED, "resolved_at": self.clock.now()})
            self.ledger.put(rec)
            self.emit(EventType.DECISION_DENIED, rec.cell_id, _brief(rec), rec.partition_id)
            return rec
        if verdict.verdict == Verdict.REQUIRE_APPROVAL:
            rec = rec.model_copy(update={"approval_status": ApprovalStatus.PENDING})
            self.ledger.put(rec)
            return rec
        return await self._apply(rec, approved_by=f"cell:{cell.id}", status=ApprovalStatus.AUTO)

    async def _apply(self, rec: DecisionRecord, *, approved_by: str, status: ApprovalStatus) -> DecisionRecord:
        effect = await self.runtimes[rec.cell_id].apply(rec, RuntimeContext(self, self.cells[rec.cell_id]))
        rec = rec.model_copy(update={"approval_status": ApprovalStatus.EXECUTED if status != ApprovalStatus.AUTO
                                     else ApprovalStatus.AUTO, "approved_by": approved_by,
                                     "resolved_at": self.clock.now()})
        self.ledger.put(rec)
        self.emit(EventType.DECISION_EXECUTED, rec.cell_id, {**_brief(rec), "effect": effect}, rec.partition_id)
        return rec

    def pending(self) -> list[DecisionRecord]:
        return self.ledger.list(self.config.id, status=ApprovalStatus.PENDING, limit=500)

    async def approve(self, decision_id: str, *, by: str = "owner") -> DecisionRecord:
        rec = self.ledger.get(decision_id)
        if rec.approval_status != ApprovalStatus.PENDING:
            raise ValueError(f"{decision_id} is {rec.approval_status.value}, not pending")
        # Re-check at approval time: the org may have changed since the proposal (cell retired/split,
        # dial reclaimed, a new human-touch line). A stale approval must not execute.
        cell = self.cells.get(rec.cell_id)
        if cell is None or cell.status != CellStatus.ACTIVE:
            why = f"cell {rec.cell_id} is {'gone' if cell is None else cell.status.value}"
            return self._deny_on_approve(rec, by, why)
        verdict = self.guard.check(cell, rec.proposed_action)
        if verdict.verdict == Verdict.DENY:
            return self._deny_on_approve(rec, by, "; ".join(verdict.reasons) or "policy now denies")
        rec = rec.model_copy(update={"policy": verdict})
        self.emit(EventType.DECISION_APPROVED, rec.cell_id, {**_brief(rec), "by": by}, rec.partition_id)
        if rec.policy and rec.policy.executor == Executor.HUMAN:
            # SUGGEST: the cell only drafted; the human does it. Record the yes, no machine side effect.
            rec = rec.model_copy(update={"approval_status": ApprovalStatus.APPROVED, "approved_by": by,
                                         "resolved_at": self.clock.now()})
            self.ledger.put(rec)
            return rec
        return await self._apply(rec, approved_by=by, status=ApprovalStatus.APPROVED)

    def _deny_on_approve(self, rec: DecisionRecord, by: str, why: str) -> DecisionRecord:
        policy = (rec.policy.model_copy(update={"reasons": [*rec.policy.reasons, f"recheck on approve: {why}"]})
                  if rec.policy else None)
        rec = rec.model_copy(update={"approval_status": ApprovalStatus.DENIED, "approved_by": by, "policy": policy,
                                     "resolved_at": self.clock.now()})
        self.ledger.put(rec)
        self.emit(EventType.DECISION_DENIED, rec.cell_id, {**_brief(rec), "by": by, "reason": why}, rec.partition_id)
        return rec

    async def reject(self, decision_id: str, *, by: str = "owner", reason: str = "") -> DecisionRecord:
        rec = self.ledger.get(decision_id)
        if rec.approval_status != ApprovalStatus.PENDING:
            raise ValueError(f"{decision_id} is {rec.approval_status.value}, not pending")
        rec = rec.model_copy(update={"approval_status": ApprovalStatus.REJECTED, "approved_by": by,
                                     "resolved_at": self.clock.now()})
        self.ledger.put(rec)
        self.emit(EventType.DECISION_REJECTED, rec.cell_id, {**_brief(rec), "by": by, "reason": reason},
                  rec.partition_id)
        if by == "owner":
            self._remember_rejection(rec, reason)
            from ..evolution.engine import OrgEvolution  # lazy: evolution imports the runtime package
            OrgEvolution(self).note_rejection(rec, reason)
        return rec

    def close(self) -> None:
        self.db.close()


_SUBJECT_KEYS = ("item", "grade", "city", "band")


def _subject(rec: DecisionRecord) -> str:
    p = rec.proposed_action.params or {}
    return "|".join(f"{k}={p[k]}" for k in _SUBJECT_KEYS if p.get(k) is not None)


def _feedback_key(rec: DecisionRecord) -> str:
    return f"{rec.partition_id}|{rec.capability}|{_subject(rec)}"  # no cell id: split children inherit the parent's notes


def _subject_words(rec: DecisionRecord) -> str:
    p = rec.proposed_action.params or {}
    return " ".join(str(p[k]) for k in _SUBJECT_KEYS if p.get(k) is not None)


def _brief(rec: DecisionRecord) -> dict:
    return {"decision_id": rec.id, "decision_type": rec.decision_type, "capability": rec.capability,
            "status": rec.approval_status.value, "action": rec.proposed_action.kind,
            "amount": str(rec.proposed_action.amount.amount) if rec.proposed_action.amount else None,
            "verdict": rec.policy.verdict.value if rec.policy else None}
