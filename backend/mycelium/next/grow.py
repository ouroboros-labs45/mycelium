"""Grow: a scorecard per helper from this session's real corrections, and a split proposal when one kind of work
keeps getting corrected while the rest is fine. The owner accepts or refuses; undo removes the split and the
scorecards fall back, because everything is recomputed from the same history.
"""

from __future__ import annotations

from collections import defaultdict

from pydantic import BaseModel

from .rewind import WORK_FOR
from .work import Correction, Job, route, work_group

MIN_JUDGED = 6        # a helper needs this many verdicts before we read anything into them
MIN_BAD = 3           # corrections (edits + rejections) in the group
GROUP_RATE = 0.5      # at least half of the group corrected
GAP = 0.3             # and the rest of the helper's work at least 30 points better
KIND_LABEL = {"reminders": "reminders", "late_in": "late suppliers", "late_out": "late customer orders", "unpaid_in": "reminders",
              "paid_late": "reminders", "unpaid_out": "bills to pay", "fee": "fee disputes"}


class Score(BaseModel):
    helper: str
    parent: str = ""
    judged: int
    approved: int
    edited: int
    rejected: int
    rate_ok: float            # approved as-is / judged
    money: dict[str, int]     # approved jobs' money, per currency
    kinds: dict[str, dict[str, int]]   # kind -> {judged, bad}


class Evidence(BaseModel):
    correction: int           # 1-based number shown to the owner
    verdict: str
    who: str
    note: str


class Proposal(BaseModel):
    key: str                  # helper|dim|value
    parent: str
    dim: str                  # kind | branch
    value: str
    kind: str = ""            # for branch splits: which kind
    name: str                 # the new helper
    why: str
    group_bad: int
    group_judged: int
    rest_bad: int
    rest_judged: int
    evidence: list[Evidence]


def scorecards(corrections: list[Correction], jobs_by_id: dict[str, Job], splits: list[dict]) -> list[Score]:
    """Who drafted it is re-derived from today's splits, so undoing a split merges the scorecards back."""
    data: dict[str, dict] = {}
    for c in corrections:
        base = _base(c, jobs_by_id)
        helper = route(base, c.kind, c.branch, splits)
        s = data.setdefault(helper, {"judged": 0, "approve": 0, "edit": 0, "reject": 0, "money": defaultdict(int),
                                     "kinds": defaultdict(lambda: {"judged": 0, "bad": 0}), "parent": base if helper != base else ""})
        s["judged"] += 1
        s[c.verdict] += 1
        s["kinds"][work_group(c.kind)]["judged"] += 1
        if c.verdict != "approve":
            s["kinds"][work_group(c.kind)]["bad"] += 1
        job = jobs_by_id.get(c.job_id)
        if c.verdict != "reject" and job and job.money and job.currency:
            s["money"][job.currency] += job.money
    return [Score(helper=h, parent=s["parent"], judged=s["judged"], approved=s["approve"], edited=s["edit"], rejected=s["reject"],
                  rate_ok=round(s["approve"] / s["judged"], 3) if s["judged"] else 0.0, money=dict(s["money"]),
                  kinds={k: dict(v) for k, v in s["kinds"].items()}) for h, s in sorted(data.items())]


def _base(c: Correction, jobs_by_id: dict[str, Job]) -> str:
    job = jobs_by_id.get(c.job_id)
    if job:
        return job.base_helper
    return {"late_in": "Buying", "late_out": "Customers"}.get(c.kind, "Money")


def propose(corrections: list[Correction], jobs_by_id: dict[str, Job], splits: list[dict], refused: list[dict]) -> list[Proposal]:
    """Look inside each helper for one group (a kind of work, or a branch) that carries most of the corrections."""
    by_helper: dict[str, list[Correction]] = defaultdict(list)
    for c in corrections:
        base = _base(c, jobs_by_id)
        by_helper[route(base, c.kind, c.branch, splits)].append(c)
    existing = {(s.get("parent"), s.get("dim"), s.get("value")) for s in splits}
    out = []
    for helper, cs in by_helper.items():
        if len(cs) < MIN_JUDGED:
            continue
        best: Proposal | None = None
        for dim in ("kind", "branch"):
            groups: dict[str, list[Correction]] = defaultdict(list)
            for c in cs:
                v = work_group(c.kind) if dim == "kind" else c.branch
                if v:
                    groups[v].append(c)
            if len(groups) < 2:
                continue
            for value, g in groups.items():
                rest = [c for c in cs if c not in g]
                bad = [c for c in g if c.verdict != "approve"]
                rest_bad = [c for c in rest if c.verdict != "approve"]
                if len(bad) < MIN_BAD or len(rest) < 1:
                    continue
                rate, rest_rate = len(bad) / len(g), len(rest_bad) / len(rest)
                if rate < GROUP_RATE or rate - rest_rate < GAP:
                    continue
                key = f"{helper}|{dim}|{value}"
                if (helper, dim, value) in existing or _refused(key, refused, len(bad)):
                    continue
                label = KIND_LABEL.get(value, value) if dim == "kind" else value
                name = f"{helper}: {label}" if dim == "kind" else f"{helper} ({value})"
                kind = "" if dim == "kind" else _main_kind(g)
                p = Proposal(key=key, parent=helper, dim=dim, value=value, kind=kind, name=name,
                             why=(f"{len(bad)} of {len(g)} {('“' + WORK_FOR.get(value, value) + '” jobs') if dim == 'kind' else 'jobs for ' + value} needed your corrections, "
                                  f"against {len(rest_bad)} of {len(rest)} for the rest of {helper}'s work. One helper for this alone can learn it without dragging the rest down."),
                             group_bad=len(bad), group_judged=len(g), rest_bad=len(rest_bad), rest_judged=len(rest),
                             evidence=[Evidence(correction=c.at + 1, verdict=c.verdict, who=c.who, note=(c.reason or _diff_note(c))[:90]) for c in bad][:8])
                if not best or (rate - rest_rate, len(bad)) > (best.group_bad / best.group_judged - best.rest_bad / max(1, best.rest_judged), best.group_bad):
                    best = p
        if best:
            out.append(best)
    return out


def _main_kind(g: list[Correction]) -> str:
    kinds = defaultdict(int)
    for c in g:
        kinds[c.kind] += 1
    top = max(kinds.items(), key=lambda kv: kv[1])
    return top[0] if top[1] == len(g) else ""


def _refused(key: str, refused: list[dict], bad_now: int) -> bool:
    """A refused split comes back only after 3 more corrections in that group."""
    for r in refused:
        if r.get("key") == key and bad_now < int(r.get("bad", 0)) + 3:
            return True
    return False


def _diff_note(c: Correction) -> str:
    if c.verdict == "edit":
        d, f = set(c.draft.split("\n")), set(c.final.split("\n"))
        cut = [s for s in d - f if s]
        return f"edited: cut “{cut[0][:60]}”" if cut else "edited the wording"
    return "rejected"
