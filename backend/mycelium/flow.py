"""Where the time goes, from a list that only has the dates things happened.

Most owners never write a promised date. They keep "Ordered, Made, Delivered, Paid". From those dates alone this works
out the usual order of the work, how many days pass between one stage and the next, and which jobs have waited
longer than nearly every finished one. It reports where days pass, never whose fault that is.
"""
from __future__ import annotations

import random
import re
from collections import Counter, defaultdict
from datetime import date
from math import ceil

from pydantic import BaseModel

from .causes import (MAX_ITEMS, MAX_ROWS, MAX_STEPS, STABLE, STILL_OPEN, CaseLog, CaseReport, Columns,
                     _date_order, _day, _role, leader, name_column, table, trace)

MIN_FINISHED = 5                  # fewer finished jobs than this and nothing is singled out
DATE = re.compile(r"\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/. ](?:\d{1,2}|[A-Za-z]{3,9}\.?,?)[-/. ]\d{2,4}")


class Gap(BaseModel):
    source: str
    target: str
    average: float                # over jobs that reached every stage, so the parts add up to the total
    longest: int


class Stuck(BaseModel):
    case: str
    who: str = ""
    since: str                    # the last stage it reached
    waiting_for: str
    days: int
    limit: int                    # 9 of 10 finished jobs took no longer than this


class Flow(BaseModel):
    stages: list[str]
    finished: int                 # jobs that reached every stage
    average_total: float | None = None
    gaps: list[Gap] = []
    slowest: int | None = None    # index in gaps, only when the lead is dependable
    stuck: list[Stuck] = []
    stuck_count: int = 0
    out_of_order: int = 0         # jobs with a later stage dated before an earlier one, left out


class Report(CaseReport):
    flow: Flow | None = None


def _is_date(cell: str) -> bool:
    return bool(DATE.match(cell.strip()))


def _label(heading: str) -> str:
    """"Date ordered" -> "Ordered"."""
    words = [w for w in heading.split() if w.lower().strip(".:") not in {"date", "on", "dt"}]
    text = " ".join(words) or heading
    return (text[:1].upper() + text[1:])[:60]


def _days(n: float) -> str:
    return f"{n:.0f} {'day' if round(n) == 1 else 'days'}"


def _order(cases: list[dict[str, date]], stages: list[str]) -> list[str]:
    """The usual order of the work: a stage goes after those it more often follows. Ties keep the list's own order."""
    before = Counter()
    for c in cases:
        for a in c:
            for b in c:
                before[a, b] += c[a] < c[b]
    after = {s: sum(before[t, s] > before[s, t] for t in stages) for s in stages}
    return sorted(stages, key=lambda s: (after[s], stages.index(s)))


def check(log: CaseLog) -> Report:
    """A list with a due date is checked for lateness. One with only dates is checked for where the time goes."""
    header, body, _ = table(log.csv)
    roles = [_role(h) for h in header]
    if "due" not in roles and body and len(body) <= MAX_ROWS and all(len(r) == len(header) for _, r in body):
        dated = []
        for i, role in enumerate(roles):
            cells = [r[i] for _, r in body if r[i] and r[i].casefold() not in STILL_OPEN]
            if cells and role != "case" and sum(map(_is_date, cells)) >= 0.6 * len(cells):
                dated.append(i)
        long = "step" in roles and "case" in roles and len(dated) == 1
        if long or len(dated) >= 2:
            return time_flow(log, header, roles, body, dated, long)
    return Report(**trace(log).model_dump())


