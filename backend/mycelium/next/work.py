"""Work: turn catches into jobs, draft a message or action for each, and learn from the owner's corrections.

Stateless. The browser keeps the list of corrections and sends it back. Everything here is a pure function of
(catches, corrections, splits), so the same history always gives the same next draft, and undo is just a shorter list.

Learning is plain and visible: every change to a draft names the correction that caused it.
"""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import timedelta
from typing import Literal

from pydantic import BaseModel

from .rewind import WORK_FOR, Catch, fmt

MAX_REFS = 6
Level = Literal[0, 1, 2, 3]
LEVELS = ["watch", "draft", "act after yes", "act alone under a limit"]
NEVER_ALONE = {"unpaid_out"}     # paying money out always asks
PROMOTE_AFTER = 5                # approvals in a row, unedited, at this level
GREETING = re.compile(r"^(?:hi|hello|hey|dear|salaam|salam|assalam\w*|habari|jambo|namaste|good (?:morning|afternoon|evening)|marhaba|hola)\b", re.I)
SOFT = re.compile(r"\b(?:harsh|rude|strict|aggressive|pushy|cold|too strong|threat\w*|scary|polite|nicer|softer|gentle)\b", re.I)
FIRM = re.compile(r"\b(?:too soft|weak|firmer|stronger|more direct|be direct|blunt)\b", re.I)
KEEP_SWEET = re.compile(r"\b(?:regular|family|friend|loyal|relative|uncle|aunt|neighbou?r|vip|big client|best customer|key account|big account|don'?t chase|never chase|i (?:call|phone|ring) (?:them|him|her)(?: myself)?|call (?:them|him|her) myself)\b", re.I)
WRONG_DATA = re.compile(r"\b(?:wrong|already paid|paid already|not late|mistake|incorrect|error|settled|not ours|duplicate)\b", re.I)
LATER = re.compile(r"\b(?:not now|later|wait|next week|after eid|after the holiday|hold)\b", re.I)


class Job(BaseModel):
    id: str                       # kind|who
    kind: str
    helper: str                   # after splits
    base_helper: str
    work: str
    who: str
    branch: str = ""
    currency: str = ""
    money: int = 0
    count: int
    refs: list[str]
    catch_ids: list[str]
    days: int = 0
    open_count: int = 0


class Correction(BaseModel):
    job_id: str
    kind: str
    helper: str                   # which helper drafted it, at the time
    who: str = ""
    branch: str = ""
    verdict: Literal["approve", "edit", "reject"]
    draft: str = ""
    final: str = ""
    reason: str = ""
    at: int = 0                   # position in the history, set by the server


class Lesson(BaseModel):
    rule: str                     # greeting | signoff | drop | add | tone | skip_who | short
    value: str
    because: str                  # plain words, with the correction number
    correction: int


class Ladder(BaseModel):
    lane: str                     # helper|kind
    helper: str
    kind: str
    level: int
    name: str
    streak: int
    can_promote: bool
    ceiling: int
    history: list[str]


class Draft(BaseModel):
    job: Job
    channel: str
    to: str
    text: str
    action: str = ""              # for actions that are not messages
    changed_by: list[Lesson] = []
    level: int
    level_name: str
    would: str                    # what happens at this level
    writer: str                   # "template" or the model name
    watch_only: bool = False


# ---------- jobs ----------

def group_jobs(catches: list[Catch], splits: list[dict] | None = None, limit: int | None = None) -> list[Job]:
    """One job per kind of work per counterparty: one reminder covers all of a customer's open bills."""
    groups: dict[str, list[Catch]] = defaultdict(list)
    for c in catches:
        groups[f"{c.kind}|{c.who}"].append(c)
    jobs = []
    for key, cs in groups.items():
        cs.sort(key=lambda c: (-(c.money or 0), c.id))
        first = cs[0]
        cur = {c.currency for c in cs}
        base = first.helper
        branch = first.branch if len({c.branch for c in cs}) == 1 else ""
        jobs.append(Job(id=key, kind=first.kind, helper=route(base, first.kind, branch, splits), base_helper=base, work=WORK_FOR[first.kind],
                        who=first.who, branch=branch, currency=first.currency if len(cur) == 1 else "",
                        money=sum(c.money or 0 for c in cs) if len(cur) == 1 else 0, count=len(cs), refs=[c.ref for c in cs[:MAX_REFS]],
                        catch_ids=[c.id for c in cs], days=max(c.days or 0 for c in cs), open_count=sum(c.still_open for c in cs)))
    # Open problems first, then money.
    # Still-open money first (it can still be saved); what was late and is now settled counts for less.
    weight = {j.id: sum((c.money or 0) * (1 if c.still_open else 0.3) for c in groups[j.id]) for j in jobs}
    jobs.sort(key=lambda j: (-weight[j.id], -j.count, j.id))
    # Take turns between helpers, so every helper's work gets judged early and the scorecards mean something.
    lanes: dict[str, list[Job]] = defaultdict(list)
    for j in jobs:
        lanes[j.base_helper].append(j)
    for h, js in lanes.items():   # and inside a helper, take turns between kinds of work (reminders, fees, ...)
        sub: dict[str, list[Job]] = defaultdict(list)
        for j in js:
            sub[work_group(j.kind)].append(j)
        mixed_h: list[Job] = []
        while any(sub.values()):
            for g in list(sub):
                if sub[g]:
                    mixed_h.append(sub[g].pop(0))
        lanes[h] = mixed_h
    order = sorted(lanes, key=lambda h: -weight[lanes[h][0].id])
    mixed = []
    while any(lanes.values()):
        for h in order:
            if lanes[h]:
                mixed.append(lanes[h].pop(0))
    return mixed[:limit] if limit else mixed


