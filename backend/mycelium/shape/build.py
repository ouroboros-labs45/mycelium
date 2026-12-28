"""Shape story, team list and front-page summary for one business, read only from stored records.

Everything here is derived from the evolution records, the decision ledger and the event log of one Organism.
The only words that are not data are the plain-language templates, and those are fixed per kind of change, not
per business: the business-specific nouns come from its profile (seed/profiles/<id>.json).
"""

from __future__ import annotations

import json
import re
from datetime import datetime

from ..contracts import CellStatus, EvolutionKind, EvolutionStatus
from ..contracts.decision import ApprovalStatus
from ..evolution import OrgEvolution
from .profile import Profile

APPLIED = (EvolutionStatus.APPLIED, EvolutionStatus.REVERTED)  # a reverted record was applied for a while

# Rule checks a non-technical reader can follow: label, how to show it, and how to phrase the bar it had to clear.
CHECKS = {
    "tasks_in_window": ("Jobs handled in the week", "int", "at least {}"),
    "top2_min_cluster_share": ("Share of the smaller kind of work", "pct", "at least {}"),
    "quality_drop_worst_cluster": ("Rise in offers the owner turned down", "pct", "at least {}"),
    "gain_per_cost": ("Estimated gain for each unit of extra cost", "x", "at least {}"),
    "idle_windows": ("Quiet weeks in a row", "int", "{}"),
    "residency_denials_in_window": ("Requests blocked this week by the data-location rule", "int", "at least {}"),
}


def _fmt(value: float, how: str) -> str:
    return {"int": f"{value:.0f}", "pct": f"{value * 100:.0f}%", "x": f"{value:.1f}x"}[how]


def _numbers(record) -> list[dict]:
    out = []
    for c in record.checks:
        if c.name in CHECKS:
            label, how, bar = CHECKS[c.name]
            out.append({"label": label, "value": c.value, "value_text": _fmt(c.value, how),
                        "needed_text": bar.format(_fmt(c.threshold, how)), "passed": c.passed})
    return out


def _day(when: datetime) -> str:
    return f"{when.day} {when:%b %Y}"


def _when(record) -> datetime:
    return record.applied_at or record.created_at


def _base(name: str) -> str:
    return name.split(" · ")[0]


class Roster:
    """Who is on the team at one moment. Built by replaying the stored records, then cross-checked against live cells."""

    def __init__(self, org, profile: Profile):
        self.org, self.profile = org, profile
        self.entries: dict[str, dict] = {}  # id -> {id, engine_name, parent, cluster, status}

    def add(self, cid: str, status: str) -> None:
        cell = self.org.cells[cid]
        cluster = cell.name.split(" · ", 1)[1] if " · " in cell.name else None
        self.entries[cid] = {"id": cid, "engine_name": cell.name, "parent": cell.parent_id, "cluster": cluster,
                             "status": status, "job": _base(cell.name)}

    def add_proposed(self, record) -> None:
        capability = record.control_changes[0].capability if record.control_changes else ""
        branch = self.profile.branch(capability.split("@", 1)[1] if "@" in capability else "")
        subject = self.org.cells.get(record.subject_cell_ids[0]) if record.subject_cell_ids else None
        job = self.profile.job(_base(subject.name)) if subject else "work"
        self.entries[f"proposed:{record.id}"] = {
            "id": f"proposed:{record.id}", "engine_name": "", "parent": None, "cluster": None, "status": "proposed",
            "job": job, "label": f"Local {job.lower()} helper at {branch['label']}"}

    def display(self, e: dict) -> str:
        if "label" in e:
            return e["label"]
        job = self.profile.job(e["job"])
        if e["cluster"]:
            return f"{job} · {self.profile.cluster(e['cluster'])}"
        if any(o["parent"] == e["id"] for o in self.entries.values()):
            return f"{job} (team lead)"
        return job

    def snapshot(self) -> list[dict]:
        return [{"id": e["id"], "name": self.display(e), "status": e["status"]} for e in self.entries.values()]


