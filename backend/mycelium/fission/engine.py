"""Fission engine: decide every item's fate (pure), then optionally write the two side Hiveminds.

`preview` and `execute` share `_decide`, so the dry run is exactly what the real run will do."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

from ..contracts.common import Residency
from ..contracts.config import CompanyConfig
from ..contracts.hivemind import MemoryItem, Modality, ResidencyViolation, validate_global_aggregate
from ..store.sqlite import Database, SqliteHivemind, SqliteKV
from .models import FissionAction, FissionPlan, FissionReport, FissionRule, FissionSide, Placement

MASK = "[REDACTED]"
SIDES = ("a", "b")
SAMPLE_PER_ACTION = 3


# ----------------------------------------------------------------------------------------- plan checks
def validate_plan(plan: FissionPlan, config: CompanyConfig) -> list[str]:
    errs: list[str] = []
    if plan.company_id != config.id:
        errs.append(f"plan is for {plan.company_id}, this org is {config.id}")
    parts = {p.id: p for p in config.partitions}
    for key, side in (("a", plan.side_a), ("b", plan.side_b)):
        for pid in side.partitions:
            p = parts.get(pid)
            if p is None:
                errs.append(f"side {key}: unknown partition {pid}")
            elif p.residency != Residency.GLOBAL and p.residency not in side.residencies:
                errs.append(f"side {key} ({side.org_id}) may not hold {p.residency} partition {pid}")
    return errs


def _side(plan: FissionPlan, key: str) -> FissionSide:
    return plan.side_a if key == "a" else plan.side_b


def owner_of(plan: FissionPlan, item: MemoryItem) -> str:
    holders = [k for k in SIDES if item.partition_id in _side(plan, k).partitions]
    return holders[0] if len(holders) == 1 else plan.default_owner


def match_rule(plan: FissionPlan, item: MemoryItem) -> FissionRule | None:
    for r in plan.rules:
        if r.selector.matches(item):
            return r
    return None


# ----------------------------------------------------------------------------------------------- masking
def _mask(node, fields: set[str], found: set[str], drop: bool):
    if isinstance(node, dict):
        out = {}
        for k, v in node.items():
            if k in fields:
                found.add(k)
                if not drop:
                    out[k] = MASK
                continue
            out[k] = _mask(v, fields, found, drop)
        return out
    if isinstance(node, list):
        return [_mask(v, fields, found, drop) for v in node]
    return node


def mask_item(item: MemoryItem, fields: list[str]) -> tuple[MemoryItem, list[str]]:
    """Mask `fields` in content (JSON) and metadata. Aggregates in a non-global partition lose the key instead
    (their numeric allowlist forbids placeholders). Content that is not JSON is masked whole: fail closed."""
    want, found = set(fields), set()
    drop = item.residency == Residency.GLOBAL and item.partition_id != "global"
    update: dict = {"metadata": _mask(item.metadata or {}, want, found, drop)}
    parsed = None
    if item.modality in (Modality.TEXT, Modality.TABLE):
        try:
            parsed = json.loads(item.content)
        except ValueError:
            parsed = None
    if isinstance(parsed, (dict, list)):
        update["content"] = json.dumps(_mask(parsed, want, found, drop))
    else:
        update["content"] = "[REDACTED: content]"
        update["source_ref"] = "redacted"
        found.add("content")
    return item.model_copy(update=update), sorted(found)


# ------------------------------------------------------------------------------------------------ decide
def new_item_id(fission_id: str, side: str, original_id: str) -> str:
    return "mem_" + hashlib.sha1(f"{fission_id}:{side}:{original_id}".encode()).hexdigest()[:20]


class _Decision:
    def __init__(self, placement: Placement, items: dict[str, MemoryItem | None], tomb: dict[str, tuple]):
        self.placement, self.items, self.tomb = placement, items, tomb


def _wants(action: FissionAction, owner: str) -> dict[str, str]:
    """side -> 'full' | 'masked' | 'none'"""
    other = "b" if owner == "a" else "a"
    return {
        FissionAction.KEEP_A: {"a": "full", "b": "none"},
        FissionAction.KEEP_B: {"a": "none", "b": "full"},
        FissionAction.COPY_BOTH: {"a": "full", "b": "full"},
        FissionAction.PRIVATE: {owner: "full", other: "none"},
        FissionAction.REDACT: {owner: "full", other: "masked"},
    }[action]


def _decide(plan: FissionPlan, item: MemoryItem, fission_id: str) -> _Decision:
    rule = match_rule(plan, item)
    defaulted = rule is None
    action = FissionAction.PRIVATE if defaulted else rule.action
    owner = (rule.owner if rule and rule.owner else None) or owner_of(plan, item)
    want = _wants(action, owner)
    status: dict[str, str] = {}
    new: dict[str, MemoryItem | None] = {}
    tomb: dict[str, tuple] = {}
    red_fields: set[str] = set()
    notes: list[str] = []
    for k in SIDES:
        side = _side(plan, k)
        if want[k] == "none":
            status[k], new[k] = "tombstone", None
            tomb[k] = (action.value, f"{action.value}: not given to {side.org_id}", None if action == FissionAction.PRIVATE else item.kind)
            continue
        cand = item
        fields: list[str] = []
        if want[k] == "masked":
            cand, fields = mask_item(item, rule.redact_fields)
        allowed = set(side.residencies) | {Residency.GLOBAL}
        target = item.partition_id
        reason = None
        if item.residency not in allowed:
            reason = f"residency {item.residency.value} not held by {side.org_id}"
        elif target != "global" and target not in side.partitions:
            if item.residency == Residency.GLOBAL:
                target = "global"  # a GLOBAL aggregate follows the org's global partition
                notes.append(f"{k}: re-homed from {item.partition_id} to global")
            else:
                reason = f"partition {item.partition_id} is not on {side.org_id}"
        if reason is None and cand.residency == Residency.GLOBAL and target != "global":
            try:
                validate_global_aggregate(cand)
            except ResidencyViolation as e:
                reason = str(e)
        if reason:
            status[k], new[k] = "blocked", None
            tomb[k] = (action.value, f"blocked: {reason}", None)
            notes.append(f"{k}: blocked ({reason})")
            continue
        status[k] = "redacted" if want[k] == "masked" else "present"
        md = dict(cand.metadata or {})
        md.update(fission_of=item.id, fission_id=fission_id, fission_side=k, fission_action=action.value,
                  fission_redacted=fields)
        if target != item.partition_id:
            md["fission_rehomed_from"] = item.partition_id
        new[k] = cand.model_copy(update={"id": new_item_id(fission_id, k, item.id), "company_id": side.org_id,
                                         "partition_id": target, "metadata": md})
        red_fields |= set(fields)
    pl = Placement(item_id=item.id, kind=item.kind, partition_id=item.partition_id, residency=item.residency,
                   rule_id=rule.id if rule else None, action=action, defaulted=defaulted, owner=owner,
                   a=status["a"], b=status["b"], a_id=new["a"].id if new["a"] else None,
                   b_id=new["b"].id if new["b"] else None, redacted_fields=sorted(red_fields),
                   note="; ".join(notes))
    return _Decision(pl, new, tomb)


def load_items(db: Database, company_id: str) -> list[MemoryItem]:
    rows = db.execute("SELECT json FROM memory WHERE company_id=? ORDER BY created_at, id", (company_id,)).fetchall()
    return [MemoryItem.model_validate_json(r["json"]) for r in rows]


def _digest(plan: FissionPlan, pls: list[Placement]) -> str:
    h = hashlib.sha256(plan.model_dump_json().encode())
    for p in sorted(pls, key=lambda p: p.item_id):
        h.update(f"|{p.item_id}:{p.action.value}:{p.a}:{p.b}:{','.join(p.redacted_fields)}".encode())
    return h.hexdigest()


def _report(plan, config, items, decisions, *, fission_id, dry_run, side_dbs=None) -> FissionReport:
    pls = [d.placement for d in decisions]
    counts = {a.value: 0 for a in FissionAction}
    per_side = {k: {"present": 0, "redacted": 0, "tombstone": 0, "blocked": 0} for k in SIDES}
    reds, blocked, dup, rehomed, errors = [], [], [], [], list(validate_plan(plan, config))
    for p in pls:
        counts[p.action.value] += 1
        for k in SIDES:
            per_side[k][getattr(p, k)] += 1
            if getattr(p, k) == "blocked":
                blocked.append({"item_id": p.item_id, "side": k, "reason": p.note})
        if p.redacted_fields:
            reds.append({"item_id": p.item_id, "rule_id": p.rule_id, "fields": p.redacted_fields,
                         "side": "b" if p.owner == "a" else "a"})
        if p.a in ("present", "redacted") and p.b in ("present", "redacted"):
            dup.append(p.item_id)
        if "re-homed" in p.note:
            rehomed.append(p.item_id)
        if p.a not in ("present", "redacted") and p.b not in ("present", "redacted"):
            errors.append(f"item {p.item_id} would land on neither side ({p.note or p.action.value})")
    used = {p.rule_id for p in pls}
    sample: list[Placement] = []
    for a in FissionAction:
        sample += [p for p in pls if p.action == a][:SAMPLE_PER_ACTION]
    return FissionReport(
        ok=not errors, dry_run=dry_run, fission_id=fission_id, company_id=plan.company_id,
        plan_digest=_digest(plan, pls), total_items=len(items), counts=counts, per_side=per_side,
        defaulted_private=sum(p.defaulted for p in pls), redactions=reds, blocked=blocked, duplicated=dup,
        rehomed=rehomed, unused_rules=[r.id for r in plan.rules if r.id not in used], errors=errors,
        sample=sample, placements=pls, side_dbs=side_dbs)


# ----------------------------------------------------------------------------------------------- public
def preview(plan: FissionPlan, db: Database, config: CompanyConfig, fission_id: str = "fis_preview") -> FissionReport:
    """Dry run. Reads the source Hivemind, writes nothing anywhere."""
    items = load_items(db, config.id)
    return _report(plan, config, items, [_decide(plan, it, fission_id) for it in items],
                   fission_id=fission_id, dry_run=True)


def execute(plan: FissionPlan, db: Database, config: CompanyConfig, out_dir: str | Path, *, fission_id: str,
            approved_by: str | None) -> FissionReport:
    """Write the two side Hiveminds under out_dir. Refuses without the owner's approval."""
    if approved_by != "owner":
        raise PermissionError("fission only executes with approved_by='owner'")
    items = load_items(db, config.id)
    decisions = [_decide(plan, it, fission_id) for it in items]
    dry = _report(plan, config, items, decisions, fission_id=fission_id, dry_run=True)
    if not dry.ok:
        raise ValueError("fission plan is not clean: " + "; ".join(dry.errors[:3]))
    out = Path(out_dir)
    paths = {k: out / f"{_side(plan, k).org_id}.db" for k in SIDES}
    if any(p.exists() for p in paths.values()):
        raise FileExistsError(f"fission output already exists in {out}")
    created = not out.exists()
    out.mkdir(parents=True, exist_ok=True)
    dbs: list[Database] = []
    try:
        for k in SIDES:
            side = _side(plan, k)
            keep = [p for p in config.partitions if p.id == "global" or p.id in side.partitions]
            sdb = Database(paths[k])
            dbs.append(sdb)
            sdb.execute("CREATE TABLE IF NOT EXISTS fission_tombstones("
                        "original_id TEXT PRIMARY KEY, action TEXT, reason TEXT, kind TEXT)")
            hm = SqliteHivemind(sdb, keep)
            for d in decisions:
                new = d.items[k]
                if new is not None:
                    hm.write(new, "system")
                else:
                    sdb.execute("INSERT INTO fission_tombstones VALUES (?,?,?,?)",
                                (d.placement.item_id, *d.tomb[k]))

            kv = SqliteKV(sdb)
            kv.set(side.org_id, "company_config", config.model_copy(
                update={"id": side.org_id, "name": side.name, "partitions": keep}).model_dump(mode="json"))
            kv.set(side.org_id, "fission_provenance", {"fission_id": fission_id, "source_company": config.id,
                                                       "side": k, "plan_digest": dry.plan_digest})
            # every source item is accounted for exactly once on this side
            n_mem = sdb.execute("SELECT COUNT(*) c FROM memory").fetchone()["c"]
            n_tomb = sdb.execute("SELECT COUNT(*) c FROM fission_tombstones").fetchone()["c"]
            if n_mem + n_tomb != len(items):
                raise RuntimeError(f"side {k}: {n_mem} items + {n_tomb} tombstones != {len(items)} source items")
    except Exception:
        for sdb in dbs:
            sdb.close()
        for p in paths.values():
            for suffix in ("", "-wal", "-shm"):
                Path(str(p) + suffix).unlink(missing_ok=True)
        if created:
            shutil.rmtree(out, ignore_errors=True)
        raise
    for sdb in dbs:
        sdb.close()
    return dry.model_copy(update={"dry_run": False, "side_dbs": {k: str(p) for k, p in paths.items()}})
