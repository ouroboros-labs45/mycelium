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
from statistics import NormalDist, median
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
    ("Suppliers", "Stock", "Were the items that ran out waiting on a late supplier?"),
    ("Suppliers", "Deadlines", "Were the late jobs waiting on a supplier?"),
    ("Waste", "Stock", "Did waste use up the stock that later ran out?"),
    ("Stock", "Delivery", "Did the late orders wait for an item that was out of stock?"),
    ("Staffing", "Quality", "Do failed checks cluster on short-staffed shifts?"),
    ("Staffing", "Delivery", "Were the late orders due on days with uncovered shifts?"),
    ("Staffing", "Customer replies", "Do unanswered requests pile up on short-staffed days?"),
    ("Staffing", "Follow-ups", "Were the missed follow-ups assigned to someone who was covering another job?"),
    ("Quality", "Waste", "How much of the waste came from work that had to be redone?"),
    ("Quality", "Delivery", "Did the late orders need rework first?"),
    ("Quality", "Deadlines", "Did the late jobs have to be redone?"),
    ("Quality", "Customer replies", "How many open requests are about a fault?"),
    ("Delivery", "Getting paid", "Are the unpaid bills for orders that arrived late?"),
    ("Deadlines", "Getting paid", "Are the unpaid bills for jobs that finished late?"),
    ("Delivery", "Customer replies", "How many open requests ask where an order is?"),
    ("Delivery", "Keeping customers", "Did the customers who left have late orders?"),
    ("Customer replies", "Keeping customers", "Did the customers who left wait long for a reply?"),
    ("Waste", "Costs", "How much of the higher cost is material you threw away?"),
    ("Follow-ups", "Finding customers", "How many enquiries went unanswered in your quiet weeks?"),
    ("Getting paid", "Cash", "Would the tight weeks have been fine if customers had paid on time?"),
    ("Costs", "Cash", "Did the short weeks follow a price rise from a supplier?"),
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
                    check=f"Take the last three times this happened. Did the {source} problem come first each time?"))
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
    dates: Literal["auto", "day first", "month first"] = "auto"
    today: date | None = None        # the owner's own date; the server may be in another time zone


class StepResult(BaseModel):
    step: str
    cases: int
    late: int
    days_added: int          # days of final lateness that entered here and were never recovered
    started: int             # late cases whose surviving delay first appeared here
    typical_days: float | None = None    # middle value of days late, late ones only
    worst_days: int = 0


class Share(BaseModel):
    """On time, out of those finished. For one supplier, customer or month."""
    name: str
    on_time: int
    finished: int
    typical_days: float | None = None


class OpenItem(BaseModel):
    case: str
    due: date
    amount: float | None = None


class Overdue(BaseModel):
    """Past its date and still open, for one customer or supplier."""
    name: str
    count: int
    amount: float | None = None
    days: int                        # how long the oldest one has waited
    items: list[OpenItem]            # oldest first, at most MAX_ITEMS


class Columns(BaseModel):
    """How the owner's headings were read, so a wrong guess is visible."""
    case: str
    step: str = ""
    due: str
    done: str
    who: str = ""
    amount: str = ""
    ignored: list[str] = []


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
    ask_dates: bool = False                 # 03/04/2026 could be two different days
    columns: Columns | None = None
    who: list[Share] = []
    months: list[Share] = []
    overdue: list[Overdue] = []             # who to chase first
    overdue_count: int = 0
    overdue_amount: float | None = None
    not_due_yet: int = 0
    undated: int = 0                        # marked finished without a day
    no_amount: int = 0                      # overdue rows with a blank amount, so the total is a minimum
    currency: str = ""