def _replay(org, profile: Profile):
    """Yield (record, roster_before, roster_after) in time order, plus the starting and final team."""
    records = sorted(OrgEvolution(org).records(), key=lambda r: (r.created_at, r.kind != EvolutionKind.GROW, r.id))
    children = {c for r in records if r.kind in (EvolutionKind.SPLIT, EvolutionKind.GROW) and r.status in APPLIED
                for c in r.result_cell_ids}
    roster = Roster(org, profile)
    for cid in org.cells:
        if cid not in children:
            roster.add(cid, "active")
    start = roster.snapshot()
    steps = []
    for r in records:
        before = roster.snapshot()
        if r.status in APPLIED:
            if r.kind in (EvolutionKind.SPLIT, EvolutionKind.GROW):
                for cid in r.result_cell_ids:
                    if cid in org.cells:
                        roster.add(cid, "active")
            elif r.kind == EvolutionKind.HIBERNATE:
                for cid in r.subject_cell_ids:
                    if cid in roster.entries:
                        roster.entries[cid]["status"] = "asleep"
            elif r.kind == EvolutionKind.WAKE:
                for cid in r.subject_cell_ids:
                    if cid in roster.entries:
                        roster.entries[cid]["status"] = "active"
            elif r.kind in (EvolutionKind.RETIRE, EvolutionKind.MERGE):
                for cid in r.subject_cell_ids:
                    roster.entries.pop(cid, None)
        elif r.status == EvolutionStatus.PROPOSED and r.kind == EvolutionKind.FEDERATE:
            roster.add_proposed(r)
        steps.append((r, before, roster.snapshot()))
    return records, start, steps, roster


def _diff(before: list[dict], after: list[dict]) -> dict:
    b, a = {h["id"]: h for h in before}, {h["id"]: h for h in after}
    return {"joined": [a[i]["name"] for i in a if i not in b and a[i]["status"] == "active"],
            "proposed": [a[i]["name"] for i in a if i not in b and a[i]["status"] == "proposed"],
            "fell_asleep": [a[i]["name"] for i in a if i in b and b[i]["status"] == "active" and a[i]["status"] == "asleep"],
            "woke_up": [a[i]["name"] for i in a if i in b and b[i]["status"] == "asleep" and a[i]["status"] == "active"]}


def _owner_rejections(org) -> list[dict]:
    rows = org.db.execute("SELECT sim_time, json FROM events WHERE company_id=? AND type='decision.rejected' ORDER BY seq",
                          (org.config.id,)).fetchall()
    out = []
    for row in rows:
        p = json.loads(row["json"])
        if p["payload"].get("by") == "owner":
            out.append({"at": datetime.fromisoformat(row["sim_time"]), "cell": p["source_cell_id"],
                        "decision_id": p["payload"]["decision_id"], "reason": p["payload"].get("reason", "")})
    return out


def _cluster_split(record, profile: Profile) -> tuple[list[tuple[str, int]], float | None]:
    """The two biggest kinds of work the split cell handled, and the share of its proposals the owner turned down."""
    cid = record.subject_cell_ids[0]
    m = record.metrics_before.cells.get(cid)
    if m is None:
        return [], None
    top = sorted(m.task_clusters.items(), key=lambda kv: -kv[1])[:2]
    return [(profile.cluster(k), n) for k, n in top], m.override_rate


def arrived_phrase(profile: Profile, kind: str | None) -> str:
    """'a supplier quote' for a task kind: the profile's plain phrase, else the kind's own words."""
    name = profile.task_names.get((kind or ""), (kind or "new job").replace(".", " ").replace("_", " "))
    return ("an " if name[:1] in "aeiou" else "a ") + name