def time_flow(log: CaseLog, header, roles, body, dated: list[int], long: bool) -> Report:
    at = {role: roles.index(role) for role in ("case", "who", "step") if role in roles and roles.index(role) not in dated}
    if not {"case", "who"} & set(at) and (i := name_column(header, body, set(dated))) is not None:
        at["who"] = i
    used = {*dated, *(at[k] for k in at if k != "step" or long)}
    columns = Columns(case=header[at["case"]] if "case" in at else "each row", step=header[at["step"]] if long else "", due="",
                      done=", ".join(header[i] for i in dated), who=header[at["who"]] if "who" in at else "",
                      ignored=[h for i, h in enumerate(header) if h and i not in used])
    style = log.dates if log.dates != "auto" else _date_order([r[i] for _, r in body for i in dated])
    if style == "mixed":
        return Report(errors=["Some dates put the day first and others the month first. Use one style, such as 2026-09-03."], columns=columns)
    if style == "ask":
        return Report(errors=["Is 03/04 the 3rd of April or March 4th? Choose how your dates are written."], ask_dates=True, columns=columns)

    cases, who, names, errors = defaultdict(dict), {}, {}, []
    for line, row in body:
        case = row[at["case"]][:80] if "case" in at else f"Row {line}"
        if not case:
            errors.append(f"Line {line}: “{columns.case}” is blank.")
            continue
        if not long and case in cases:
            errors.append(f"Line {line}: {case} is listed twice.")
            continue
        cases[case]                                        # a job with no dates yet still counts as seen
        if "who" in at:
            who[case] = row[at["who"]][:60]
        for i in dated:
            raw = row[i]
            if not raw or raw.casefold() in STILL_OPEN:
                continue
            stage = row[at["step"]] if long else _label(header[i])
            stage = names.setdefault(stage.casefold(), stage[:60])
            try:
                when = _day(raw, style == "month first")
            except (ValueError, IndexError):
                errors.append(f"Line {line}: “{raw[:20]}” in “{header[i]}” is not a date. Leave it blank if it hasn’t happened yet.")
                continue
            if not stage or stage in cases[case]:
                errors.append(f"Line {line}: {case} already has a “{stage}” date." if stage else f"Line {line}: “{columns.step}” is blank.")
                continue
            cases[case][stage] = when
    if len(names) > MAX_STEPS:
        errors.append(f"Use at most {MAX_STEPS} different stages.")
    if len(names) < 2 and not errors:
        errors.append("Add dates for at least two stages, such as Ordered and Delivered.")
    if errors:
        return Report(errors=errors[:8], columns=columns)

    seen = [c for c in cases.values() if c]
    stages = _order(seen, list(names.values()))
    place = {s: i for i, s in enumerate(stages)}

    def in_order(c):
        days = [c[s] for s in sorted(c, key=place.get)]
        return all(a <= b for a, b in zip(days, days[1:]))
    good = {k: c for k, c in cases.items() if c and in_order(c)}
    full = [c for c in good.values() if len(c) == len(stages)]
    flow = Flow(stages=stages, finished=len(full), out_of_order=len(seen) - len(good))
    report = Report(cases=len(full), columns=columns, flow=flow, open_rows=len(cases) - len(full))
    steps = list(zip(stages, stages[1:]))
    spans = [[(c[b] - c[a]).days for a, b in steps] for c in full]
    if not full:
        report.message = "No job has a date for every stage yet, so there is nothing to measure."
        return report
    flow.average_total = sum(map(sum, spans)) / len(full)
    flow.gaps = [Gap(source=a, target=b, average=sum(s[i] for s in spans) / len(full), longest=max(s[i] for s in spans)) for i, (a, b) in enumerate(steps)]
    first, last = stages[0], stages[-1]
    if len(full) < MIN_FINISHED:
        report.message = f"Only {len(full)} {'job has' if len(full) == 1 else 'jobs have'} reached every stage. Add finished jobs until there are at least {MIN_FINISHED}."
        return report

    # A job is stuck when it has waited longer than 9 of 10 finished jobs took from the same stage to the next.
    today = log.today or date.today()
    stuck = []
    for case, c in good.items():
        reached = max(c, key=place.get)
        i = place[reached]
        if i == len(steps):
            continue
        usual = sorted(s[i] for s in spans)
        limit, waited = usual[ceil(0.9 * len(usual)) - 1], (today - c[reached]).days
        if waited > limit:
            named = who.get(case, "")
            if "case" not in at and named:                # "Asha", not "Row 5 (Asha)"
                case, named = named, ""
            stuck.append(Stuck(case=case, who=named, since=reached, waiting_for=stages[i + 1], days=waited, limit=limit))
    stuck.sort(key=lambda s: (s.limit - s.days, s.case))
    flow.stuck, flow.stuck_count = stuck[:MAX_ITEMS], len(stuck)

    if len(steps) == 1:
        report.message = f"{_days(flow.average_total)} on average, {_days(flow.gaps[0].longest)} at most, from {len(full)} finished jobs."
        return report
    total = Counter({i: sum(s[i] for s in spans) for i in range(len(steps))})
    top = leader(+total)
    if top is None:
        report.message = f"No single stage takes the most time between {first} and {last}."
        return report
    # Would another set of similar jobs point at the same place? Fixed seed: same list, same answer.
    rng, agree = random.Random(7), 0
    for _ in range(300):
        again = Counter()
        for s in rng.choices(spans, k=len(spans)):
            again.update(dict(enumerate(s)))
        agree += leader(+again) == top
    report.stability = agree / 300
    if report.stability < STABLE:
        report.message = f"{steps[top][0]} to {steps[top][1]} took the most days here, but the lead is too small to rely on. Add more jobs."
        return report
    flow.slowest = top
    report.message = f"On average {flow.gaps[top].average:.0f} of the {_days(flow.average_total)} from {first} to {last}."
    return report