ROLES = {
    "case": "case order orders job jobs booking invoice bill ticket ref reference id no number po project consignment",
    "step": "step stage task activity phase process",
    "due": "due promised promise expected planned deadline target agreed scheduled eta",
    "done": "done actual completed finished delivered received arrived came paid closed dispatched reached status called returned replied renewed submitted collected cleared settled shipped",
    "who": "supplier vendor customer client buyer cafe driver courier staff worker employee branch dealer school party name tenant student patient guest member parent contractor company",
}
ROLES = {role: set(words.split()) for role, words in ROLES.items()}
STILL_OPEN = {"-", "–", "—", "open", "pending", "not yet", "n/a", "na", "nil", "no", "n", "unpaid", "not paid", "due", "overdue", "waiting", "outstanding"}
CLOSED = {"yes", "y", "paid", "done", "received", "delivered", "arrived", "complete", "completed", "closed", "finished"}   # finished, day unknown
AMOUNT = {"amount", "amt", "total", "value", "balance", "owed", "outstanding", "fee", "fees", "rent"}
NOT_MONEY = {"date", "qty", "quantity", "days", "items", "units", "hours", "orders"}
CURRENCY = {"₹": "₹", "rs": "₹", "rs.": "₹", "inr": "₹", "$": "$", "us$": "$", "usd": "$", "£": "£", "gbp": "£", "€": "€", "eur": "€", "aed": "AED", "sar": "SAR"}
MONEY = re.compile(r"(₹|rs\.?|inr|us\$|\$|usd|£|gbp|€|eur|aed|sar)?\s*(\d{1,3}(?:,\d{2,3})*,\d{3}|\d{1,12})(\.\d{1,2})?\s*(inr|usd|gbp|eur|aed|sar)?(?:/-)?", re.I)
MAX_ITEMS = 8
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()


def _role(heading: str) -> str | None:
    """What a heading most likely means. "Date received" is done, "Order no" is the case, "Order date" is neither.
    "Amount due" is money, not a date."""
    words = set(re.findall(r"[a-z]+", heading.lower()))
    if words & AMOUNT and not words & NOT_MONEY:
        return "amount"
    for role in ("due", "done", "step", "who"):
        if words & ROLES[role]:
            return role
    return "case" if words & ROLES["case"] and "date" not in words else None


def _columns(header: list[str]) -> tuple[dict, list[tuple[str, int, int]], str]:
    """-> (column number for each role, [(step, due column, done column)], error)."""
    roles = defaultdict(list)
    for i, h in enumerate(header):
        if role := _role(h):
            roles[role].append(i)
    if len(roles["case"]) > 1:       # "Order no" beats "Order"
        exact = [i for i in roles["case"] if set(re.findall(r"[a-z]+", header[i].lower())) & {"no", "number", "id", "ref", "case"}]
        roles["case"] = exact[:1] or roles["case"][:1]
    if not roles["done"]:            # "Fees paid" holds yes or no when nothing else says it was paid
        paid = [i for i in roles["amount"] if set(re.findall(r"[a-z]+", header[i].lower())) & {"paid", "received"}]
        roles["done"], roles["amount"] = paid[:1], [i for i in roles["amount"] if i not in paid[:1]]
    if len(roles["amount"]) > 1:     # what is still owed beats the full bill, and both beat what was paid
        def rank(i):
            words = set(re.findall(r"[a-z]+", header[i].lower()))
            return 2 if words & {"paid", "received"} else 0 if words & {"balance", "due", "owed", "outstanding"} else 1
        roles["amount"].sort(key=rank)
    if len(roles["done"]) > 1:       # "Paid on" beats "Status"
        dated = [i for i in roles["done"] if "status" not in header[i].lower()]
        roles["done"] = dated or roles["done"][:1]
    if not roles["due"] or not roles["done"]:
        missing = "the promised or due date" if not roles["due"] else "the date it was done"
        return {}, [], f"Name one column for {missing}, for example “{'Due' if not roles['due'] else 'Done'}”."
    where = {role: ids[0] for role, ids in roles.items() if ids}
    if len(roles["due"]) == len(roles["done"]) == 1:
        return where, [("", roles["due"][0], roles["done"][0])], ""
    # "Parts due, Parts done, Dispatch due, Dispatch done": one pair of columns for each step.
    def stem(i):
        return " ".join(w for w in re.findall(r"[\w&/-]+", header[i]) if w.lower() not in ROLES["due"] | ROLES["done"] | {"date", "on", "by"}).strip()
    done = {stem(i).casefold(): i for i in roles["done"]}
    pairs = [(stem(i), i, done[stem(i).casefold()]) for i in roles["due"] if stem(i) and stem(i).casefold() in done]
    if len(pairs) != len(roles["due"]) or len(pairs) != len(roles["done"]):
        names = ", ".join(f"“{header[i]}”" for i in roles["due"] + roles["done"])
        return {}, [], f"Several columns look like dates: {names}. Keep one due and one done column, or name them in pairs such as “Parts due” and “Parts done”."
    return where, pairs, ""


