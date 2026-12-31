"""Udhaar: catering credit. Who owes us, how overdue, how risky, and what to do about it.

Task ``udhaar.review`` (payload ``{as_of: "YYYY-MM-DD"}``, default = today on the sim clock). Reads only
``catering_invoice`` memories (dept:finance) and proposes:
  * udhaar.summary        one per review: the ageing table (internal, AUTO by default)
  * udhaar.send_reminder  one per overdue client (external-facing, amount = outstanding). Tags carry the
                          client's tags, so the seed human-touch line ``udhaar_regular_clients`` FORBIDS
                          it for ``family_client`` clients: the cell proposes, PolicyGuard denies, the
                          owner calls them personally.
  * udhaar.hold_credit    internal, for HIGH-risk non-family clients who are ordering again (a fresh
                          invoice in the last RECENT_ORDER_DAYS): stop extending credit until they pay.
Arithmetic is deterministic; the reminder text goes through the (stub) LLM so its cost is on the meter.

Risk score 0-100 (all inputs are visible in the decision's params so the glass box can show the working):
  40 * min(1, worst days overdue / 45)           how stale the oldest unpaid invoice is
  30 * overdue amount / total billed             how much of what we billed is stuck
  15 * min(1, avg days-late on settled / 30)     how late they usually pay
  15 * min(1, max(0, trend) / 20)                getting worse? (later invoices vs earlier, in days late)
"""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import date
from decimal import Decimal

from .. import llm
from ..contracts.cell import Task
from ..contracts.common import Currency, Money, Residency, new_id
from ..contracts.decision import DecisionRecord, ProposedAction
from ..contracts.hivemind import MemoryItem, Modality
from .base import BaseCell

PARTITION = "dept:finance"
INVOICE_KIND = "catering_invoice"
FAMILY_TAG = "family_client"
HIGH_RISK = 50.0
RECENT_ORDER_DAYS = 14
BUCKETS = ("current", "1-30", "31-60", "61+")
CAP_REMIND, CAP_HOLD, CAP_SUMMARY = "udhaar.send_reminder", "udhaar.hold_credit", "udhaar.summary"


def bucket_of(days_overdue: int) -> str:
    if days_overdue <= 0:
        return "current"
    return "1-30" if days_overdue <= 30 else "31-60" if days_overdue <= 60 else "61+"


def invoice_state(inv: dict, as_of: date) -> dict:
    """Pure: one invoice record -> outstanding, days overdue, bucket, how late it was settled."""
    paid = sum(p["amount"] for p in inv["payments"] if date.fromisoformat(p["paid_on"]) <= as_of)
    outstanding = max(0, inv["amount"] - paid)
    due = date.fromisoformat(inv["due"])
    days_overdue = (as_of - due).days if outstanding > 0 else 0
    settled_late = None
    if outstanding == 0:
        last = max(date.fromisoformat(p["paid_on"]) for p in inv["payments"])
        settled_late = (last - due).days
    return {"invoice_id": inv["invoice_id"], "amount": inv["amount"], "paid": paid, "outstanding": outstanding,
            "due": inv["due"], "days_overdue": max(days_overdue, 0), "settled_late": settled_late,
            "bucket": bucket_of(days_overdue) if outstanding > 0 else "settled"}


def score_client(states: list[dict]) -> dict:
    """Pure: a client's invoice states (oldest due first) -> risk score and the numbers behind it."""
    billed = sum(s["amount"] for s in states) or 1
    overdue = [s for s in states if s["days_overdue"] > 0]
    overdue_amt = sum(s["outstanding"] for s in overdue)
    worst = max((s["days_overdue"] for s in overdue), default=0)
    settled = [max(0, s["settled_late"]) for s in states if s["settled_late"] is not None]
    avg_late = sum(settled) / len(settled) if settled else 0.0
    # lateness series by due date: settled -> days late, still-unpaid overdue -> days overdue so far
    series = [s["settled_late"] if s["settled_late"] is not None else s["days_overdue"]
              for s in states if s["settled_late"] is not None or s["days_overdue"] > 0]
    trend = 0.0
    if len(series) >= 2:
        half = len(series) // 2
        trend = sum(series[half:]) / len(series[half:]) - sum(series[:half]) / half
    score = (40 * min(1.0, worst / 45) + 30 * overdue_amt / billed + 15 * min(1.0, avg_late / 30)
             + 15 * min(1.0, max(0.0, trend) / 20))
    return {"risk_score": round(score, 1), "worst_days_overdue": worst, "overdue_inr": overdue_amt,
            "billed_inr": billed, "avg_days_late_settled": round(avg_late, 1), "trend_days": round(trend, 1)}