def _explain(record, profile: Profile, org, by_id: dict) -> tuple[str, str]:
    """(title, one plain sentence) for one stored record. The numbers in the sentence come from the record."""
    cell = org.cells.get(record.subject_cell_ids[0]) if record.subject_cell_ids else None
    job = profile.job(_base(cell.name)) if cell else "A helper"
    owner = profile.owner
    if record.kind == EvolutionKind.SPLIT:
        kinds, rate = _cluster_split(record, profile)
        total = sum(n for _, n in kinds) or 1
        names = [k for k, _ in kinds]
        if len(names) == 2:
            mix = f"{names[0]} ({kinds[0][1] * 100 // total}%) and {names[1]} ({kinds[1][1] * 100 // total}%)"
            turned = f", and {owner} turned down {rate * 100:.0f}% of its proposals" if rate else ""
            return (f"{job} split into {names[0]} and {names[1]}",
                    f"{job} was handling two kinds of work at once, {mix}{turned}, so it was split into one specialist for each.")
        return f"{job} was split", f"{job} was handling too many kinds of work at once, so it was split into specialists."
    if record.kind == EvolutionKind.GROW:
        arrived = arrived_phrase(profile, record.trigger_task_kind)
        before, after = record.metrics_before.active_cells, record.metrics_after.active_cells
        return (f"{job} joined the team",
                f"{arrived[0].upper() + arrived[1:]} arrived and nobody on the team did that kind of work, so {job} was started; "
                f"the team grew from {before} to {after} helper{'s' if after != 1 else ''}.")
    if record.kind == EvolutionKind.HIBERNATE:
        weeks = next((int(c.value) for c in record.checks if c.name == "idle_windows"), None)
        words = {1: "one", 2: "two", 3: "three", 4: "four"}
        quiet = f"had {words.get(weeks, weeks)} quiet weeks in a row" if weeks else "had no work for a while"
        return (f"{job} went to sleep",
                f"{job} {quiet}, so it went to sleep; nothing was deleted and it costs nothing while it sleeps.")
    if record.kind == EvolutionKind.WAKE:
        slept = by_id.get(record.reverts_id)
        days = (record.created_at - _when(slept)).days if slept else None
        after = f" after {days} day{'s' if days != 1 else ''} asleep" if days is not None else ""
        found = re.search(r"'([a-z_.]+)' task", record.reason)
        arrived = profile.task_names.get(found.group(1), "new job") if found else "new job"
        article = "an" if arrived[0] in "aeiou" else "a"
        return (f"{job} woke up",
                f"{article.capitalize()} {arrived} arrived{after}, so {job} woke up by itself and kept everything it had learned.")
    if record.kind == EvolutionKind.FEDERATE:
        capability = record.control_changes[0].capability if record.control_changes else ""
        branch = profile.branch(capability.split("@", 1)[1] if "@" in capability else "")
        blocked = next((int(c.value) for c in record.checks if c.name == "residency_denials_in_window"), None)
        stopped = f"{blocked} requests" if blocked else "Some requests"
        ending = {EvolutionStatus.PROPOSED: "It is waiting for the owner's yes.",
                  EvolutionStatus.APPLIED: "The owner agreed and it is running.",
                  EvolutionStatus.REJECTED: "The owner said no."}.get(record.status, "")
        return (f"Proposal: a local helper at {branch['label']}",
                f"{stopped} about {branch['label']} were blocked because its data has to stay in {branch['region']}, "
                f"so the team proposes a small local helper there instead of moving the data. {ending}".strip())
    return (record.kind.value, record.reason.split(". ")[0] + ".")


def _pushback_events(org, profile: Profile, records, start: list[dict]) -> list[dict]:
    """The owner saying no to a generalist, before it was split: the first step of the story."""
    rejections = _owner_rejections(org)
    out = []
    for r in records:
        if r.kind != EvolutionKind.SPLIT or r.status not in APPLIED:
            continue
        cid = r.subject_cell_ids[0]
        earlier = [x for x in rejections if x["cell"] == cid and x["at"] <= r.created_at]
        if not earlier:
            continue
        job = profile.job(_base(org.cells[cid].name))
        kinds, _ = _cluster_split(r, profile)
        first = earlier[0]
        both = f" for both {kinds[0][0]} and {kinds[1][0]}" if len(kinds) == 2 else ""
        out.append({"id": f"owner_no:{r.id}", "kind": "owner_said_no", "status": "applied", "when": first["at"].isoformat(),
                    "when_label": _day(first["at"]), "title": f"{profile.owner.capitalize()} turned down {job}'s offers",
                    "explanation": (f"{job} was working{both} as one generalist, and {profile.owner} turned down "
                                    f"{len(earlier)} of its offers before the team changed shape; the first was: \u201c{first['reason']}\u201d"),
                    "owner_decision_needed": False, "before": start, "after": start,
                    "changed": {"joined": [], "proposed": [], "fell_asleep": [], "woke_up": []},
                    "numbers": [{"label": "Offers turned down before the change", "value": len(earlier),
                                 "value_text": str(len(earlier)), "needed_text": "", "passed": True}],
                    "source": {"record_id": r.id, "rule": None, "decision_ids": [x["decision_id"] for x in earlier][:12]}})
    return out


