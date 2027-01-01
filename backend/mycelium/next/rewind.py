"""Rewind: replay the owner's own files and show, line by line, what would have been caught.

Three checks, the same ones the live product already has, generalised to any currency:
- late: promised date passed before it arrived (or it still hasn't), from the live date-list check
- unpaid: a bill past its due day, still open or paid late, from the live unpaid-bill check
- fee: charged more than the agreed % of the amount, from the live fee check (integer maths, round half up)
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Literal

from pydantic import BaseModel

from .ingest import Business, FileReport, Row

CatchKind = Literal["late_in", "late_out", "unpaid_in", "unpaid_out", "paid_late", "fee"]
HELPER_FOR: dict[str, str] = {"late_in": "Buying", "late_out": "Customers", "unpaid_in": "Money", "paid_late": "Money",
                              "unpaid_out": "Money", "fee": "Money"}
WORK_FOR: dict[str, str] = {"late_in": "chase a late supplier", "late_out": "tell a customer their order is late",
                            "unpaid_in": "remind someone who owes you", "paid_late": "remind before it's late",
                            "unpaid_out": "pay a bill before a penalty", "fee": "dispute an overcharged fee"}


class Source(BaseModel):
    file: str
    line: int
    cells: list[str]


class Catch(BaseModel):
    id: str
    kind: CatchKind
    helper: str
    who: str
    branch: str = ""
    item: str = ""
    ref: str
    money: int | None = None          # minor units: order value, bill amount, or fee overcharge
    currency: str = ""
    days: int | None = None           # days late / overdue
    promised: date | None = None
    arrived: date | None = None
    still_open: bool = False
    expected_fee: int | None = None
    charged_fee: int | None = None
    rate: float | None = None
    line: str                         # one plain sentence
    source: Source


class Total(BaseModel):
    kind: CatchKind
    count: int
    money: dict[str, int]             # currency -> minor units. Never added across currencies.


class Rewind(BaseModel):
    as_of: date | None
    catches: list[Catch]
    totals: list[Total]
    checked: dict[str, int]           # rows looked at per kind of file
    clean: dict[str, int]             # rows that were fine


def expected_fee(base: int, rate: float) -> int:
    """Round half up, in minor units, exactly as the live fee check (commissionMath.ts) does. rate in percent, up to 3 decimals."""
    milli = round(rate * 1000)             # percent * 1000, exact for up to 3 decimals
    return (base * milli + 50_000) // 100_000


def fmt(minor: int | None, cur: str) -> str:
    if minor is None:
        return ""
    sign = "-" if minor < 0 else ""
    minor = abs(minor)
    whole, cents = divmod(minor, 100)
    body = f"{whole:,}" + (f".{cents:02d}" if cents else "")
    return f"{sign}{cur} {body}".strip()


def _src(f: FileReport, r: Row) -> Source:
    return Source(file=f.name, line=r.line, cells=r.raw[:16])


def check_file(f: FileReport, as_of: date) -> tuple[list[Catch], int]:
    out: list[Catch] = []
    clean = 0
    for r in f.rows:
        cid = f"{f.name}:{r.line}"
        if f.kind == "deliveries":
            kind = "late_in" if f.direction == "in" else "late_out"
            who = r.who or ("supplier" if kind == "late_in" else "customer")
            if r.arrived and r.promised and r.arrived > r.promised:
                days = (r.arrived - r.promised).days
                what = r.item or r.id
                line = (f"{who} delivered {what} {days} day{'s' * (days != 1)} late" if kind == "late_in"
                        else f"{what} reached {who} {days} day{'s' * (days != 1)} late")
                out.append(Catch(id=cid, kind=kind, helper=HELPER_FOR[kind], who=who, branch=r.branch, item=r.item, ref=r.id,
                                 money=r.amount, currency=f.currency, days=days, promised=r.promised, arrived=r.arrived,
                                 line=line + f" (promised {r.promised:%d %b}, came {r.arrived:%d %b}).", source=_src(f, r)))
            elif r.open and r.promised and r.promised < as_of:
                days = (as_of - r.promised).days
                what = r.item or r.id
                out.append(Catch(id=cid, kind=kind, helper=HELPER_FOR[kind], who=who, branch=r.branch, item=r.item, ref=r.id,
                                 money=r.amount, currency=f.currency, days=days, promised=r.promised, still_open=True,
                                 line=f"{what} {'from' if kind == 'late_in' else 'for'} {who} is still not {'in' if kind == 'late_in' else 'delivered'}, {days} day{'s' * (days != 1)} after the promised {r.promised:%d %b}.",
                                 source=_src(f, r)))
            else:
                clean += 1
        elif f.kind == "bills":
            theirs = f.direction == "in"           # they owe us
            who = r.who or ("customer" if theirs else "supplier")
            if r.open and r.promised and r.promised < as_of:
                days = (as_of - r.promised).days
                kind = "unpaid_in" if theirs else "unpaid_out"
                amt = fmt(r.amount, f.currency)
                line = (f"{who} still owes {amt or 'this bill'} on {r.id}, {days} day{'s' * (days != 1)} past due."
                        if theirs else f"You still owe {who} {amt or 'this bill'} on {r.id}, {days} day{'s' * (days != 1)} past due.")
                out.append(Catch(id=cid, kind=kind, helper="Money", who=who, branch=r.branch, ref=r.id, money=r.amount, currency=f.currency,
                                 days=days, promised=r.promised, still_open=True, line=line, source=_src(f, r)))
            elif theirs and r.arrived and r.promised and r.arrived > r.promised:
                days = (r.arrived - r.promised).days
                out.append(Catch(id=cid, kind="paid_late", helper="Money", who=who, branch=r.branch, ref=r.id, money=r.amount,
                                 currency=f.currency, days=days, promised=r.promised, arrived=r.arrived,
                                 line=f"{who} paid {fmt(r.amount, f.currency) or r.id} {days} day{'s' * (days != 1)} late. A reminder on {r.promised:%d %b} might have brought it in sooner.",
                                 source=_src(f, r)))
            else:
                clean += 1
        elif f.kind == "fees":
            rate = r.fee_rate if r.fee_rate is not None else f.agreed_rate
            if rate is None or r.fee_base is None or r.fee_charged is None:
                if f.agreed_rate is None and r.fee_rate is None and any(x.fee_rate is not None for x in f.rows):
                    f.skipped.append(f"Line {r.line}: no agreed % on this row, so it wasn't checked.")
                continue
            exp = expected_fee(r.fee_base, rate)
            diff = r.fee_charged - exp
            if diff > 0:
                who = r.who or f.name.rsplit(".", 1)[0]
                out.append(Catch(id=cid, kind="fee", helper="Money", who=who, branch=r.branch, ref=r.id, money=diff, currency=f.currency,
                                 expected_fee=exp, charged_fee=r.fee_charged, rate=rate, arrived=r.start,
                                 line=f"{who} charged {fmt(r.fee_charged, f.currency)} on {fmt(r.fee_base, f.currency)}. At the agreed {rate:g}% it should be {fmt(exp, f.currency)}, so {fmt(diff, f.currency)} too much.",
                                 source=_src(f, r)))
            else:
                clean += 1
    return out, clean


def rewind(biz: Business) -> Rewind:
    as_of = biz.as_of or date.today()
    catches, checked, clean = [], defaultdict(int), defaultdict(int)
    for f in biz.files:
        found, ok = check_file(f, as_of)
        catches += found
        checked[f.kind] += len(f.rows)
        clean[f.kind] += ok
    sums: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    counts: dict[str, int] = defaultdict(int)
    for c in catches:
        counts[c.kind] += 1
        if c.money is not None:
            sums[c.kind][c.currency] += c.money
    totals = [Total(kind=k, count=counts[k], money=dict(sums[k])) for k in HELPER_FOR if counts[k]]
    catches.sort(key=lambda c: (-(c.money or 0), c.id))
    return Rewind(as_of=as_of, catches=catches, totals=totals, checked=dict(checked), clean=dict(clean))
