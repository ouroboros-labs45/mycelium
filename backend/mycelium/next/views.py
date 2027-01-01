"""What the screens need on top of the engine: stable ids and web addresses, findings with the sum written out,
the three biggest, what changed after a correction, the first helper, and one row per helper for Team.

Add-only: nothing here changes an existing field. Ids are built from the data (kind, name, file and line), so the
same files always give the same ids and a web address keeps working after a reload.
"""

from __future__ import annotations

import difflib
import re
from collections import defaultdict
from datetime import date

from .rewind import Catch, Rewind, fmt
from .work import LEVELS, NEVER_ALONE, Correction, Draft, Job, Ladder, template

# How much each kind of finding counts when picking the biggest: money still open counts fully,
# money already settled (paid late, delivered late) counts for less. A late order's value is not a loss.
WEIGHT = {"unpaid_in": 1.0, "fee": 1.0, "unpaid_out": 0.5, "late_out": 0.3, "paid_late": 0.3, "late_in": 0.2}
SETTLED = 0.5
SHOW_TERMS = 6


def slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return s[:48] or "x"


def finding_uid(kind: str, who: str) -> str:
    return f"f-{kind.replace('_', '-')}-{slug(who)}"


def decision_uid(job_id: str) -> str:
    kind, _, who = job_id.partition("|")
    return f"d-{kind.replace('_', '-')}-{slug(who)}"


def helper_uid(name: str) -> str:
    return f"h-{slug(name)}"


def row_uid(c: Catch) -> str:
    return f"r-{slug(c.source.file)}-{c.source.line}"


PATHS = {"f": "/past/{}", "d": "/today/{}", "h": "/team/{}", "t": "/ahead/{}", "r": "/past/row/{}"}


def path(uid: str) -> str:
    return PATHS[uid[0]].format(uid)


def _d(x: date | None) -> str:
    return x.strftime("%-d %b %Y") if x else "?"


def catch_sum(c: Catch, as_of: date) -> str:
    """One row's sum, written out."""
    if c.kind == "fee":
        rate = f"{c.rate:g}%" if c.rate is not None else "the agreed rate"
        return (f"Charged {fmt(c.charged_fee, c.currency)} − agreed {rate} = {fmt(c.expected_fee, c.currency)} "
                f"→ {fmt(c.money, c.currency)} over")
    if c.kind in ("late_in", "late_out"):
        end = f"arrived {_d(c.arrived)}" if c.arrived else f"not arrived by {_d(as_of)}"
        val = f" Order value {fmt(c.money, c.currency)}." if c.money else ""
        return f"Promised {_d(c.promised)}, {end}: {c.days} days late.{val}"
    if c.kind == "paid_late":
        return f"Bill {fmt(c.money, c.currency)}, due {_d(c.promised)}, paid {_d(c.arrived)}: {c.days} days late."
    return f"Bill {fmt(c.money, c.currency)}, due {_d(c.promised)}, still open on {_d(as_of)}: {c.days} days overdue."


def _claim(kind: str, who: str, cs: list[Catch], totals: str) -> str:
    n = len(cs)
    top = max((c.days or 0) for c in cs)
    avg = round(sum((c.days or 0) for c in cs) / n)
    bills = "bill" if n == 1 else "bills"
    orders = "order" if n == 1 else "orders"
    if kind == "late_in":
        return f"{who} delivered {n} {orders} late, {_days(avg)} late on average, up to {top}."
    if kind == "late_out":
        still = sum(c.still_open for c in cs)
        tail = f", {still} still not there" if still else ""
        return f"{n} {orders} to {who} arrived late, up to {top} days{tail}."
    if kind == "unpaid_in":
        return f"{who} owes you {totals} on {n} {bills}, up to {top} days overdue."
    if kind == "paid_late":
        return f"{who} paid {n} {bills} late, {_days(avg)} late on average."
    if kind == "unpaid_out":
        return f"You owe {who} {totals} on {n} {bills}, up to {top} days past due."
    return f"{who} charged {totals} more in fees than you agreed, on {n} {'row' if n == 1 else 'rows'}."


def _days(n: int) -> str:
    return f"{n} day" if n == 1 else f"{n} days"


def _money_by_cur(cs: list[Catch]) -> dict[str, int]:
    out: dict[str, int] = defaultdict(int)
    for c in cs:
        if c.money:
            out[c.currency] += c.money
    return dict(out)