def shape_story(org, profile: Profile) -> dict:
    records, start, steps, roster = _replay(org, profile)
    by_id = {r.id: r for r in records}
    events = _pushback_events(org, profile, records, start)
    kind_name = {EvolutionKind.SPLIT: "split", EvolutionKind.HIBERNATE: "sleep", EvolutionKind.WAKE: "wake",
                 EvolutionKind.FEDERATE: "local_helper", EvolutionKind.GROW: "grew"}
    for r, before, after in steps:
        title, sentence = _explain(r, profile, org, by_id)
        when = _when(r) if r.status in APPLIED else r.created_at
        events.append({"id": r.id, "kind": kind_name.get(r.kind, r.kind.value), "status": "applied" if r.status == EvolutionStatus.REVERTED else r.status.value,
                       "undone_later": r.status == EvolutionStatus.REVERTED,  # e.g. a sleep that a wake then undid
                       "when": when.isoformat(), "when_label": _day(when), "title": title, "explanation": sentence,
                       "owner_decision_needed": r.requires_owner and r.status == EvolutionStatus.PROPOSED,
                       "before": before, "after": after, "changed": _diff(before, after), "numbers": _numbers(r),
                       "source": {"record_id": r.id, "rule": r.rule_id, "decision_ids": r.evidence_decision_ids[:12]}})
    events.sort(key=lambda e: e["when"])
    return {"business_id": profile.id, "name": profile.name, "synthetic": True,
            "time_note": "Dates come from the demo company's simulated calendar, not the real one.",
            "team_at_start": start, "team_now": roster.snapshot(), "events": events}


def helpers(org, profile: Profile) -> list[dict]:
    """The team today: replayed from stored records, then checked against the live cells' own status."""
    _, _, _, roster = _replay(org, profile)
    live = {cid: c.status for cid, c in org.cells.items()}
    for cid, e in roster.entries.items():
        if cid in live and e["status"] != "proposed":
            e["status"] = {CellStatus.HIBERNATING: "asleep"}.get(live[cid], "active")
    return [h for h, e in zip(roster.snapshot(), roster.entries.values())
            if e["id"] not in live or live[e["id"]] != CellStatus.RETIRED]


def headline_numbers(org, profile: Profile) -> list[dict]:
    rows = org.db.execute("SELECT status, COUNT(*) n FROM decisions WHERE company_id=? GROUP BY status",
                          (org.config.id,)).fetchall()
    by = {r["status"]: r["n"] for r in rows}
    team = helpers(org, profile)
    applied = [r for r in OrgEvolution(org).records() if r.status in APPLIED]
    items = [("decisions", "Decisions the team made", sum(by.values())),
             ("waiting", "Waiting for " + profile.owner, by.get(ApprovalStatus.PENDING.value, 0)),
             ("turned_down", f"Turned down by {profile.owner}", by.get(ApprovalStatus.REJECTED.value, 0)),
             ("blocked", "Stopped by a safety rule", by.get(ApprovalStatus.DENIED.value, 0)),
             ("helpers_active", "Helpers working", sum(h["status"] == "active" for h in team)),
             ("helpers_asleep", "Helpers asleep", sum(h["status"] == "asleep" for h in team)),
             ("helpers_proposed", "Helpers proposed", sum(h["status"] == "proposed" for h in team)),
             ("shape_changes", "Changes to the team's shape", len(applied))]
    return [{"key": k, "label": label, "value": v} for k, label, v in items]