WORK_GROUP = {"unpaid_in": "reminders", "paid_late": "reminders"}


def work_group(kind: str) -> str:
    return WORK_GROUP.get(kind, kind)


def route(helper: str, kind: str, branch: str, splits: list[dict] | None) -> str:
    for s in splits or []:
        if s.get("parent") != helper:
            continue
        if s.get("dim") == "kind" and s.get("value") in (kind, work_group(kind)):
            return s["name"]
        if s.get("dim") == "branch" and branch and s.get("value") == branch and s.get("kind") in (None, "", kind):
            return s["name"]
    return helper


# ---------- lessons from corrections ----------

def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text or "") if s.strip()]


def _generalise(s: str, who: str) -> str:
    return s.replace(who, "{who}") if who and len(who) > 2 else s


def _specific(s: str) -> bool:
    """A sentence with amounts, dates or references belongs to one job, so it is not carried to the next."""
    return bool(re.search(r"\d", s))


def lessons_for(lane_kind: str, corrections: list[Correction]) -> list[Lesson]:
    """What the owner has taught about this kind of work, newest rule wins. Pure function of the history."""
    out: dict[tuple[str, str], Lesson] = {}
    for c in corrections:
        if work_group(c.kind) != work_group(lane_kind):
            continue
        n = c.at + 1
        if c.verdict == "edit" and c.final.strip():
            d, f = _sentences(c.draft), _sentences(c.final)
            if f and GREETING.match(f[0]) and (not d or f[0] != d[0]):
                out[("greeting", "")] = Lesson(rule="greeting", value=_generalise(f[0], c.who), because=f"you opened with “{f[0]}” in correction #{n}", correction=c.at)
            if f and d and f[-1] != d[-1] and len(f[-1]) <= 60 and not _specific(f[-1]) and f[-1] not in d:
                out[("signoff", "")] = Lesson(rule="signoff", value=f[-1], because=f"you signed off “{f[-1]}” in correction #{n}", correction=c.at)
            for s in d:
                if s not in f and not GREETING.match(s) and (not d or s != d[-1]):
                    key = _generalise(s, c.who)
                    out[("drop", _shape(key))] = Lesson(rule="drop", value=_shape(key), because=f"you cut “{s[:70]}” in correction #{n}", correction=c.at)
            for s in f:
                if s not in d and not _specific(s) and not GREETING.match(s) and s != f[-1]:
                    out[("add", _generalise(s, c.who))] = Lesson(rule="add", value=_generalise(s, c.who), because=f"you added “{s[:70]}” in correction #{n}", correction=c.at)
        elif c.verdict == "reject":
            why = c.reason or ""
            if SOFT.search(why):
                out[("tone", "")] = Lesson(rule="tone", value="soft", because=f"you said “{why[:60]}” in correction #{n}", correction=c.at)
            elif FIRM.search(why):
                out[("tone", "")] = Lesson(rule="tone", value="firm", because=f"you said “{why[:60]}” in correction #{n}", correction=c.at)
            if KEEP_SWEET.search(why) and c.who:
                out[("skip_who", c.who)] = Lesson(rule="skip_who", value=c.who, because=f"you said “{why[:60]}” about {c.who} in correction #{n}", correction=c.at)
    return sorted(out.values(), key=lambda lesson: lesson.correction)


def _shape(sentence: str) -> str:
    """A sentence's shape without numbers, so the same template line is recognised next time."""
    return re.sub(r"\d[\d,.:/]*", "#", sentence).strip().lower()


# ---------- trust ladder ----------

