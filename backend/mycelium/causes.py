"""How one problem may feed another. Three separate levels of evidence, never merged:

- stated:   the owner's own sentence joins two problems ("... because ...").
- possible: a common dependency between two teams the owner mentioned. A question to check, not a finding.
- records:  dated steps show where lateness entered each case and whether it travels to the next step.

None of these proves a cause. A shared cause can make two steps late together, so results say "follows".
Nothing here writes to a company.
"""
from __future__ import annotations

import csv
import io
import random
import re
from collections import Counter, defaultdict
from datetime import date
from math import sqrt
from statistics import NormalDist
from typing import Literal

from pydantic import BaseModel, Field

MAX_ROWS, MAX_STEPS = 1500, 12
MIN_LATE, MIN_GROUP = 5, 5   # fewer than this and we decline to answer
STABLE = 0.9                 # the same first step must lead in 90% of resamples


class Link(BaseModel):
    source: str
    target: str
    basis: Literal["stated", "possible"]
    evidence: str = ""       # the owner's words, only for stated links
    check: str               # what record would settle it


# (upstream, downstream, what to compare). Kept acyclic; a test enforces that.
POSSIBLE = (
    ("Supplier coordination", "Inventory", "Were the items that ran out waiting on a late supplier receipt?"),
    ("Supplier coordination", "Project delivery", "Did the missed milestones wait on something a supplier owed you?"),
    ("Resource use", "Inventory", "Did waste use up the stock that later ran out?"),
    ("Inventory", "Delivery", "Did the late orders wait for an item that was out of stock?"),
    ("Staffing", "Quality", "Do failed checks cluster on short-staffed shifts?"),
    ("Staffing", "Delivery", "Were the late orders due on days with uncovered shifts?"),
    ("Staffing", "Customer support", "Do unanswered requests pile up on short-staffed days?"),
    ("Staffing", "Sales follow-up", "Were the missed follow-ups assigned to someone who was covering another job?"),
    ("Quality", "Resource use", "How much of the discarded material came from failed checks?"),
    ("Quality", "Delivery", "Did the late orders need rework first?"),
    ("Quality", "Project delivery", "Did the missed milestones include rework?"),
    ("Quality", "Customer support", "How many open requests are about a fault?"),
    ("Delivery", "Receivables", "Are the unpaid invoices for orders that arrived late?"),
    ("Project delivery", "Receivables", "Are the unpaid invoices tied to a missed milestone?"),
    ("Delivery", "Customer support", "How many open requests ask where an order is?"),
    ("Delivery", "Retention", "Did the customers who left have late orders?"),
    ("Customer support", "Retention", "Did the customers who left wait long for a reply?"),
)

# "A so B" reads cause first; "B because A" reads cause last.
FORWARD = re.compile(r",?\s+(?:so(?! that| much| many| far)|and so|which (?:then )?(?:causes?|means|leads to|results in|delays)"
                     r"|causes?|causing|leads? to|leading to|results? in|resulting in|that['’]s why|therefore)\s+", re.I)
BACKWARD = re.compile(r",?\s+(?:because(?: of)?|due to|caused by|as a result of|thanks to)\s+", re.I)
LEADING = re.compile(r"^(?:because(?: of)?|due to|as a result of)\s+([^,]+),\s*(.+)$", re.I)


def stated_links(sentences: list[str], find, blocked: re.Pattern) -> list[Link]:
    """``find(text)`` returns team names in reading order. Negated or hypothetical sentences are skipped whole."""
    out: dict[tuple[str, str], Link] = {}
    for sentence in sentences:
        if blocked.search(sentence):
            continue
        pairs = []
        if lead := LEADING.match(sentence):
            pairs.append(lead.groups())
        else:
            for pattern, cause_first in ((FORWARD, True), (BACKWARD, False)):
                for m in pattern.finditer(sentence):
                    left, right = sentence[:m.start()], sentence[m.end():]
                    pairs.append((left, right) if cause_first else (right, left))
        for cause, effect in pairs:
            # The nearest named problem on each side of the joining word.
            before_effect = sentence.find(cause) < sentence.find(effect)
            a, b = find(cause), find(effect)
            if not a or not b:
                continue
            source, target = (a[-1], b[0]) if before_effect else (a[0], b[-1])
            if source != target:
                out.setdefault((source, target), Link(
                    source=source, target=target, basis="stated", evidence=sentence,
                    check=f"Pick three recent {target} cases. Did a {source} problem come first each time?"))
    return list(out.values())


