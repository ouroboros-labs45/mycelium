"""Dream: tidy the record, map what tends to follow what (with source rows), roll it forward in code with a fixed seed,
and write a short morning brief. Every number here comes from code. Words for the brief come from templates (or from
text prepared earlier and passed through the closed-book checker), never from a live model on the public preview.

Honesty rules, from the blueprint:
- links are "likely", never "cause": records show things happen together, not why
- simulation results are counts out of N runs, not "the probability of the future"
- what the data can't say is listed as "not known"
- backtest against the simplest guess (next 4 weeks look like the last 4), reported whatever it says
"""

from __future__ import annotations

import random
from collections import defaultdict
from datetime import date, timedelta
from statistics import median

from pydantic import BaseModel

from .ingest import Business, Row
from .rewind import Rewind, expected_fee

SEED = 20270102
RUNS = 500
HORIZON_WEEKS = 4
BACKTEST_WEEKS = 4
MIN_WEEKS = 8


class Fix(BaseModel):
    kind: str            # duplicate | impossible_date | unreadable | missing
    file: str
    line: int
    note: str


class Link(BaseModel):
    id: str
    cause: str           # plain words: "parts from X came late"
    effect: str          # "the job went back late"
    times: int           # times the cause happened and was followed by the effect
    of: int              # times the cause happened and a follow-on row existed
    base_rate: float     # how often the effect happens without the cause
    lift: float
    strength: str        # "likely" (always, until the owner confirms)
    sources: list[str]   # "file:line" of example pairs


class Track(BaseModel):
    name: str            # steady | strained | growing | shock
    label: str
    runs: int            # runs out of RUNS that ended here
    what_causes_it: str
    early_sign: str
    action: str
    numbers: dict[str, float]
    sources: list[str]


class LocalDream(BaseModel):
    helper: str
    area: str
    weekly: list[int]                      # recent weekly problem counts, oldest first
    next4_p10: float
    next4_median: float
    next4_p90: float
    money_at_risk: dict[str, int]          # median over runs, minor units
    early_sign: str
    action: str
    sources: list[str]


class Backtest(BaseModel):
    series: str
    hidden_weeks: int
    actual: list[int]
    dream_median: list[float]
    simple_guess: list[float]
    dream_error: float                     # mean absolute error per week
    simple_error: float
    winner: str                            # "dream" | "simple guess" | "tie"
    note: str


class BriefItem(BaseModel):
    text: str
    sources: list[str]
    action: str
    waits_for: str = "your yes"


class Dream(BaseModel):
    seed: int
    runs: int
    as_of: date
    fixes: list[Fix]
    links: list[Link]
    local: list[LocalDream]
    tracks: list[Track]
    backtest: list[Backtest]
    brief: list[BriefItem]
    not_known: list[str]
    shock: str = ""


# ---------- tidy ----------

def tidy(biz: Business) -> tuple[Business, list[Fix]]:
    fixes: list[Fix] = []
    for f in biz.files:
        seen: dict[tuple, int] = {}
        keep: list[Row] = []
        for r in f.rows:
            key = tuple(c.strip() for c in r.raw)
            if key in seen:
                fixes.append(Fix(kind="duplicate", file=f.name, line=r.line, note=f"Same as line {seen[key]}, counted once."))
                continue
            seen[key] = r.line
            if r.start and r.arrived and r.arrived < r.start:
                fixes.append(Fix(kind="impossible_date", file=f.name, line=r.line,
                                 note=f"Finished {r.arrived:%d %b %Y} before it started {r.start:%d %b %Y}. Left out until you fix it."))
                continue
            keep.append(r)
        f.rows = keep
        for s in f.skipped[:20]:
            line = int(s.split(":")[0].replace("Line", "").strip() or 0) if s.startswith("Line") else 0
            fixes.append(Fix(kind="unreadable", file=f.name, line=line, note=s))
    return biz, fixes


# ---------- weekly series ----------