def ladders(corrections: list[Correction], promotions: list[dict] | None = None) -> dict[str, Ladder]:
    """Per lane (helper + kind of work). Every lane starts at "draft". A step up is earned on a record
    (PROMOTE_AFTER unedited approvals in a row) and only when the owner says yes; mistakes take it back down.
    promotions: [{lane, level, after}] where `after` is how many corrections existed when the owner chose it.
    Going down (even to watch) is always allowed."""
    promotions = sorted(promotions or [], key=lambda p: int(p.get("after", 0)))
    state: dict[str, dict] = {}

    def lane_state(lane: str) -> dict:
        helper, _, kind = lane.partition("|")
        return state.setdefault(lane, {"helper": helper, "kind": kind, "level": 1, "streak": 0, "history": []})

    def apply(upto: int) -> None:
        while promotions and int(promotions[0].get("after", 0)) <= upto:
            p = promotions.pop(0)
            s = lane_state(p["lane"])
            lvl = max(0, min(3, int(p["level"])))
            ceiling = 2 if s["kind"] in NEVER_ALONE else 3
            if lvl < s["level"]:
                s["history"].append(f"after #{upto}: owner moved it down to “{LEVELS[lvl]}”")
                s["level"] = lvl
            elif lvl == s["level"] + 1 and s["streak"] >= PROMOTE_AFTER and lvl <= ceiling:
                s["history"].append(f"after #{upto}: owner said yes to “{LEVELS[lvl]}” ({s['streak']} clean approvals)")
                s["level"], s["streak"] = lvl, 0
            elif lvl > s["level"]:
                s["history"].append(f"after #{upto}: asked for “{LEVELS[lvl]}”, not earned yet")

    apply(0)
    for c in corrections:
        s = lane_state(f"{c.helper}|{c.kind}")
        if c.verdict == "approve":
            s["streak"] += 1
        elif c.verdict == "edit":
            s["streak"] = 0
            if s["level"] == 3:
                s["level"] = 2
                s["history"].append(f"#{c.at + 1}: back to “act after yes”, the owner had to edit")
        else:
            s["streak"] = 0
            if WRONG_DATA.search(c.reason or "") and s["level"] > 1:
                s["level"] -= 1
                s["history"].append(f"#{c.at + 1}: down to “{LEVELS[s['level']]}” after a wrong draft")
        apply(c.at + 1)
    apply(10**9)
    out = {}
    for lane, s in state.items():
        ceiling = 2 if s["kind"] in NEVER_ALONE else 3
        out[lane] = Ladder(lane=lane, helper=s["helper"], kind=s["kind"], level=s["level"], name=LEVELS[s["level"]], streak=s["streak"],
                           can_promote=s["streak"] >= PROMOTE_AFTER and s["level"] < ceiling, ceiling=ceiling, history=s["history"])
    return out


# ---------- drafting ----------

def _refs(job: Job) -> str:
    keep = 3 if sum(map(len, job.refs)) > 60 else MAX_REFS
    more = job.count - min(keep, len(job.refs))
    return ", ".join(job.refs[:keep]) + (f" and {more} more" if more > 0 else "")


def template(job: Job, catches: dict[str, Catch], owner: str) -> list[tuple[str, str]]:
    """(key, sentence) pairs. Keys let the owner's cuts and additions be recognised next time."""
    money = fmt(job.money, job.currency) if job.money else ""
    cs = [catches[i] for i in job.catch_ids if i in catches]
    first = cs[0] if cs else None
    open_cs = [c for c in cs if c.still_open]
    who = job.who
    if job.kind == "late_in":
        lines = [("greet", f"Hi {who},"),
                 ("facts", f"{job.count} of our orders from you came late or are still not in ({_refs(job)})" + (f", worth {money} in total." if money else ".")),
                 ("ask", f"Can you confirm a new date for {open_cs[0].ref}?" if open_cs else "Can you tell us a day ahead next time a delivery will slip?"),
                 ("pressure", "If this keeps happening we will need to look at other suppliers."),
                 ("sign", f"Thanks, {owner}")]
    elif job.kind == "late_out":
        lines = [("greet", f"Hi {who},"),
                 ("facts", f"Sorry, {_refs(job)} reached you later than we promised" + (f", by up to {job.days} days." if job.days else ".")),
                 ("ask", "Is anything still missing? Reply here and we will sort it today."),
                 ("pressure", "We have put your next order first in the queue."),
                 ("sign", f"Thanks, {owner}")]
    elif job.kind == "unpaid_in":
        since = min((c.promised for c in open_cs if c.promised), default=None)
        lines = [("greet", f"Hi {who},"),
                 ("facts", f"A reminder that {money or 'a payment'} is still open on {_refs(job)}" + (f", due since {since:%d %b}." if since else ".")),
                 ("ask", "Could you let me know when it will be paid?"),
                 ("pressure", "Please settle it within 7 days."),
                 ("sign", f"Thanks, {owner}")]
    elif job.kind == "paid_late":
        # Already paid, just late: the useful work is a standing reminder before the next due day, not a chase now.
        avg = round(sum(c.days or 0 for c in cs) / len(cs)) if cs else 0
        lines = [("greet", f"Hi {who},"),
                 ("facts", f"Thank you for settling {_refs(job)}."),
                 ("ask", "From now on we'll send a short reminder two days before each due date, so nothing slips."),
                 ("pressure", f"The last {job.count} were paid {avg} days late on average, and we'd like to keep your account in good standing."),
                 ("sign", f"Thanks, {owner}")]
    elif job.kind == "unpaid_out":
        lines = [("action", f"Pay {who} {money or 'the open amount'} for {_refs(job)}, {job.days} days past due, before a late fee is added.")]
    else:   # fee
        rate = first.rate if first and first.rate is not None else None
        lines = [("greet", f"Hi {who} team,"),
                 ("facts", f"On {job.count} transactions we were charged more than our agreed {rate:g}%" if rate is not None else f"On {job.count} transactions we were charged more than agreed"),
                 ("facts2", f"The extra comes to {money}. References: {_refs(job)}." if money else f"References: {_refs(job)}."),
                 ("ask", "Please refund the difference and confirm the rate."),
                 ("pressure", "Please reply within 7 days."),
                 ("sign", f"Thanks, {owner}")]
    return lines


