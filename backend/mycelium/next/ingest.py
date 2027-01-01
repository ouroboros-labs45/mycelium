"""Read any business's CSVs: work out what each column means, the currency and the date style, and ask when unsure.

Reuses the table reader and date parser from ``causes.py`` (the live date-list check). Money is kept in integer
minor units (cents, paise, fils) so totals are exact.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from ..causes import MONTHS, _date_order, _day, table

MAX_FILES, MAX_ROWS_PER_FILE, MAX_BYTES = 8, 6000, 3_000_000

Role = Literal["id", "who", "staff", "item", "branch", "amount", "start", "promised", "arrived",
               "fee_base", "fee_charged", "fee_rate", "link", "status"]
Kind = Literal["deliveries", "bills", "fees", "unknown"]

# Symbols and words -> ISO code. Any other three-letter code in capitals is taken as written.
SYMBOLS = {"₹": "INR", "rs": "INR", "rs.": "INR", "inr": "INR", "us$": "USD", "$": "USD", "usd": "USD", "£": "GBP", "gbp": "GBP",
           "€": "EUR", "eur": "EUR", "aed": "AED", "dhs": "AED", "dh": "AED", "د.إ": "AED", "sar": "SAR", "ksh": "KES", "kes": "KES",
           "₦": "NGN", "ngn": "NGN", "¥": "JPY", "jpy": "JPY", "rm": "MYR", "myr": "MYR", "pkr": "PKR", "bdt": "BDT", "৳": "BDT",
           "zar": "ZAR", "r": "ZAR", "sgd": "SGD", "s$": "SGD", "aud": "AUD", "a$": "AUD", "cad": "CAD", "c$": "CAD", "egp": "EGP",
           "qar": "QAR", "omr": "OMR", "kwd": "KWD", "bhd": "BHD", "lkr": "LKR", "npr": "NPR", "php": "PHP", "₱": "PHP", "idr": "IDR",
           "rp": "IDR", "thb": "THB", "฿": "THB", "ghs": "GHS", "₵": "GHS", "ugx": "UGX", "tzs": "TZS", "try": "TRY", "₺": "TRY"}
ZERO_DECIMALS = {"JPY", "UGX", "IDR", "KWD_"}   # KWD has 3 decimals; we keep 2 for display and say so nowhere else
CUR_TOKEN = "|".join(sorted((re.escape(k) for k in SYMBOLS), key=len, reverse=True))
MONEY_CELL = re.compile(rf"^\s*(?P<pre>{CUR_TOKEN}|[A-Z]{{3}})?\s*(?P<neg>-)?\s*(?P<num>\d[\d,.' ]*)\s*(?P<post>{CUR_TOKEN}|[A-Z]{{3}})?\s*(?:/-)?\s*$", re.I)

STILL_OPEN = {"", "-", "–", "—", "open", "pending", "not yet", "n/a", "na", "nil", "no", "n", "unpaid", "not paid", "due",
              "overdue", "waiting", "outstanding", "tbc", "?"}
CLOSED_NO_DAY = {"yes", "y", "paid", "done", "received", "delivered", "arrived", "complete", "completed", "closed", "finished"}

WORDS = {
    "link": {"inbound", "linked", "parent"},
    "fee_rate": {"agreed", "rate", "%", "pct", "percent", "commission%"},
    "fee_charged": {"fee", "fees", "charged", "commission", "mdr", "charge"},
    "promised": {"due", "promised", "promise", "expected", "planned", "deadline", "target", "eta", "scheduled", "by"},
    "arrived": {"arrived", "received", "came", "delivered", "returned", "paid", "done", "completed", "closed", "settled",
                "collected", "actual", "shipped", "cleared"},
    "start": {"ordered", "order", "invoice", "invoiced", "date", "raised", "issued", "created", "booked", "sale"},
    "amount": {"amount", "amt", "cost", "value", "total", "price", "sale", "sales", "invoice", "balance", "owed", "bill", "paid", "worth"},
    "who": {"supplier", "vendor", "customer", "client", "retailer", "buyer", "carrier", "provider", "tenant", "patient", "student",
            "party", "dealer", "shop", "store", "payer", "debtor", "creditor", "courier", "merchant", "member", "guest", "landlord"},
    "staff": {"technician", "staff", "employee", "rep", "driver", "agent", "worker", "assigned", "owner", "salesperson"},
    "branch": {"branch", "outlet", "location", "site", "depot", "region", "warehouse", "city"},
    "item": {"item", "part", "sku", "product", "appliance", "goods", "description", "service", "material", "article"},
    "id": {"no", "id", "ref", "txn", "number", "#", "po", "order", "job", "invoice", "shipment", "receipt", "ticket", "case", "transaction", "reference"},
    "status": {"status", "state"},
}
THEY_OWE_US = {"customer", "client", "retailer", "buyer", "tenant", "patient", "student", "member", "guest", "debtor", "payer", "shop"}
WE_OWE_THEM = {"supplier", "vendor", "landlord", "creditor", "carrier", "provider"}
ROLE_NAMES = {"id": "the row's number or reference", "who": "who the other side is", "staff": "who on your team did it",
              "item": "what it was", "branch": "which branch", "amount": "money", "start": "the day it started",
              "promised": "the promised or due date", "arrived": "the day it really happened", "fee_base": "the amount the fee is taken on",
              "fee_charged": "the fee they charged", "fee_rate": "the agreed fee %", "link": "a reference to another file's row",
              "status": "a status word"}


class Column(BaseModel):
    index: int
    heading: str
    role: Role | None = None
    how: Literal["heading", "owner", "guess", "none"] = "none"


class Question(BaseModel):
    id: str                   # answer key, e.g. "wallet.csv:rate"
    file: str
    text: str
    options: list[str] = []
    default: str = ""
    why: str = ""


class Row(BaseModel):
    file: str
    line: int
    id: str = ""
    who: str = ""
    staff: str = ""
    item: str = ""
    branch: str = ""
    link: str = ""
    amount: int | None = None        # minor units
    fee_base: int | None = None
    fee_charged: int | None = None
    fee_rate: float | None = None    # percent
    start: date | None = None
    promised: date | None = None
    arrived: date | None = None
    open: bool = False
    done_no_day: bool = False
    raw: list[str] = []


class FileReport(BaseModel):
    name: str
    kind: Kind = "unknown"
    direction: Literal["in", "out", ""] = ""    # deliveries: in = suppliers to us. bills: in = they owe us
    headings: list[str] = []
    columns: list[Column] = []
    rows: list[Row] = []
    row_count: int = 0
    currency: str = ""
    currency_how: Literal["heading", "cells", "owner", "other files", ""] = ""
    date_style: str = ""
    agreed_rate: float | None = None
    questions: list[Question] = []
    errors: list[str] = []
    skipped: list[str] = []         # "Line 14: ..." rows we could not read, said out loud


class Business(BaseModel):
    files: list[FileReport] = []
    as_of: date | None = None
    currency: str = ""
    questions: list[Question] = []
    errors: list[str] = []


# ---------- small parsers ----------

def words_of(heading: str) -> set[str]:
    h = heading.lower().replace("%", " % ").replace("#", " # ")
    return set(re.findall(r"[a-z]+|%|#|[₹£€¥₦₱฿₵₺৳$]", h))


def heading_currency(heading: str) -> str:
    h = heading.lower()
    for tok in sorted(SYMBOLS, key=len, reverse=True):
        if len(tok) <= 2 and tok.isalpha():
            if re.search(rf"\(\s*{re.escape(tok)}\s*\)", h):   # "(R)", "(Rs)" only when in brackets
                return SYMBOLS[tok]
            continue
        if re.search(rf"(?<![a-z]){re.escape(tok)}(?![a-z])", h):
            return SYMBOLS[tok]
    m = re.search(r"\(([A-Z]{3})\)|\b([A-Z]{3})\b", heading)
    code = m and (m[1] or m[2])
    return code if code and code not in {"PO", "SKU", "VAT", "GST", "ETA", "REF", "QTY", "DUE", "NO"} and len(code) == 3 else ""


def parse_money(raw: str) -> tuple[int, str]:
    """-> (minor units, ISO code or ""). Reads 1,234.56 / 1.234,56 / 1 234,56 / 18,400/- / KSh 500 / 250 AED.
    Raises ValueError for anything else, including "1,50" (could be two amounts or one and a half)."""
    m = MONEY_CELL.match(raw or "")
    if not m or (m["pre"] and m["post"]):
        raise ValueError(raw)
    cur = (m["pre"] or m["post"] or "")
    code = SYMBOLS.get(cur.lower(), cur.upper() if re.fullmatch(r"[A-Za-z]{3}", cur) else "")
    num = m["num"].strip().replace("'", "").replace(" ", "")
    if re.fullmatch(r"\d+", num):
        whole, frac = num, ""
    elif re.fullmatch(r"\d+[.,]\d{1,2}", num):
        whole, frac = re.split(r"[.,]", num)
    elif re.fullmatch(r"\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?", num) or re.fullmatch(r"\d{1,2}(?:,\d{2})+,\d{3}(?:\.\d{1,2})?", num):
        whole, _, frac = num.replace(",", "").partition(".")
    elif re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?", num):
        whole, _, frac = num.replace(".", "").partition(",")
    else:
        raise ValueError(raw)
    if len(whole) > 13:
        raise ValueError(raw)
    value = int(whole) * 100 + int(frac.ljust(2, "0") or 0)
    return (-value if m["neg"] else value), code


def parse_percent(raw: str) -> float:
    m = re.fullmatch(r"\s*(\d{1,3}(?:[.,]\d{1,3})?)\s*%?\s*", raw or "")
    if not m:
        raise ValueError(raw)
    v = float(m[1].replace(",", "."))
    if v > 100:
        raise ValueError(raw)
    return v


WORD_DATE = re.compile(r"([A-Za-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})")


def parse_date(raw: str, month_first: bool) -> date:
    raw = raw.strip()
    try:
        return _day(raw, month_first)
    except (ValueError, IndexError):
        pass
    if m := WORD_DATE.fullmatch(raw):                       # Nov 3, 2026
        return date(int(m[3]), MONTHS.index(m[1][:3].lower()) + 1, int(m[2]))
    if m := re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,9})\.?,?\s+(\d{4})", raw):   # 3 November 2026
        return date(int(m[3]), MONTHS.index(m[2][:3].lower()) + 1, int(m[1]))
    if m := re.fullmatch(r"(\d{4})(\d{2})(\d{2})", raw):    # 20261103
        return date(int(m[1]), int(m[2]), int(m[3]))
    try:
        return datetime.fromisoformat(raw).date()
    except ValueError:
        raise ValueError(raw) from None


def looks_like_date(cell: str) -> bool:
    c = cell.strip()
    return bool(re.fullmatch(r"\d{4}[-/.]\d{1,2}[-/.]\d{1,2}(?:[T ].*)?|\d{1,2}[-/. ][A-Za-z]{3,9}\.?,?[-/. ]\d{2,4}|\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}", c)
                or WORD_DATE.fullmatch(c))


def looks_like_money(cell: str) -> bool:
    try:
        parse_money(cell)
        return not looks_like_date(cell)
    except ValueError:
        return False


# ---------- column roles ----------

def guess_role(heading: str) -> Role | None:
    """What a heading most likely means, from its words alone."""
    w = words_of(heading)
    if not w:
        return None
    if (w & WORDS["link"] and w & {"po", "order", "ref", "id"}) or w == {"part", "po"}:
        return "link"
    if w & {"agreed", "rate", "pct", "percent"} or "%" in w:
        return "fee_rate"
    if w & WORDS["fee_charged"]:
        return "fee_charged"
    if w & WORDS["status"]:
        return "status"
    if heading.lower().strip() in {"pay by", "pay before", "due", "due date", "promised", "expected", "eta"}:
        return "promised"
    has_cur = bool(heading_currency(heading))
    dateish = w & {"date", "on", "day", "when"}
    if w & (WORDS["promised"] - {"by"}) and not (w & WORDS["amount"] and not dateish and "due" not in w):
        if w & {"amount", "balance", "owed"} and not dateish:
            return "amount"
        return "promised"
    if w & WORDS["arrived"] and (dateish or len(w) <= 2) and not has_cur and not w & {"amount", "value", "total", "cost"}:
        return "arrived"
    if w & WORDS["amount"] and (has_cur or not dateish) and not w & {"no", "number", "id", "ref", "#"}:
        if "invoice" in w and not has_cur and not w & {"amount", "value", "total"}:
            return "id"
        return "amount"
    if has_cur:
        return "amount"
    if w & WORDS["start"] and (dateish or w & {"ordered", "invoiced", "raised", "issued", "created", "booked"}):
        return "start"
    if w & WORDS["branch"]:
        return "branch"
    if w & WORDS["who"]:
        return "who"
    if w & WORDS["staff"]:
        return "staff"
    if w & WORDS["item"]:
        return "item"
    if w & WORDS["id"]:
        return "id"
    if w == {"date"} or w == {"day"}:
        return "start"
    return None


def assign_roles(headings: list[str], body: list[list[str]], answers: dict[str, str], file: str) -> tuple[list[Column], list[Question]]:
    cols, questions = [], []
    for i, h in enumerate(headings):
        key = f"{file}:col:{h}"
        if key in answers:
            role = answers[key] if answers[key] in ROLE_NAMES else None
            cols.append(Column(index=i, heading=h, role=role, how="owner"))
            continue
        role = guess_role(h)
        cols.append(Column(index=i, heading=h, role=role, how="heading" if role else "none"))
    roles = [c.role for c in cols]
    # A fee file: the plain amount is what the fee is taken on.
    if "fee_charged" in roles:
        for c in cols:
            if c.role == "amount":
                c.role = "fee_base"
    # Keep one column per single-valued role; a second one becomes a question.
    seen: dict[str, Column] = {}
    for c in cols:
        if c.role is None or c.how == "owner":
            continue
        if c.role in seen:
            first = seen[c.role]
            if c.role in ("promised", "arrived", "amount") :
                questions.append(Question(id=f"{file}:col:{c.heading}", file=file,
                                          text=f"“{first.heading}” and “{c.heading}” both look like {ROLE_NAMES[c.role]}. What is “{c.heading}”?",
                                          options=[*ROLE_NAMES.keys(), "ignore"], default="ignore",
                                          why="Two columns can't both be the same thing, so the second one waits for you."))
            c.role, c.how = None, "none"
        else:
            seen[c.role] = c
    # A column with no role that is mostly dates or money: ask rather than drop it silently.
    for c in cols:
        if c.role is not None or c.how == "owner" or not c.heading.strip():
            continue
        cells = [r[c.index] for r in body[:200] if c.index < len(r) and r[c.index].strip()]
        if not cells:
            continue
        if sum(map(looks_like_date, cells)) > len(cells) * .8:
            questions.append(Question(id=f"{file}:col:{c.heading}", file=file, text=f"“{c.heading}” holds dates. Which date is it?",
                                      options=["promised", "arrived", "start", "ignore"], default="ignore",
                                      why="We only use a date once we know what it means."))
        elif sum(map(looks_like_money, cells)) > len(cells) * .8 and not all(re.fullmatch(r"\d{1,4}", x) for x in cells):
            questions.append(Question(id=f"{file}:col:{c.heading}", file=file, text=f"“{c.heading}” holds numbers. Is it money?",
                                      options=["amount", "ignore"], default="ignore", why="Counts and money look the same in a spreadsheet."))
    return cols, questions


# ---------- one file ----------

def read_file(name: str, text: str, answers: dict[str, str]) -> FileReport:
    rep = FileReport(name=name)
    if len(text) > MAX_BYTES:
        rep.errors.append(f"{name} is over 3 MB. Split it by month.")
        return rep
    headings, body, broken = table(text)
    if broken:
        rep.errors.append(broken)
        return rep
    rep.headings = headings
    cells = [r for _, r in body]
    if not headings or not body:
        rep.errors.append("No rows under the headings.")
        return rep
    if len(body) > MAX_ROWS_PER_FILE:
        rep.errors.append(f"Only the first {MAX_ROWS_PER_FILE:,} rows were read.")
        body = body[:MAX_ROWS_PER_FILE]
    rep.columns, rep.questions = assign_roles(headings, cells, answers, name)
    where = {c.role: c.index for c in rep.columns if c.role}

    # What kind of file is it?
    kind_answer = answers.get(f"{name}:kind")
    if kind_answer in ("deliveries", "bills", "fees"):
        rep.kind = kind_answer
    elif "fee_charged" in where and ("fee_base" in where or "amount" in where):
        rep.kind = "fees"
    elif "promised" in where and "arrived" in where:
        money_words = words_of(headings[where["arrived"]]) | words_of(headings[where["promised"]])
        rep.kind = "bills" if money_words & {"paid", "pay", "settled", "cleared", "collected"} else "deliveries"
    else:
        rep.kind = "unknown"
        missing = [ROLE_NAMES[r] for r in ("promised", "arrived") if r not in where]
        rep.questions.append(Question(id=f"{name}:kind", file=name, text=f"What is {name}? We couldn't find {' or '.join(missing) or 'a fee column'}.",
                                      options=["deliveries", "bills", "fees", "ignore"], default="ignore",
                                      why="Rewind needs a promised and a real date per row, or an amount and the fee charged on it."))
        return rep

    # Direction: who is on the other side?
    who_words = words_of(headings[where["who"]]) if "who" in where else set()
    d_answer = answers.get(f"{name}:direction")
    if d_answer in ("in", "out"):
        rep.direction = d_answer
    elif rep.kind == "deliveries":
        rep.direction = "in" if who_words & WE_OWE_THEM else "out" if who_words & THEY_OWE_US else ""
    elif rep.kind == "bills":
        rep.direction = "in" if who_words & THEY_OWE_US else "out" if who_words & WE_OWE_THEM else ""
    if rep.kind in ("deliveries", "bills") and not rep.direction:
        q = ("Is this what suppliers deliver to you, or what you deliver to customers?" if rep.kind == "deliveries"
             else "Is this money people owe you, or bills you have to pay?")
        rep.questions.append(Question(id=f"{name}:direction", file=name, text=q, options=["in", "out"],
                                      default="in" if rep.kind == "bills" else "out",
                                      why="It decides who the helper writes to."))
        rep.direction = "in" if rep.kind == "bills" else "out"

    # Date style, for the whole file, as the live date check does.
    date_cols = [where[r] for r in ("start", "promised", "arrived") if r in where]
    style = answers.get(f"{name}:dates", "auto")
    if style not in ("day first", "month first"):
        style = _date_order([r[i] for r in cells for i in date_cols if i < len(r)])
        if style == "ask":
            rep.questions.append(Question(id=f"{name}:dates", file=name, text="Is 03/04 the 3rd of April or March 4th in this file?",
                                          options=["day first", "month first"], default="day first",
                                          why="No day in the file is above 12, so both readings work."))
            style = "day first"
        elif style == "mixed":
            rep.errors.append("Some dates put the day first and others the month first. Use one style, such as 2026-09-03.")
            return rep
    rep.date_style = style
    month_first = style == "month first"

    # Currency: heading, then cells, then the owner.
    money_cols = [where[r] for r in ("amount", "fee_base", "fee_charged") if r in where]
    cur = next((c for i in money_cols if (c := heading_currency(headings[i]))), "")
    rep.currency_how = "heading" if cur else ""
    cell_codes: set[str] = set()

    # Agreed fee rate.
    if rep.kind == "fees" and "fee_rate" not in where:
        ans = answers.get(f"{name}:rate")
        try:
            rep.agreed_rate = parse_percent(ans) if ans else None
        except ValueError:
            rep.agreed_rate = None
        if rep.agreed_rate is None:
            rep.questions.append(Question(id=f"{name}:rate", file=name, text=f"What fee % did you agree for {name}? For example 2.5",
                                          options=[], default="",
                                          why="Without the agreed rate we can't say a fee is too high."))

    for line, r in body:
        if len(r) < len(headings):
            r = r + [""] * (len(headings) - len(r))
        get = lambda role: r[where[role]].strip() if role in where and where[role] < len(r) else ""
        row = Row(file=name, line=line, raw=r, id=get("id"), who=(get("who") or answers.get(f"{name}:who", ""))[:60], staff=get("staff")[:60],
                  item=get("item")[:60], branch=get("branch")[:40], link=get("link")[:40])
        try:
            for role in ("amount", "fee_base", "fee_charged"):
                if v := get(role):
                    minor, code = parse_money(v)
                    setattr(row, role, minor)
                    if code:
                        cell_codes.add(code)
            if v := get("fee_rate"):
                row.fee_rate = parse_percent(v)
            if v := get("start"):
                row.start = parse_date(v, month_first)
            if v := get("promised"):
                row.promised = parse_date(v, month_first)
            done = get("arrived")
            if done.casefold() in STILL_OPEN:
                row.open = True
            elif done.casefold() in CLOSED_NO_DAY:
                row.done_no_day = True
            elif done:
                row.arrived = parse_date(done, month_first)
        except ValueError as e:
            rep.skipped.append(f"Line {line}: couldn't read “{str(e)[:24]}”.")
            continue
        if rep.kind in ("deliveries", "bills") and row.promised is None:
            rep.skipped.append(f"Line {line}: no {headings[where['promised']]}.")
            continue
        if rep.kind == "fees" and (row.fee_charged is None or (row.fee_base if "fee_base" in where else row.amount) is None):
            rep.skipped.append(f"Line {line}: needs both the amount and the fee.")
            continue
        if rep.kind == "fees" and row.fee_base is None:
            row.fee_base = row.amount
        if not row.id:   # no reference column: name the row by what and when, as an owner would
            when = row.start or row.promised
            row.id = " ".join(x for x in (row.item[:30], f"{when:%d %b}" if when else "", f"(line {line})") if x)
        rep.rows.append(row)
    rep.row_count = len(rep.rows)
    if not cur and len(cell_codes) == 1:
        cur, rep.currency_how = next(iter(cell_codes)), "cells"
    elif len(cell_codes) > 1:
        rep.errors.append(f"This file mixes {', '.join(sorted(cell_codes))}. Check one currency per file.")
    if ans := answers.get(f"{name}:currency"):
        cur, rep.currency_how = ans.upper()[:3], "owner"
    rep.currency = cur
    return rep


def read_business(files: list[dict], answers: dict[str, str] | None = None, as_of: str | None = None) -> Business:
    """files: [{"name": "orders.csv", "text": "..."}]. answers: the owner's replies to earlier questions."""
    answers = answers or {}
    biz = Business()
    if len(files) > MAX_FILES:
        biz.errors.append(f"Use at most {MAX_FILES} files at once.")
        files = files[:MAX_FILES]
    names = set()
    for f in files:
        name = (f.get("name") or "file.csv").strip()[:80]
        while name in names:
            name = "copy of " + name
        names.add(name)
        if answers.get(f"{name}:kind") == "ignore":
            continue
        biz.files.append(read_file(name, f.get("text") or "", answers))
    # A file with money but no currency: if every other file agrees on one, use it and say so.
    known = {f.currency for f in biz.files if f.currency}
    for f in biz.files:
        has_money = any(r.amount is not None or r.fee_charged is not None for r in f.rows)
        if has_money and not f.currency:
            if len(known) == 1:
                f.currency, f.currency_how = next(iter(known)), "other files"
            else:
                f.questions.append(Question(id=f"{f.name}:currency", file=f.name, text=f"Which currency is {f.name} in? For example AED, KES, GBP, INR.",
                                            options=sorted(known) or ["USD", "EUR", "GBP", "INR", "AED"], default=next(iter(sorted(known)), ""),
                                            why="We never guess money."))
    biz.currency = next(iter(known), "") if len(known) == 1 else ""
    if len(known) > 1:
        biz.errors.append(f"Files are in {', '.join(sorted(known))}. Totals are shown per currency and never added across them.")
    days = [d for f in biz.files for r in f.rows for d in (r.start, r.promised, r.arrived) if d]
    if as_of:
        try:
            biz.as_of = date.fromisoformat(as_of)
        except ValueError:
            biz.errors.append("The 'as of' day must look like 2026-12-27.")
    if not biz.as_of and days:
        biz.as_of = max(days)
    biz.questions = [q for f in biz.files for q in f.questions]
    return biz