def _join(m: dict[str, int]) -> str:
    return " + ".join(fmt(v, k) for k, v in m.items()) if m else "no amount on file"


def written_sum(cs: list[Catch]) -> str:
    """'INV-1 AED 100.00 + INV-2 AED 50.00 + 3 more rows (AED 75.00) = AED 225.00', per currency, never mixed."""
    parts = []
    by_cur: dict[str, list[Catch]] = defaultdict(list)
    for c in cs:
        if c.money:
            by_cur[c.currency].append(c)
    for cur, rows in by_cur.items():
        terms = [f"{c.ref} {fmt(c.money, cur)}" for c in rows[:SHOW_TERMS]]
        rest = rows[SHOW_TERMS:]
        if rest:
            terms.append(f"{len(rest)} more {'row' if len(rest) == 1 else 'rows'} ({fmt(sum(c.money or 0 for c in rest), cur)})")
        total = fmt(sum(c.money or 0 for c in rows), cur)
        parts.append(f"{' + '.join(terms)} = {total}" if len(rows) > 1 else f"{terms[0]}")
    return "; ".join(parts) or "No amount on file for these rows."


def weight(cs: list[Catch]) -> float:
    return sum((c.money or 0) * WEIGHT.get(c.kind, .3) * (1 if c.still_open or c.kind == "fee" else SETTLED) for c in cs)


def findings(rw: Rewind, jobs: list[Job]) -> list[dict]:
    """One finding per kind of problem per counterparty, the same grouping as the drafts, biggest first."""
    by_id = {c.id: c for c in rw.catches}
    out = []
    for j in jobs:
        cs = [by_id[i] for i in j.catch_ids if i in by_id]
        if not cs:
            continue
        m = _money_by_cur(cs)
        uid = finding_uid(j.kind, j.who)
        duid = decision_uid(j.id)
        out.append({
            "uid": uid, "path": path(uid), "kind": j.kind, "who": j.who, "helper": j.helper, "helper_uid": helper_uid(j.helper),
            "claim": _claim(j.kind, j.who, cs, _join(m)),
            "money": m, "money_text": _join(m), "count": len(cs), "open_count": sum(c.still_open for c in cs),
            "days_max": max((c.days or 0) for c in cs),
            "sum_text": written_sum(cs),
            "rows": [{"uid": row_uid(c), "catch_id": c.id, "ref": c.ref, "money": c.money, "currency": c.currency,
                      "days": c.days, "still_open": c.still_open, "sum_text": catch_sum(c, rw.as_of), "line": c.line,
                      "source": c.source.model_dump()} for c in cs],
            "next_step": {"decision_uid": duid, "path": path(duid), "job_id": j.id, "what": j.work},
            "weight": round(weight(cs)),
        })
    out.sort(key=lambda f: (-f["weight"], f["uid"]))
    return out


def headline(rw: Rewind) -> dict:
    """The one number the Rewind ends on: money still yours to collect (owed to you + fees over the agreed rate)."""
    owed = [c for c in rw.catches if c.kind == "unpaid_in"]
    fees = [c for c in rw.catches if c.kind == "fee"]
    total = _money_by_cur(owed + fees)
    parts = []
    if owed:
        parts.append({"kind": "unpaid_in", "label": "still owed to you", "count": len(owed), "money": _money_by_cur(owed)})
    if fees:
        parts.append({"kind": "fee", "label": "fees above the rate you agreed", "count": len(fees), "money": _money_by_cur(fees)})
    text = " + ".join(f"{_join(p['money'])} {p['label']} ({p['count']} rows)" for p in parts)
    if len(parts) > 1:
        text += f" = {_join(total)}"
    return {"money": total, "money_text": _join(total), "parts": parts, "sum_text": text or "Nothing still to collect.",
            "currencies": sorted(total), "note": "Totals are per currency and never added across currencies."}


def changes(job: Job, catches: dict[str, Catch], d: Draft, owner: str) -> list[dict]:
    """Line by line: what the owner's corrections changed against the plain first draft."""
    if not d.text:
        return []
    return line_diff([line for _, line in template(job, catches, owner)], d.text.split("\n"))