def headline_case(org, profile: Profile) -> dict | None:
    """Rule: the biggest-money offer the owner turned down; then the next offer to the same counterparty that the
    owner accepted after the team changed shape. Needs a profile ``case`` block that names the stored fields."""
    spec = profile.case
    if not spec:
        return None
    rejected = [d for d in org.ledger.list(org.config.id, decision_type=spec["decision_type"],
                                           status=ApprovalStatus.REJECTED, limit=500)
                if d.approved_by == "owner" and d.proposed_action.amount]
    if not rejected:
        return None
    worst = max(rejected, key=lambda d: (d.proposed_action.amount.amount, d.created_at))
    reasons = {r["decision_id"]: r["reason"] for r in _owner_rejections(org)}

    def words(d) -> dict:
        p = d.proposed_action.params
        money = lambda key: spec["unit"].format(float(p[key]))
        return {"counterparty": p[spec["counterparty_name"]], "asked": money(spec["asked"]), "offered": money(spec["offered"]),
                "pct": f"{float(p[spec['offered']]) / float(p[spec['asked']]) * 100:.0f}", "basis": spec.get("basis_words", {}).get(p.get(spec["basis"]), p.get(spec["basis"], "its usual prices")),
                "what": spec["what"].format_map(_Safe({k: (v.title() if k in spec.get("title_keys", []) and isinstance(v, str) else v)
                                                       for k, v in p.items()}))}

    def figures(d) -> dict:  # the offer's own currency travels with its numbers, so no one has to guess it
        pr = d.proposed_action.params
        return {"currency": spec.get("currency", ""), "asked": float(pr[spec["asked"]]), "offered": float(pr[spec["offered"]]),
                "share_of_ask_pct": round(float(pr[spec["offered"]]) / float(pr[spec["asked"]]) * 100)}

    cp = worst.proposed_action.params[spec["counterparty_id"]]
    splits = [r for r in OrgEvolution(org).records() if r.kind == EvolutionKind.SPLIT and r.status in APPLIED]
    after = None
    if splits:
        first_split = min(_when(r) for r in splits)
        later = [d for d in org.ledger.list(org.config.id, decision_type=spec["decision_type"], status=ApprovalStatus.APPROVED, limit=2000)
                 if d.proposed_action.params.get(spec["counterparty_id"]) == cp and d.created_at >= first_split]
        after = min(later, key=lambda d: d.created_at) if later else None
    out = {"rule": ("The offer with the most money behind it that the owner turned down, shown next to the next offer "
                    "to the same counterparty that the owner accepted after the team changed shape."),
           "title": f"{worst.proposed_action.params[spec['counterparty_name']]}: the offer the owner turned down",
           "money_at_stake": {"amount": float(worst.proposed_action.amount.amount), "currency": worst.proposed_action.amount.currency.value,
                              "note": "The ledger's own amount, in the ledger's base currency; the offer figures are in offer_currency."},
           "offer_currency": spec.get("currency", ""),
           "before": {"decision_id": worst.id, "when": worst.created_at.isoformat(), "when_label": _day(worst.created_at),
                      "figures": figures(worst), "sentence": spec["before"].format_map(_Safe(words(worst))), "owner_said": reasons.get(worst.id, "")},
           "after": None}
    if after is not None:
        out["after"] = {"decision_id": after.id, "when": after.created_at.isoformat(), "when_label": _day(after.created_at),
                        "figures": figures(after), "sentence": spec["after"].format_map(_Safe(words(after))), "helper": profile.job(_base(org.cells[after.cell_id].name))
                        + (" · " + profile.cluster(org.cells[after.cell_id].name.split(" · ", 1)[1]) if " · " in org.cells[after.cell_id].name else "")}
    return out


class _Safe(dict):
    def __missing__(self, key):
        return "?"


def front(org, profile: Profile) -> dict:
    story = shape_story(org, profile)
    compact = [{k: e[k] for k in ("id", "kind", "status", "when", "when_label", "title", "explanation", "owner_decision_needed")}
               for e in story["events"]]
    return {"business": {"id": profile.id, "name": profile.name, "description": profile.description, "synthetic": True},
            "numbers": headline_numbers(org, profile), "helpers": helpers(org, profile),
            "shape_story": compact, "time_note": story["time_note"], "headline_case": headline_case(org, profile)}


def summary(org, profile: Profile) -> dict:
    team = helpers(org, profile)
    numbers = {n["key"]: n["value"] for n in headline_numbers(org, profile)}
    return {"id": profile.id, "name": profile.name, "description": profile.description, "synthetic": True,
            "ready": numbers["decisions"] > 0, "helpers": team,
            "numbers": [n for n in headline_numbers(org, profile) if n["key"] in ("decisions", "waiting", "helpers_active", "helpers_asleep", "helpers_proposed", "shape_changes")]}
