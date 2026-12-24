"""The story of a business added by config only: load its data file, then run its listed tasks. No business code.

Profile keys used: ``data`` (list of {kind, partition, residency?, modality?, tags_from?, items: [record, ...]}) and
``story`` (list of {id, title, task: {kind, partition?, payload?}}). Every record becomes one memory item, the same
way a synthetic generator's output would. Nothing evolves unless a cell kind produces work that an owner can push
back on; that part is code (see docs/adding-a-business.md).
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime

from ..contracts.cell import Task
from ..contracts.common import Residency, new_id
from ..contracts.hivemind import MemoryItem, Modality
from ..seed import declared


def _items(org, spec: dict) -> list[MemoryItem]:
    out = []
    for rec in spec["items"]:
        ref = f"synthetic:{spec['kind']}/{rec[spec['id_field']]}"
        meta = {k: rec[k] for k in spec.get("metadata_fields", []) if k in rec}
        if spec.get("tags_field"):
            meta["tags"] = rec.get(spec["tags_field"], [])
        out.append(MemoryItem(
            id="mem_" + hashlib.sha1(ref.encode()).hexdigest()[:20], company_id=org.config.id,
            partition_id=spec["partition"], residency=Residency(spec.get("residency", "IN")),
            modality=Modality(spec.get("modality", "table")), kind=spec["kind"], content=json.dumps(rec, sort_keys=True),
            metadata=meta, source_ref=ref, created_at=datetime.fromisoformat(rec[spec["date_field"]] + "T09:00:00+05:30"),
            synthetic=True))
    return out


def story_from_profile(org):
    profile = declared(org.config.id)[1]
    steps = [("load_data", "Load this business's standing data")] + [(s["id"], s["title"]) for s in profile.get("story", [])]

    async def run_step(org, step: str) -> str:
        if step == "load_data":
            ids = [i for spec in profile.get("data", []) for i in org.ingest(_items(org, spec))]
            return f"{len(ids)} records loaded"
        spec = next(s for s in profile["story"] if s["id"] == step)["task"]
        t = spec.get("payload", {})
        recs = await org.submit(Task(id=new_id("task"), company_id=org.config.id, kind=spec["kind"],
                                     partition_id=spec.get("partition", "global"), payload=t))
        kinds: dict[str, int] = {}
        for r in recs:
            kinds[r.proposed_action.kind] = kinds.get(r.proposed_action.kind, 0) + 1
        return f"{len(recs)} decisions: " + ", ".join(f"{n} {k}" for k, n in sorted(kinds.items()))
    return steps, run_step