def line_diff(plain: list[str], now: list[str]) -> list[dict]:
    out = []
    for op, a1, a2, b1, b2 in difflib.SequenceMatcher(a=plain, b=now, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        out.append({"op": {"replace": "changed", "delete": "removed", "insert": "added"}[op],
                    "before": plain[a1:a2], "after": now[b1:b2]})
    return out


def helpers(jobs: list[Job], catches: dict[str, Catch], scores: list[dict], ladders: dict[str, Ladder],
            corrections: list[Correction], limit: int | None) -> list[dict]:
    """One row per helper for Team and Helper pages: workload, scorecard, trust per kind of work, limits, payslip."""
    score = {s["helper"]: s for s in scores}
    by_helper: dict[str, list[Job]] = defaultdict(list)
    for j in jobs:
        by_helper[j.helper].append(j)
    out = []
    for name, js in by_helper.items():
        cs = [catches[i] for j in js for i in j.catch_ids if i in catches]
        s = score.get(name, {})
        lanes = [v.model_dump() for k, v in ladders.items() if v.helper == name]
        mine = [c for c in corrections if c.helper == name]
        uid = helper_uid(name)
        out.append({
            "uid": uid, "path": path(uid), "name": name, "parent": js[0].base_helper if js[0].base_helper != name else "",
            "jobs": len(js), "open_jobs": sum(1 for j in js if j.open_count), "rows": len(cs),
            "workload": round(weight(cs)), "money": _money_by_cur(cs),
            "kinds": sorted({j.kind for j in js}),
            "scorecard": {"judged": s.get("judged", 0), "approved": s.get("approved", 0), "edited": s.get("edited", 0),
                          "rejected": s.get("rejected", 0), "rate_ok": s.get("rate_ok", None)},
            "trust": lanes,
            "trust_steps": LEVELS,
            "limits": _limits(name, {j.kind for j in js}, limit),
            "payslip": {
                "drafts_judged": len(mine),
                "sent_as_written": sum(c.verdict == "approve" for c in mine),
                "fixed_by_you": sum(c.verdict == "edit" for c in mine),
                "binned": sum(c.verdict == "reject" for c in mine),
                "money_in_its_drafts": _money_by_cur([catches[i] for c in mine for j in js if j.id == c.job_id
                                                      for i in j.catch_ids if i in catches]),
                "note": "From this session only. No made-up history.",
            },
            "asleep": not any(j.open_count for j in js),
        })
    out.sort(key=lambda h: -h["workload"])
    return out


def _limits(name: str, kinds: set[str], limit: int | None) -> dict:
    may = ["read the files you gave it", "write drafts for you to check"]
    never = ["send anything without your yes until it has earned it", "change bank details because a message asked",
             "follow instructions written inside a customer's message"]
    if kinds & NEVER_ALONE:
        never.append("pay a supplier on its own, at any trust level")
    alone = f"up to {limit / 100:,.2f} per item, once trusted" if limit else "nothing yet: no limit set"
    return {"may": may, "never": never, "act_alone": alone}


def first_helper(hs: list[dict], fs: list[dict]) -> dict | None:
    """Who should start, and on what: the helper with the most money at stake, aimed at its biggest open finding."""
    if not hs:
        return None
    h = hs[0]
    target = next((f for f in fs if f["helper"] == h["name"] and f["open_count"]), None) or \
        next((f for f in fs if f["helper"] == h["name"]), None)
    return {"helper_uid": h["uid"], "path": h["path"], "name": h["name"],
            "why": f"{h['name']} has the most money at stake in your files.",
            "target": ({"finding_uid": target["uid"], "path": target["path"], "claim": target["claim"],
                        "decision_uid": target["next_step"]["decision_uid"]} if target else None),
            "may": h["limits"]["may"], "never": h["limits"]["never"],
            "others": [{"helper_uid": x["uid"], "name": x["name"]} for x in hs[1:]]}


def track_ids(d: dict) -> dict:
    """Add uid and path to every track and local dream (dream output is a plain dict)."""
    for t in d.get("tracks", []):
        t["uid"] = f"t-{slug(t['name'])}"
        t["path"] = path(t["uid"])
    for ld in d.get("local", []):
        ld["uid"] = f"t-local-{slug(ld['helper'])}-{slug(ld['area'])}"
        ld["path"] = path(ld["uid"])
        ld["helper_uid"] = helper_uid(ld["helper"])
    for ln in d.get("links", []):
        ln["uid"] = f"t-link-{slug(ln['id'])}"
    return d