def link_up(teams: list[str], stated: list[Link]) -> list[Link]:
    """Stated links plus common dependencies between teams that were both mentioned."""
    links = [s for s in stated if s.source in teams and s.target in teams]
    known = {(s.source, s.target) for s in links}
    for a, b, check in POSSIBLE:
        # The owner's direction wins over ours.
        if a in teams and b in teams and (a, b) not in known and (b, a) not in known:
            links.append(Link(source=a, target=b, basis="possible", check=check))
    return links


def start_here(links: list[Link]) -> tuple[str, list[str]] | None:
    """The team nothing else feeds that reaches the most others. None on a loop or a tie."""
    after = defaultdict(set)
    for link in links:
        after[link.source].add(link.target)
    fed = {link.target for link in links}
    reach = {}
    for team in after:
        if team in fed:
            continue
        seen, todo = [], sorted(after[team])
        while todo:
            t = todo.pop(0)
            if t not in seen:
                seen.append(t)
                todo += sorted(after.get(t, ()))
        reach[team] = seen
    best = sorted(reach, key=lambda t: -len(reach[t]))
    if not best or (len(best) > 1 and len(reach[best[0]]) == len(reach[best[1]])):
        return None
    return best[0], reach[best[0]]


# ------------------------------------------------------------------ dated records
class CaseLog(BaseModel):
    csv: str = Field(min_length=1, max_length=48_000)


class StepResult(BaseModel):
    step: str
    cases: int
    late: int
    days_added: int          # days of final lateness that entered here and were never recovered
    started: int             # late cases whose surviving delay first appeared here


class Handoff(BaseModel):
    source: str
    target: str
    cases: int
    late_after_late: tuple[int, int]        # (late at target, cases) when the source was late
    late_after_on_time: tuple[int, int]
    low: float | None = None                # interval for the difference in rates
    high: float | None = None
    verdict: Literal["follows", "no clear link", "not enough records"]


class CaseReport(BaseModel):
    errors: list[str] = []
    cases: int = 0
    finished_late: int = 0
    days_late: int = 0
    open_rows: int = 0
    steps: list[StepResult] = []
    handoffs: list[Handoff] = []
    first_step: str | None = None
    stability: float | None = None          # share of resamples that agree on first_step
    most_often_late: str | None = None
    message: str = ""


def read_log(text: str):
    """-> ({case: [(step, due, done or None)]}, names in file order, errors). Any error means no analysis."""
    rows = csv.reader(io.StringIO(text.lstrip("\ufeff").strip()), strict=True)
    cases: dict[str, list] = defaultdict(list)
    names: dict[str, str] = {}
    errors, seen = [], set()
    try:
        header = [h.strip().lower() for h in next(rows, [])]
        if header != ["case", "step", "due", "done"]:
            return {}, [], ["Start with this header: case,step,due,done"]
        for count, row in enumerate(rows, 1):
            line = rows.line_num
            if not any(c.strip() for c in row):
                continue
            if count > MAX_ROWS:
                return {}, [], [f"Use at most {MAX_ROWS:,} rows."]
            if len(row) != 4:
                errors.append(f"Line {line}: expected 4 values, found {len(row)}.")
                continue
            case, step, due, done = (" ".join(c.split()) for c in row)
            if not case or not step or len(case) > 80 or len(step) > 60:
                errors.append(f"Line {line}: add a case and a step (up to 80 and 60 characters).")
                continue
            key = step.casefold()
            if (case, key) in seen:
                errors.append(f"Line {line}: {case} already has a “{step}” step.")
                continue
            seen.add((case, key))
            try:
                if not all(re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) for d in (due, done) if d) or not due:
                    raise ValueError
                parsed = date.fromisoformat(due), date.fromisoformat(done) if done else None
            except ValueError:
                errors.append(f"Line {line}: write dates as YYYY-MM-DD. Only “done” may be blank.")
                continue
            names.setdefault(key, step)
            cases[case].append((names[key], *parsed))
    except csv.Error as e:
        return {}, [], [f"Line {rows.line_num}: {e}."]
    if len(names) > MAX_STEPS:
        errors.append(f"Use at most {MAX_STEPS} different steps.")
    if not cases and not errors:
        errors.append("Add at least one row under the header.")
    return dict(cases), list(names.values()), errors[:8]