def _week(d: date, as_of: date) -> int:
    """Weeks before as_of: 0 = the last 7 days."""
    return (as_of - d).days // 7


def _event_day(r: Row) -> date | None:
    return r.promised or r.start or r.arrived


def weekly_counts(biz: Business, rw: Rewind, weeks: int) -> dict[str, list[int]]:
    """Problems per week for each kind, oldest first, by the promised (or start) day of the row."""
    rows = {f"{f.name}:{r.line}": r for f in biz.files for r in f.rows}
    out: dict[str, list[int]] = defaultdict(lambda: [0] * weeks)
    for c in rw.catches:
        r = rows.get(c.id)
        d = r and _event_day(r)
        if not d:
            continue
        w = _week(d, rw.as_of)
        if 0 <= w < weeks:
            out[c.kind][weeks - 1 - w] += 1
    return dict(out)


def weekly_volume(biz: Business, as_of: date, weeks: int) -> dict[str, list[int]]:
    out: dict[str, list[int]] = {}
    for f in biz.files:
        s = [0] * weeks
        for r in f.rows:
            d = _event_day(r)
            if d:
                w = _week(d, as_of)
                if 0 <= w < weeks:
                    s[weeks - 1 - w] += 1
        out[f.name] = s
    return out


# ---------- cause map ----------

def link_map(biz: Business, rw: Rewind) -> list[Link]:
    """Links the records can show, each with counts and source rows:
    1. a linked row (e.g. a job's part PO, a delivery's inbound PO) came late -> this row came late
    2. a counterparty paid late before -> pays late again
    3. a branch or supplier got worse in the last 6 weeks than before
    """
    links: list[Link] = []
    caught = {c.id for c in rw.catches}
    by_ref: dict[str, tuple[str, Row]] = {}
    for f in biz.files:
        if f.kind == "deliveries" and f.direction == "in":
            for r in f.rows:
                by_ref[r.id.strip()] = (f.name, r)
    for f in biz.files:
        if f.kind != "deliveries" or not any(r.link for r in f.rows):
            continue
        after_late, after_late_bad, after_ok, after_ok_bad, examples = 0, 0, 0, 0, []
        for r in f.rows:
            if not r.link or r.link.strip() not in by_ref:
                continue
            pname, p = by_ref[r.link.strip()]
            p_late = f"{pname}:{p.line}" in caught
            me_late = f"{f.name}:{r.line}" in caught
            if p_late:
                after_late += 1
                if me_late:
                    after_late_bad += 1
                    if len(examples) < 6:
                        examples += [f"{pname}:{p.line}", f"{f.name}:{r.line}"]
            else:
                after_ok += 1
                after_ok_bad += me_late
        if after_late >= 5:
            base = after_ok_bad / after_ok if after_ok else 0.0
            rate = after_late_bad / after_late
            pfile = next(iter({by_ref[r.link.strip()][0] for r in f.rows if r.link and r.link.strip() in by_ref}), "")
            links.append(Link(id=f"L{len(links) + 1}", cause=f"something in {pfile} came late", effect=f"the linked row in {f.name} was late too",
                              times=after_late_bad, of=after_late, base_rate=round(base, 3), lift=round(rate / base, 2) if base else 0.0,
                              strength="likely", sources=examples))
    # Repeat late payers / late suppliers.
    for f in biz.files:
        if f.kind not in ("bills", "deliveries"):
            continue
        per: dict[str, list[tuple[date, bool, int]]] = defaultdict(list)
        for r in f.rows:
            if r.promised and r.who:
                per[r.who].append((r.promised, f"{f.name}:{r.line}" in caught, r.line))
        then_bad = then_n = 0
        ex: list[str] = []
        for who, rs in per.items():
            rs.sort()
            for (d1, bad1, l1), (d2, bad2, l2) in zip(rs, rs[1:]):
                if bad1:
                    then_n += 1
                    if bad2:
                        then_bad += 1
                        if len(ex) < 6:
                            ex += [f"{f.name}:{l1}", f"{f.name}:{l2}"]
        total = sum(len(v) for v in per.values())
        bad_total = sum(b for v in per.values() for _, b, _ in v)
        if then_n >= 5 and total:
            base = bad_total / total
            rate = then_bad / then_n
            who_word = "a supplier" if f.kind == "deliveries" and f.direction == "in" else "a customer" if f.direction in ("in", "out") else "someone"
            effect = "the next one was late too" if f.kind == "deliveries" else "they paid the next one late too"
            links.append(Link(id=f"L{len(links) + 1}", cause=f"{who_word} in {f.name} was late once", effect=effect, times=then_bad, of=then_n,
                              base_rate=round(base, 3), lift=round(rate / base, 2) if base else 0.0, strength="likely", sources=ex))
    return [link for link in links if link.lift >= 1.2]