def _day(raw: str, month_first: bool) -> date:
    raw = re.sub(r"[T ]\d{1,2}:\d{2}(?::\d{2})?(?:\.\d+)?\s*(?:[ap]m)?$", "", raw.strip(), flags=re.I)
    if m := re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", raw):
        return date(*map(int, m.groups()))
    if m := re.fullmatch(r"(\d{1,2})[-/. ]([A-Za-z]{3,9})\.?,?[-/. ](\d{4}|\d{2})", raw):
        return date(_year(m[3]), MONTHS.index(m[2][:3].lower()) + 1, int(m[1]))
    if m := re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})", raw):
        a, b = int(m[1]), int(m[2])
        return date(_year(m[3]), a, b) if month_first else date(_year(m[3]), b, a)
    raise ValueError(raw)


def _money(raw: str) -> tuple[int, str]:
    """-> (hundredths, currency). "1,20,000" and "18,400/-" are fine. "1,50" could be two amounts, so it is refused."""
    m = MONEY.fullmatch(raw.strip())
    if not m or (m[1] and m[4]):
        raise ValueError(raw)
    return int(m[2].replace(",", "")) * 100 + int((m[3] or ".0")[1:].ljust(2, "0")), CURRENCY.get((m[1] or m[4] or "").lower(), "")


def _year(raw: str) -> int:
    return int(raw) + (2000 if len(raw) == 2 else 0)


def _date_order(values: list[str]) -> str:
    """The whole file has one date style. A day above 12 settles it. Otherwise ask."""
    pairs = [(int(m[1]), int(m[2])) for v in values if (m := re.match(r"\s*(\d{1,2})[-/.](\d{1,2})[-/.]\d{2}", v))]
    day, month = any(a > 12 for a, _ in pairs), any(b > 12 for _, b in pairs)
    if day and month:
        return "mixed"
    if not pairs or all(a == b for a, b in pairs):
        return "day first"
    return "day first" if day else "month first" if month else "ask"


class Log(BaseModel):
    cases: dict[str, list[tuple[str, date, date | None]]] = {}
    names: list[str] = []
    errors: list[str] = []
    columns: Columns | None = None
    ask_dates: bool = False
    who: dict[str, list[tuple[date, date]]] = {}
    waiting: list[tuple[str, str, date, int | None]] = []     # (case, who, due, hundredths) not finished yet
    undated: int = 0                                          # marked finished without a day
    currency: str = ""


def table(text: str) -> tuple[list[str], list[tuple[int, list[str]]], str]:
    """-> (headings, [(line number, cells)], error). A title above the headings is skipped."""
    text = text.lstrip("\ufeff").strip(" \r\n")      # keep the tab before an empty last cell
    top = text.split("\n", 5)[:5]
    first = next((line for line in top if re.search("[,\t;]", line)), "")
    rows = csv.reader(io.StringIO(text), strict=True, delimiter="\t" if "\t" in "".join(top) else max(",;", key=first.count))
    try:
        cells = [(rows.line_num, [" ".join(c.split()) for c in row]) for row in rows if any(c.strip() for c in row)]
    except csv.Error as e:
        return [], [], f"Line {rows.line_num}: {e}."
    start = next((i for i, (_, row) in enumerate(cells[:5]) if sum(map(bool, row)) > 1), 0)
    return (cells[start][1] if cells else []), cells[start + 1:], ""


def name_column(header: list[str], body: list[tuple[int, list[str]]], taken: set) -> int | None:
    """No heading we know names the row, so use the first unused column that mostly holds words: Candidate, Property, Pet."""
    for i in range(len(header)):
        cells = [r[i] for _, r in body if i < len(r) and r[i]]
        if i not in taken and cells and sum(bool(re.search(r"[^\W\d_]", c)) for c in cells) > len(cells) / 2:
            return i
    return None


