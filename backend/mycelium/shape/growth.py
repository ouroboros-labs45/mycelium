"""Growth story for a business that started from one cell: which helper appeared when, and what work made it appear.

Read only, from stored records: GROW evolution records (what arrived, which task id) and the task.received event log
(to show the moments where work arrived and an existing helper simply took it, so nothing grew). Nothing is scripted:
if no work of a kind is in the data, no helper of that kind is in this story.
"""

from __future__ import annotations

import json
from datetime import datetime

from ..contracts import EvolutionKind, EvolutionStatus
from ..evolution import OrgEvolution
from .build import APPLIED, _base, _day, _diff, _replay, arrived_phrase
from .profile import Profile

KV_GROW = "grow_mode"


def started_from_one(org) -> bool:
    return bool((org.kv.get(org.config.id, KV_GROW, None) or {}).get("on"))


def _arrivals(org) -> list[dict]:
    rows = org.db.execute("SELECT sim_time, json FROM events WHERE company_id=? AND type='task.received' ORDER BY seq",
                          (org.config.id,)).fetchall()
    out = []
    for row in rows:
        p = json.loads(row["json"])["payload"]
        out.append({"at": datetime.fromisoformat(row["sim_time"]), "task_id": p["task"]["id"], "kind": p["task"]["kind"],
                    "routed_to": p.get("routed_to"), "routed_to_name": p.get("routed_to_name", "")})
    return out


def _active(roster: list[dict]) -> int:
    return sum(h["status"] == "active" for h in roster)


def growth_story(org, profile: Profile) -> dict:
    mode = "start_from_one" if started_from_one(org) else "ready_made"
    records, start, steps, roster = _replay(org, profile)
    arrivals = _arrivals(org)
    grows = [(r, b, a) for r, b, a in steps if r.kind == EvolutionKind.GROW and r.status in APPLIED]
    base = {"business_id": profile.id, "name": profile.name, "synthetic": True, "mode": mode,
            "time_note": "Dates come from the demo company's simulated calendar, not the real one."}
    if mode == "ready_made" and not grows:
        return {**base, "team_at_start": start, "team_now": roster.snapshot(), "events": [], "not_started": [],
                "note": "This business started with its whole team ready-made, so nothing grew. Start it from one cell to see the team grow."}
    first_day = min([a["at"] for a in arrivals] + [r.created_at for r, _, _ in grows], default=None)
    day_of = lambda when: (when.date() - first_day.date()).days + 1 if first_day else 1
    events: list[dict] = []
    grown_by_task = {r.trigger_task_id: r for r, _, _ in grows}
    for r, before, after in grows:
        cell = org.cells[r.subject_cell_ids[0]]
        job = profile.job(_base(cell.name))
        arrived = arrived_phrase(profile, r.trigger_task_kind)
        size = _active(after)
        events.append({
            "id": r.id, "kind": "grew", "when": r.created_at.isoformat(), "when_label": _day(r.created_at), "day": day_of(r.created_at),
            "helper": job, "helper_id": cell.id, "trigger": {"what_arrived": arrived, "task_kind": r.trigger_task_kind, "task_id": r.trigger_task_id},
            "team_size_before": _active(before), "team_size": size,
            "explanation": (f"{arrived[0].upper() + arrived[1:]} arrived and nobody on the team did that kind of work, so {job} was started."),
            "changed": _diff(before, after), "before": before, "after": after,
            "source": {"record_id": r.id, "rule": r.rule_id, "decision_ids": r.evidence_decision_ids[:12], "memory_ids": r.evidence_memory_ids[:8],
                       "task_id": r.trigger_task_id}})
    # work that arrived and was taken by someone already on the team: the first one of each kind
    seen_kinds, team_by_time = set(), sorted(grows, key=lambda g: g[0].created_at)
    for a in arrivals:
        if a["kind"] in seen_kinds:
            continue
        seen_kinds.add(a["kind"])
        if a["task_id"] in grown_by_task or a["routed_to"] not in org.cells:
            continue
        taker = profile.job(_base(a["routed_to_name"]))
        size = 1 + sum(1 for g in team_by_time if g[0].created_at <= a["at"])  # coordinator + helpers grown by then
        arrived = arrived_phrase(profile, a["kind"])
        events.append({
            "id": f"took:{a['task_id']}", "kind": "no_growth", "when": a["at"].isoformat(), "when_label": _day(a["at"]), "day": day_of(a["at"]),
            "helper": taker, "helper_id": a["routed_to"], "trigger": {"what_arrived": arrived, "task_kind": a["kind"], "task_id": a["task_id"]},
            "team_size_before": size, "team_size": size,
            "explanation": f"{arrived[0].upper() + arrived[1:]} arrived, but {taker} was already on the team and took it, so nothing new was started.",
            "source": {"task_id": a["task_id"], "record_id": None, "rule": "grow.v1", "decision_ids": []}})
    events.sort(key=lambda e: (e["when"], e["kind"] != "grew"))
    dormant = [profile.job(s["name"]) for s in org.dormant_specs()]
    return {**base, "team_at_start": start, "team_now": roster.snapshot(), "events": events, "not_started": dormant,
            "note": ("Helpers still not started had no work of their kind in the data, so none was started." if dormant else
                     "Every kind of helper in this business's profile was needed by the work that arrived.")}