# ---------- simulation ----------

def _sim_series(series: list[int], horizon: int, rng: random.Random, shock: float = 1.0) -> list[int]:
    """Resample recent weeks (block bootstrap, recent weeks weighted more) and roll forward."""
    recent = series[-12:] or [0]
    weights = [1 + i for i in range(len(recent))]
    out = []
    for _ in range(horizon):
        base = rng.choices(recent, weights=weights)[0]
        jitter = rng.choice((-1, 0, 0, 1)) if base else 0
        out.append(max(0, round((base + jitter) * shock)))
    return out


def _pct(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    if not xs:
        return 0.0
    k = (len(xs) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return round(xs[lo] + (xs[hi] - xs[lo]) * (k - lo), 1)


def simulate(weekly: dict[str, list[int]], money_per: dict[str, int], seed: int, shock: float = 1.0) -> dict[str, dict]:
    rng = random.Random(seed)
    out = {}
    for kind, series in sorted(weekly.items()):
        totals, money = [], []
        for _ in range(RUNS):
            s = _sim_series(series, HORIZON_WEEKS, rng, shock)
            totals.append(sum(s))
            money.append(sum(s) * money_per.get(kind, 0))
        out[kind] = {"p10": _pct(totals, .1), "median": _pct(totals, .5), "p90": _pct(totals, .9),
                     "money_median": int(_pct(money, .5)), "totals": totals}
    return out


# ---------- backtest ----------

def backtest(weekly: dict[str, list[int]], seed: int) -> list[Backtest]:
    out = []
    for kind, series in sorted(weekly.items()):
        if len(series) < MIN_WEEKS + BACKTEST_WEEKS or sum(series) < 8:
            continue
        past, hidden = series[:-BACKTEST_WEEKS], series[-BACKTEST_WEEKS:]
        rng = random.Random(seed)
        runs = [_sim_series(past, BACKTEST_WEEKS, rng) for _ in range(RUNS)]
        med = [_pct([r[i] for r in runs], .5) for i in range(BACKTEST_WEEKS)]
        last4 = past[-BACKTEST_WEEKS:]
        simple = [round(sum(last4) / len(last4), 2)] * BACKTEST_WEEKS
        de = round(sum(abs(a - b) for a, b in zip(hidden, med)) / BACKTEST_WEEKS, 2)
        se = round(sum(abs(a - b) for a, b in zip(hidden, simple)) / BACKTEST_WEEKS, 2)
        winner = "tie" if abs(de - se) < 0.25 else ("dream" if de < se else "simple guess")
        note = {"dream": f"The dream was closer: off by {de} a week against {se} for the simple guess.",
                "simple guess": f"The simple guess (next month looks like last month) was closer: {se} a week against {de}. Treat the dream as a rough range.",
                "tie": f"About the same as the simple guess ({de} against {se} a week). The dream adds a range, not extra accuracy."}[winner]
        out.append(Backtest(series=kind, hidden_weeks=BACKTEST_WEEKS, actual=hidden, dream_median=med, simple_guess=simple,
                            dream_error=de, simple_error=se, winner=winner, note=note))
    return out


# ---------- putting it together ----------

AREA = {"late_in": ("Buying", "late deliveries from suppliers"), "late_out": ("Customers", "late orders to customers"),
        "unpaid_in": ("Money", "money owed to you"), "paid_late": ("Money", "late payments"),
        "unpaid_out": ("Money", "bills you owe"), "fee": ("Money", "overcharged fees")}
SHOCKS = {"": 1.0, "busy_month": 1.3, "supplier_strike": 1.6, "quiet_month": 0.7}
SHOCK_WORDS = {"busy_month": "a month 30% busier than usual", "supplier_strike": "your worst supplier slipping much more (x1.6)",
               "quiet_month": "a month 30% quieter than usual"}


def dream(biz: Business, rw: Rewind, shocks: str = "", seed: int = SEED) -> Dream:
    biz, fixes = tidy(biz)
    # Recompute catches on the tidy record so duplicates don't count twice.
    from .rewind import rewind as _rewind
    rw = _rewind(biz)
    as_of = rw.as_of
    weeks = 26
    weekly = weekly_counts(biz, rw, weeks)
    money_per: dict[str, int] = {}
    cur_of: dict[str, str] = {}
    src_of: dict[str, list[str]] = defaultdict(list)
    for c in rw.catches:
        src_of[c.kind].append(c.id)
        cur_of.setdefault(c.kind, c.currency)
    for kind in weekly:
        vals = [c.money for c in rw.catches if c.kind == kind and c.money]
        money_per[kind] = int(median(vals)) if vals else 0
    sim = simulate(weekly, money_per, seed)
    links = link_map(biz, rw)

    local = []
    for kind, series in sorted(weekly.items(), key=lambda kv: -sum(kv[1])):
        helper, area = AREA.get(kind, ("Money", kind))
        s = sim[kind]
        recent, before = sum(series[-4:]), sum(series[-8:-4])
        sign = (f"More than {int(s['p90'] / HORIZON_WEEKS) + 1} in one week would be worse than 9 in 10 of the runs."
                if s["p90"] else "Any new one would be unusual.")
        trend = "rising" if recent > before * 1.25 and recent - before >= 2 else "falling" if recent < before * .75 and before - recent >= 2 else "flat"
        action = _action(kind, rw, trend)
        local.append(LocalDream(helper=helper, area=area, weekly=series[-12:], next4_p10=round(s["p10"]), next4_median=round(s["median"]), next4_p90=round(s["p90"]),
                                money_at_risk={cur_of.get(kind, ""): s["money_median"]} if s["money_median"] else {},
                                early_sign=sign, action=action, sources=src_of[kind][:6]))

    tracks = _tracks(weekly, sim, money_per, cur_of, links, seed, shocks, src_of)
    bt = backtest(weekly, seed)
    brief = _brief(local, links, rw)
    not_known = ["Why things were late: the files show what happened together, not the reason.",
                 "Anything outside these files: prices, weather, holidays, a new competitor.",
                 "Whether a customer will leave: there is no record of who stopped buying and why."]
    if not any(f.kind == "fees" for f in biz.files):
        not_known.append("Fees: no fee file was given.")
    if len({f.currency for f in biz.files if f.currency}) > 1:
        not_known.append("One total across currencies: they are kept apart.")
    return Dream(seed=seed, runs=RUNS, as_of=as_of, fixes=fixes, links=links, local=local, tracks=tracks, backtest=bt, brief=brief,
                 not_known=not_known, shock=SHOCK_WORDS.get(shocks, ""))


def _action(kind: str, rw: Rewind, trend: str) -> str:
    cs = [c for c in rw.catches if c.kind == kind]
    by_who: dict[str, int] = defaultdict(int)
    for c in cs:
        by_who[c.who] += 1
    top = max(by_who.items(), key=lambda kv: kv[1])[0] if by_who else ""
    return {"late_in": f"Ask {top} for a firm date on every open order this week.",
            "late_out": f"Warn {top} early next time: a message the day before beats an apology after.",
            "unpaid_in": f"Send {top} a reminder today, before the next bill goes out.",
            "paid_late": f"Remind {top} two days before the due day, not after.",
            "unpaid_out": f"Pay {top} before a late fee lands.",
            "fee": f"Dispute {top}'s fees and ask for the agreed rate in writing."}.get(kind, "Look at the top item.")


def _tracks(weekly, sim, money_per, cur_of, links, seed, shock_key, src_of) -> list[Track]:
    """Whole-business tracks from the same runs: add up every kind per run and bucket the totals."""
    kinds = sorted(weekly)
    if not kinds:
        return []
    per_run = [sum(sim[k]["totals"][i] for k in kinds) for i in range(RUNS)]
    usual = sum(sum(weekly[k][-4:]) for k in kinds)
    lo, hi = usual * .85, usual * 1.15
    steady = sum(1 for t in per_run if lo <= t <= hi)
    strained = sum(1 for t in per_run if t > hi)
    growing = RUNS - steady - strained
    top_link = max(links, key=lambda link: link.times, default=None)
    src = [s for k in kinds for s in src_of[k][:2]][:6]
    out = [
        Track(name="steady", label="Much like the last month", runs=steady, what_causes_it="The same mix of problems as the last 4 weeks.",
              early_sign=f"About {usual} problems in the next 4 weeks.", action="Keep the helpers where they are.",
              numbers={"problems_last_4_weeks": usual}, sources=src),
        Track(name="strained", label="More problems than usual", runs=strained,
              what_causes_it=(f"Likely: {top_link.cause}, and then {top_link.effect} ({top_link.times} of {top_link.of} times)." if top_link
                              else "More late rows than the last 4 weeks."),
              early_sign=f"More than {int(hi / 4) + 1} problems in one week.",
              action="Chase the top supplier now, before the next batch of orders.", numbers={"above": round(hi, 1)},
              sources=(top_link.sources[:4] if top_link else src)),
        Track(name="growing", label="Fewer problems, room to grow", runs=growing, what_causes_it="Fewer late rows, as in the quieter weeks.",
              early_sign=f"Fewer than {max(0, int(lo / 4))} problems in a week.", action="Let the helper that earned it act alone under your limit.",
              numbers={"below": round(lo, 1)}, sources=src),
    ]
    factor = SHOCKS.get(shock_key or "supplier_strike", 1.6)
    shocked = simulate(weekly, money_per, seed + 1, shock=factor)
    shock_total = _pct([sum(shocked[k]["totals"][i] for k in kinds) for i in range(RUNS)], .5)
    out.append(Track(name="shock", label="What if: " + SHOCK_WORDS.get(shock_key or "supplier_strike", ""), runs=RUNS,
                     what_causes_it="An assumption you picked, not something the files predict.",
                     early_sign=f"In that case about {shock_total:g} problems in 4 weeks, against {usual} now.",
                     action="Line up a second supplier for your busiest item before it happens.",
                     numbers={"median_problems": shock_total, "factor": factor}, sources=src))
    return out


def _brief(local: list[LocalDream], links: list[Link], rw: Rewind) -> list[BriefItem]:
    items = []
    for ld in local[:3]:
        cur, amt = next(iter(ld.money_at_risk.items()), ("", 0))
        money = f", about {cur} {amt / 100:,.0f} at stake" if amt else ""
        items.append(BriefItem(text=f"{ld.area.capitalize()}: {ld.next4_median:g} expected in the next 4 weeks (9 in 10 runs between {ld.next4_p10:g} and {ld.next4_p90:g}){money}.",
                               sources=ld.sources[:3], action=ld.action))
    return items


# Kept here so tests can check the fee maths the dream relies on without importing rewind.
__all__ = ["dream", "tidy", "backtest", "simulate", "link_map", "expected_fee", "timedelta"]