def draft(job: Job, catches: dict[str, Catch], corrections: list[Correction], ladder: Ladder | None, owner: str = "the owner",
          limit: int | None = None) -> Draft:
    lessons = lessons_for(job.kind, corrections)
    lines = template(job, catches, owner)
    used: list[Lesson] = []
    skip = next((lesson for lesson in lessons if lesson.rule == "skip_who" and lesson.value.casefold() == job.who.casefold()), None)
    tone = next((lesson for lesson in reversed(lessons) if lesson.rule == "tone"), None)
    drops = {lesson.value: lesson for lesson in lessons if lesson.rule == "drop"}
    out: list[str] = []
    for key, s in lines:
        shape = _shape(_generalise(s, job.who))
        if shape in drops:
            used.append(drops[shape])
            continue
        if key == "pressure" and tone and tone.value == "soft":
            used.append(tone)
            continue
        if key == "ask" and tone and tone.value == "firm" and job.kind in ("unpaid_in", "paid_late", "late_in", "fee"):
            s = s.replace("Could you let me know when it will be paid?", "Please pay by the end of this week.")
            used.append(tone)
        if key == "greet":
            g = next((lesson for lesson in reversed(lessons) if lesson.rule == "greeting"), None)
            if g:
                s = g.value.replace("{who}", job.who)
                used.append(g)
        if key == "sign":
            sg = next((lesson for lesson in reversed(lessons) if lesson.rule == "signoff"), None)
            adds = [lesson for lesson in lessons if lesson.rule == "add"]
            for a in adds:
                out.append(a.value.replace("{who}", job.who))
                used.append(a)
            if sg:
                s = sg.value
                used.append(sg)
        out.append(s)
    is_action = job.kind == "unpaid_out"
    channel = "bank (test mode)" if is_action else ("email" if job.kind == "fee" else "WhatsApp")
    lvl = ladder.level if ladder else 1
    if skip:
        lvl = 0
        used.append(skip)
    if lvl == 3 and limit is not None and job.money > limit:
        would = f"Over your limit of {fmt(limit, job.currency)}, so it waits for your yes."
    else:
        would = ["Watching only: nothing is drafted for you to send.", "A draft for you to edit, send yourself, or reject.",
                 "Goes to the test outbox when you say yes.", "Goes to the test outbox on its own, because it is under your limit."][lvl]
    text = "\n".join(out) if not is_action else ""
    return Draft(job=job, channel=channel, to=job.who, text=text, action=out[0] if is_action else "", changed_by=_dedupe(used),
                 level=lvl, level_name=LEVELS[lvl], would=would, writer="template", watch_only=lvl == 0)


def _dedupe(lessons: list[Lesson]) -> list[Lesson]:
    seen, out = set(), []
    for lesson in lessons:
        k = (lesson.rule, lesson.value)
        if k not in seen:
            seen.add(k)
            out.append(lesson)
    return out


def number(corrections: list[Correction]) -> list[Correction]:
    return [c.model_copy(update={"at": i}) for i, c in enumerate(corrections)]


def due_soon(days: int) -> timedelta:
    return timedelta(days=days)