def reminder_text(name: str, rows: list[dict], total: int, company_name: str = "Dum & Co. Biryani") -> str:
    lines = "\n".join(f"- {r['invoice_id']}: INR {r['outstanding']:,} due {r['due']} ({r['days_overdue']} days)"
                      for r in rows[:8])
    return (f"Namaste {name}, a gentle reminder from {company_name}: INR {total:,} across {len(rows)} "
            f"invoice(s) is past due.\n{lines}\nPlease share the payment date or UPI reference. Thank you!")


class Udhaar(BaseCell):
    kind = "udhaar"
    task_prefixes = ("udhaar.",)

    async def handle(self, task: Task, ctx) -> list[DecisionRecord]:
        if task.kind != "udhaar.review":
            return []
        me, now, hm = self.cell, ctx.now(), ctx.hivemind
        as_of = date.fromisoformat(task.payload["as_of"]) if task.payload.get("as_of") else now.date()
        items = hm.query("", me.partition_id, partitions=[PARTITION], kinds=[INVOICE_KIND], k=5000,
                         company_id=me.company_id)
        by_client: dict[str, list[tuple[dict, str]]] = defaultdict(list)
        for it in sorted(items, key=lambda i: i.id):
            inv = json.loads(it.content)
            if date.fromisoformat(inv["issued"]) <= as_of:  # no peeking at invoices issued later
                by_client[inv["client_id"]].append((inv, it.id))

        buckets = {b: {"invoices": 0, "amount_inr": 0} for b in BUCKETS}
        clients = []
        for cid, rows in by_client.items():
            rows.sort(key=lambda r: (r[0]["due"], r[0]["invoice_id"]))
            states = [invoice_state(inv, as_of) for inv, _ in rows]
            for s in states:
                if s["bucket"] in buckets:
                    buckets[s["bucket"]]["invoices"] += 1
                    buckets[s["bucket"]]["amount_inr"] += s["outstanding"]
            sc = score_client(states)
            first = rows[0][0]
            recent = any((as_of - date.fromisoformat(inv["issued"])).days <= RECENT_ORDER_DAYS for inv, _ in rows)
            clients.append({
                "client_id": cid, "name": first["client_name"], "tags": list(first["tags"]),
                "outstanding_inr": sum(s["outstanding"] for s in states), "ordering_again": recent,
                "overdue_rows": [s for s in states if s["days_overdue"] > 0],
                "evidence": [mid for _, mid in rows], "high_risk": sc["risk_score"] >= HIGH_RISK, **sc})
        clients.sort(key=lambda c: (-c["risk_score"], c["client_id"]))

        total_out = sum(c["outstanding_inr"] for c in clients)
        total_overdue = sum(c["overdue_inr"] for c in clients)
        out: list[DecisionRecord] = []
        all_ev = sorted({m for c in clients for m in c["evidence"]})
        table = [{"client_id": c["client_id"], "name": c["name"], "tags": c["tags"],
                  "outstanding_inr": c["outstanding_inr"], "overdue_inr": c["overdue_inr"],
                  "worst_days_overdue": c["worst_days_overdue"], "risk_score": c["risk_score"],
                  "high_risk": c["high_risk"]} for c in clients]
        out.append(DecisionRecord(
            id=new_id("dec"), company_id=me.company_id, cell_id=me.id, partition_id=PARTITION,
            decision_type="udhaar.summary", capability=CAP_SUMMARY,
            proposed_action=ProposedAction(
                kind="udhaar.record_summary", capability=CAP_SUMMARY, target_partition=PARTITION,
                params={"as_of": as_of.isoformat(), "ageing": buckets, "total_outstanding_inr": total_out,
                        "total_overdue_inr": total_overdue, "clients": table}),
            rationale=(f"Ageing as of {as_of}: INR {total_out:,} outstanding across {len(clients)} clients, "
                       f"INR {total_overdue:,} overdue. "
                       + ", ".join(f"{b}: INR {v['amount_inr']:,} ({v['invoices']})" for b, v in buckets.items())),
            evidence_memory_ids=all_ev, created_at=now))
        ctx.record_cost(model="deterministic", purpose="udhaar.ageing")

        for c in clients:
            if c["overdue_inr"] <= 0:
                continue
            family = FAMILY_TAG in c["tags"]
            amount = Money(amount=Decimal(str(c["overdue_inr"])).quantize(Decimal("0.01")), currency=Currency.INR)
            rec_id = new_id("dec")
            biz_name = ctx.config.name.replace(" (SYNTHETIC demo company)", "").strip() or "Dum & Co. Biryani"
            prompt = (f"Write a short, polite payment reminder (English, Indian catering business) to "
                      f"{c['name']} for INR {c['overdue_inr']:,} overdue, worst {c['worst_days_overdue']} days.")
            res = llm.complete(ctx, purpose="udhaar.draft", prompt=prompt,
                               fallback=reminder_text(c["name"], c["overdue_rows"], c["overdue_inr"], biz_name),
                               decision_id=rec_id)
            ev = c["evidence"]
            out.append(DecisionRecord(
                id=rec_id, company_id=me.company_id, cell_id=me.id, partition_id=PARTITION,
                decision_type="udhaar.reminder", capability=CAP_REMIND,
                proposed_action=ProposedAction(
                    kind="udhaar.send_reminder", capability=CAP_REMIND, amount=amount, target_partition=PARTITION,
                    external_facing=True, reversible=True, tags=list(c["tags"]), draft=res.text,
                    params={"client_id": c["client_id"], "client_name": c["name"], "as_of": as_of.isoformat(),
                            "risk_score": c["risk_score"], "worst_days_overdue": c["worst_days_overdue"],
                            "avg_days_late_settled": c["avg_days_late_settled"], "trend_days": c["trend_days"],
                            "invoice_ids": [r["invoice_id"] for r in c["overdue_rows"]], "llm_stub": res.stub}),
                rationale=(f"{c['name']} has INR {c['overdue_inr']:,} overdue, worst {c['worst_days_overdue']} "
                           f"days; risk {c['risk_score']}/100."
                           + (" Family client: policy forbids chasing, the owner calls personally." if family else "")),
                evidence_memory_ids=ev, token_cost=res.tokens_in + res.tokens_out, cost_usd=res.cost_usd,
                reward_estimate={"cash": float(amount.amount / Decimal(str(max(total_overdue, 1))))},
                created_at=now))
            if c["high_risk"] and c["ordering_again"] and not family:
                out.append(DecisionRecord(
                    id=new_id("dec"), company_id=me.company_id, cell_id=me.id, partition_id=PARTITION,
                    decision_type="udhaar.hold", capability=CAP_HOLD,
                    proposed_action=ProposedAction(
                        kind="udhaar.hold_credit", capability=CAP_HOLD, amount=amount, target_partition=PARTITION,
                        external_facing=False, reversible=True, tags=list(c["tags"]),
                        params={"client_id": c["client_id"], "client_name": c["name"], "as_of": as_of.isoformat(),
                                "risk_score": c["risk_score"], "overdue_inr": c["overdue_inr"],
                                "rule": "advance payment required for new orders until overdue is cleared"}),
                    rationale=(f"{c['name']} is high risk ({c['risk_score']}/100, INR {c['overdue_inr']:,} overdue, "
                               f"{c['worst_days_overdue']} days) and has ordered in the last {RECENT_ORDER_DAYS} "
                               f"days. Hold credit: new orders need advance payment until cleared."),
                    evidence_memory_ids=ev, reward_estimate={"cash": 0.5, "customer": -0.1}, created_at=now))
        return out

    async def apply(self, decision: DecisionRecord, ctx) -> dict:
        p = decision.proposed_action
        meta = {"decision_id": decision.id, "outbox": "simulated"}
        if p.kind == "udhaar.send_reminder":
            kind, content, modality = "udhaar_reminder", p.draft or "", Modality.TEXT
            meta |= {"client_id": p.params["client_id"], "overdue_inr": float(p.amount.amount) if p.amount else 0.0}
        elif p.kind == "udhaar.hold_credit":
            kind, modality = "credit_hold", Modality.TEXT
            content = f"Credit hold on {p.params['client_name']}: {p.params['rule']}"
            meta |= {"client_id": p.params["client_id"], "active": True}
        else:
            kind, modality, content = "udhaar_summary", Modality.TABLE, json.dumps(p.params, sort_keys=True)
            meta |= {"as_of": p.params["as_of"]}
        item = MemoryItem(
            id=new_id("mem"), company_id=decision.company_id, partition_id=PARTITION, residency=Residency.IN,
            modality=modality, kind=kind, content=content, metadata=meta,
            source_ref=f"cell:{self.cell.id}", author_cell_id=self.cell.id, created_at=ctx.now())
        ctx.hivemind.write(item, self.cell.id)
        ctx.hivemind.link(decision.id, [item.id])
        return {"memory_id": item.id, "kind": kind, "outbox": "simulated"}