def attribute(late: list[tuple[str, int]]) -> dict[str, int]:
    """Split a case's final lateness between its steps. Days that were recovered later are not counted.

    Each day of final lateness belongs to the last step that pushed the case past that day, so the parts
    always add up to the final lateness exactly.
    """
    open_days: list[str] = []
    for step, days in late:
        del open_days[days:]
        open_days += [step] * (days - len(open_days))
    return dict(Counter(open_days))


def wilson(hits: int, n: int, z: float) -> tuple[float, float]:
    p, d = hits / n, 1 + z * z / n
    mid, half = p + z * z / (2 * n), z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (mid - half) / d, (mid + half) / d


def rate_gap(h1: int, n1: int, h2: int, n2: int, z: float) -> tuple[float, float]:
    """Newcombe (1998) score interval for a difference between two independent rates."""
    p1, p2 = h1 / n1, h2 / n2
    (l1, u1), (l2, u2) = wilson(h1, n1, z), wilson(h2, n2, z)
    return (p1 - p2 - sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2),
            p1 - p2 + sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2))


def leader(totals: Counter) -> str | None:
    top = totals.most_common(2)
    return None if not top or (len(top) > 1 and top[0][1] == top[1][1]) else top[0][0]


def trace(log: CaseLog, resamples: int = 300) -> CaseReport:
    cases, names, errors = read_log(log.csv)
    if errors:
        return CaseReport(errors=errors)
    open_rows, parts, finals = 0, [], []
    seen, late_at, started, pairs = Counter(), Counter(), Counter(), defaultdict(list)
    for rows in cases.values():
        rows = sorted(rows, key=lambda r: r[1])          # stable: file order breaks ties
        open_rows += sum(done is None for _, _, done in rows)
        lateness = [(s, max(0, (done - due).days) if done else None) for s, due, done in rows]
        for step, days in lateness:
            if days is not None:
                seen[step] += 1
                late_at[step] += days > 0
        for (a, x), (b, y) in zip(lateness, lateness[1:]):
            if x is not None and y is not None:          # never bridge over an unfinished step
                pairs[a, b].append((x > 0, y > 0))
        if any(days is None for _, days in lateness):
            continue                                      # the final lateness is not known yet
        finals.append(lateness[-1][1])
        share = attribute(lateness)
        parts.append(share)
        if share:
            started[next(s for s, _ in lateness if s in share)] += 1

    totals = Counter()
    for p in parts:
        totals.update(p)
    late_parts = [p for p in parts if p]
    report = CaseReport(
        cases=len(finals), finished_late=len(late_parts), days_late=sum(finals), open_rows=open_rows,
        most_often_late=leader(+late_at),
        steps=[StepResult(step=s, cases=seen[s], late=late_at[s], days_added=totals[s], started=started[s]) for s in names])

    ready = {k: v for k, v in pairs.items()
             if min(sum(x for x, _ in v), sum(not x for x, _ in v)) >= MIN_GROUP}
    z = NormalDist().inv_cdf(1 - 0.05 / (2 * max(1, len(ready))))   # several links tested: widen each interval
    for (a, b), v in pairs.items():
        n1, n2 = sum(x for x, _ in v), sum(not x for x, _ in v)
        h1, h2 = sum(x and y for x, y in v), sum(y and not x for x, y in v)
        low = high = None
        verdict = "not enough records"
        if (a, b) in ready:
            low, high = rate_gap(h1, n1, h2, n2, z)
            verdict = "follows" if low > 0 else "no clear link"
        report.handoffs.append(Handoff(source=a, target=b, cases=len(v), late_after_late=(h1, n1),
                                       late_after_on_time=(h2, n2), low=low, high=high, verdict=verdict))

    if not late_parts:
        report.message = "No finished case ended late, so there is no delay to trace."
        return report
    if len(late_parts) < MIN_LATE:
        report.message = f"Only {len(late_parts)} finished cases ended late. Add records until there are at least {MIN_LATE}."
        return report
    top = leader(totals)
    if top is None:
        report.message = "Two steps added the same number of days. Add more records before choosing one."
        return report
    # Would another set of similar cases point at the same step? Fixed seed: same file, same answer.
    rng, agree = random.Random(7), 0
    for _ in range(resamples):
        again = Counter()
        for p in rng.choices(late_parts, k=len(late_parts)):
            again.update(p)
        agree += leader(again) == top
    report.stability = agree / resamples
    if report.stability < STABLE:
        report.message = f"{top} added the most days here, but the lead is too small to rely on. Add more records."
        return report
    report.first_step = top
    report.message = f"{totals[top]} of {report.days_late} late days first entered at {top} and were never recovered."
    return report