def read_log(text: str, dates: str = "auto") -> Log:
    """Any spreadsheet with a due date and a done date per row. Any error means no analysis."""
    header, body, broken = table(text)
    if broken:
        return Log(errors=[broken])
    out, seen, spelled = Log(), set(), {}
    where, pairs, problem = _columns(header)
    if problem:
        return Log(errors=[problem])
    if len(body) > MAX_ROWS:
        return Log(errors=[f"Use at most {MAX_ROWS:,} rows."])
    if not body:
        return Log(errors=["Add at least one row under the headings."])
    if not {"case", "who"} & set(where):
        if (i := name_column(header, body, {*where.values(), *(i for p in pairs for i in p[1:])})) is not None:
            where["who"] = i
    used = {where.get("case"), where.get("step"), where.get("who"), where.get("amount"), *(i for p in pairs for i in p[1:])}
    named = lambda ids: ", ".join(header[i] for i in ids)
    out.columns = Columns(case=header[where["case"]] if "case" in where else "each row", step=header[where["step"]] if "step" in where else "",
                          due=named(p[1] for p in pairs), done=named(p[2] for p in pairs), who=header[where["who"]] if "who" in where else "",
                          amount=header[where["amount"]] if "amount" in where else "", ignored=[h for i, h in enumerate(header) if h and i not in used])
    errors = [f"Line {n}: expected {len(header)} values, found {len(r)}." for n, r in body if len(r) != len(header)]
    if errors:
        if "amount" in where and any(len(r) > len(header) for _, r in body):
            errors = [*errors[:7], "If an amount has a comma, such as 18,400, paste straight from the spreadsheet or put it in quotes."]
        return Log(errors=errors[:8], columns=out.columns)
    head_words = re.findall(r"[₹$£€]|[a-z]+", header[where["amount"]].lower()) if "amount" in where else []
    money = {CURRENCY[w] for w in head_words if w in CURRENCY}
    style = dates if dates != "auto" else _date_order([r[i] for _, r in body for p in pairs for i in p[1:]])
    if style == "mixed":
        return Log(errors=["Some dates put the day first and others the month first. Use one style, such as 2026-09-03."], columns=out.columns)
    if style == "ask":
        return Log(errors=["Is 03/04 the 3rd of April or March 4th? Choose how your dates are written."], ask_dates=True, columns=out.columns)
    for line, row in body:
        case = row[where["case"]] if "case" in where else f"Row {line}"
        for label, due_at, done_at in pairs:
            step = row[where["step"]] if "step" in where and not label else label or header[done_at]
            due, done = row[due_at], "" if row[done_at].casefold() in STILL_OPEN else row[done_at]
            closed = done.casefold() in CLOSED
            if label and not due and not done:
                continue                      # this order never had that step
            if not case or not step or len(case) > 80 or len(step) > 60:
                errors.append(f"Line {line}: fill in “{out.columns.case}”{' and “' + out.columns.step + '”' if out.columns.step else ''} (up to 80 and 60 characters).")
                continue
            key = step.casefold()
            if (case, key) in seen:
                errors.append(f"Line {line}: {case} already has a “{step}” step." if "step" in where or label else f"Line {line}: {case} is listed twice.")
                continue
            seen.add((case, key))
            try:
                parsed = _day(due, style == "month first"), _day(done, style == "month first") if done and not closed else None
            except (ValueError, IndexError):
                errors.append(f"Line {line}: “{(due or 'blank')[:20]}” to “{(done or 'blank')[:20]}” is not a pair of dates. Only “{header[done_at]}” may be blank.")
                continue
            amount = None
            if "amount" in where and row[where["amount"]]:
                try:
                    amount, symbol = _money(row[where["amount"]])
                    money |= {symbol} - {""}
                except ValueError:
                    errors.append(f"Line {line}: “{row[where['amount']][:20]}” in “{out.columns.amount}” is not an amount we can read. Use a number such as 18400.")
                    continue
            spelled.setdefault(key, step)
            if closed:
                out.undated += 1
                continue
            if not parsed[1]:
                out.waiting.append((case, row[where["who"]][:60] if "who" in where else "", parsed[0], amount))
            out.cases.setdefault(case, []).append((spelled[key], *parsed))
            if parsed[1] and "who" in where and row[where["who"]]:
                out.who.setdefault(row[where["who"]][:60], []).append(parsed)
    out.names = list(spelled.values())
    if len(spelled) > MAX_STEPS:
        errors.append(f"Use at most {MAX_STEPS} different steps.")
    if len(money) > 1:
        errors.append(f"We found {' and '.join(sorted(money))}. Check one currency at a time.")
    out.currency = next(iter(money), "")
    out.errors = errors[:8]
    return out


def tally(name: str, spans: list[tuple[date, date]]) -> Share:
    late = [(done - due).days for due, done in spans if done > due]
    return Share(name=name, on_time=len(spans) - len(late), finished=len(spans), typical_days=median(late) if late else None)


def chase(waiting: list[tuple[str, str, date, int | None]], today: date) -> list[Overdue]:
    """Past due and still open, most money first. Without amounts, the longest wait first."""
    rows = defaultdict(list)
    for case, who, due, amount in waiting:
        if due < today:
            rows[who.casefold() or case].append((due, case, who or case, amount))
    out = []
    for late in rows.values():
        late.sort(key=lambda r: r[:2])
        known = [a for *_, a in late if a is not None]
        out.append(Overdue(name=late[0][2], count=len(late), days=(today - late[0][0]).days, amount=sum(known) / 100 if known else None,
                           items=[OpenItem(case=c, due=d, amount=None if a is None else a / 100) for d, c, _, a in late[:MAX_ITEMS]]))
    return sorted(out, key=lambda o: (-(o.amount or 0), -o.days, o.name))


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
    read = read_log(log.csv, log.dates)
    cases, names = read.cases, read.names
    if read.errors:
        return CaseReport(errors=read.errors, ask_dates=read.ask_dates, columns=read.columns)
    open_rows, parts, finals = 0, [], []
    seen, late_at, started, pairs = Counter(), Counter(), Counter(), defaultdict(list)
    days_at, by_month = defaultdict(list), defaultdict(list)
    for rows in cases.values():
        rows = sorted(rows, key=lambda r: r[1])          # stable: file order breaks ties
        open_rows += sum(done is None for _, _, done in rows)
        lateness = [(s, max(0, (done - due).days) if done else None) for s, due, done in rows]
        for step, days in lateness:
            if days is not None:
                seen[step] += 1
                late_at[step] += days > 0
                if days:
                    days_at[step].append(days)
        for (a, x), (b, y) in zip(lateness, lateness[1:]):
            if x is not None and y is not None:          # never bridge over an unfinished step
                pairs[a, b].append((x > 0, y > 0))
        if any(days is None for _, days in lateness):
            continue                                      # the final lateness is not known yet
        finals.append(lateness[-1][1])
        by_month[rows[-1][1].strftime("%Y-%m")].append(rows[-1][1:])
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
        steps=[StepResult(step=s, cases=seen[s], late=late_at[s], days_added=totals[s], started=started[s],
                          typical_days=median(days_at[s]) if days_at[s] else None, worst_days=max(days_at[s], default=0)) for s in names],
        columns=read.columns, who=sorted((tally(n, v) for n, v in read.who.items()), key=lambda x: (x.finished < 3, x.on_time / x.finished, -x.finished, x.name))[:12],
        months=[tally(m, v) for m, v in sorted(by_month.items())][-12:] if len(by_month) > 1 else [])

    if len(names) <= 1:                                   # with steps, one job is open in several rows at once
        today = log.today or date.today()
        late_open = chase(read.waiting, today)
        amounts = [o.amount for o in late_open if o.amount is not None]
        report.overdue, report.currency = late_open[:12], read.currency
        report.overdue_count = sum(o.count for o in late_open)
        report.overdue_amount = round(sum(amounts), 2) if amounts else None
        report.not_due_yet, report.undated = len(read.waiting) - report.overdue_count, read.undated
        report.no_amount = sum(a is None for _, _, due, a in read.waiting if due < today) if amounts else 0
        if not finals:
            report.message = "Nothing here has a finish date yet, so there is no lateness to measure."
            return report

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
    if len(names) == 1:
        # One date pair per order says how often and who, not where in the work the delay began.
        typical = report.steps[0].typical_days
        report.message = f"{len(late_parts)} of {len(finals)} {'was' if len(late_parts) == 1 else 'were'} late, usually by {typical:g} {'day' if typical == 1 else 'days'}."
        if len(late_parts) >= MIN_LATE and not report.overdue:
            report.message += " Add dates for each step to see where the delay starts."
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
