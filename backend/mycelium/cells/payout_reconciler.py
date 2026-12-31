"""Payout Reconciler: Swiggy/Zomato payout statements vs our own orders (deterministic arithmetic).

Reads only Hivemind memory (order batches + payout statements) and the public platform terms.
Proposes two kinds of decisions per statement:
  * payout.reconcile      record the reconciliation (internal, AUTO by default)
  * payout.raise_dispute  send a dispute to the platform for the money we are owed (external; owner-gated
                          when >= INR 2,000 by the company's human-touch line)
No LLM is needed, so the cost meter shows this cell at zero tokens, which is the point.
"""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import date
from decimal import Decimal

from ..contracts.cell import Task
from ..contracts.common import Currency, Money, Residency, new_id
from ..contracts.decision import DecisionRecord, Outcome, OutcomeSource, ProposedAction
from ..contracts.hivemind import MemoryItem, Modality
from ..kb import cite
from ..domain.platform_terms import (CANCEL_COMPENSATION_SHARE, COMMISSION_RATE, PG_FEE_RATE, PLATFORM_FAULT_REASONS, PLATFORMS,
                                      TCS_RATE, TDS_RATE, q2)
from .base import BaseCell

D = Decimal


def reconcile_statement(stmt: dict, orders: dict[str, dict]) -> list[dict]:
    """Pure function: one statement + our orders -> findings. Each finding is money the platform owes us."""
    platform, branch = stmt["platform"], stmt["branch_id"]
    rate = COMMISSION_RATE[platform]
    findings: list[dict] = []
    in_stmt = {l["order_id"] for l in stmt["lines"]}
    comp_for = {a["order_id"] for a in stmt["adjustments"] if a["kind"] == "cancel_compensation"}

    def add(kind, oid, expected, actual, note):
        # Charges and credits have opposite directions. Never dispute a saving.
        delta = D(expected) - D(actual) if kind in {"missing_order", "uncompensated_cancel_after_prep"} else D(actual) - D(expected)
        if q2(delta) <= 0:
            return
        findings.append({"kind": kind, "order_id": oid, "expected_inr": str(q2(expected)),
                         "actual_inr": str(q2(actual)), "claim_inr": str(q2(delta)),
                         "note": note})

    for l in stmt["lines"]:
        oid, o = l["order_id"], orders.get(l["order_id"], {})
        charged_rate = D(l["commission_rate"])
        right = q2(D(l["gross"]) * rate)
        fee = q2(D(l["commission"]))
        if fee > right:
            note = (f"commission charged at {charged_rate:.0%} instead of the contracted {rate:.0%}"
                    if charged_rate != rate and q2(D(l["gross"]) * charged_rate) == fee
                    else f"commission INR {fee} exceeds INR {right} at the contracted {rate:.0%}")
            add("wrong_commission_rate", oid, right, fee, note)
        if D(l["refund_charged"]) > 0 and o.get("refund_reason") in PLATFORM_FAULT_REASONS:
            add("platform_fault_refund_charged", oid, D(0), D(l["refund_charged"]),
                f"refund for '{o['refund_reason']}' (platform fault) was charged to us")
    for a in stmt["adjustments"]:
        if a["kind"] == "commission_deduction" and a["order_id"] in in_stmt:
            add("duplicate_deduction", a["order_id"], D(0), -D(a["amount"]),
                "commission deducted twice: once on the line, again as an adjustment")
    for oid, o in sorted(orders.items()):
        if o["platform"] != platform or o["branch_id"] != branch:
            continue
        if o["status"] == "delivered" and oid not in in_stmt:
            # the net the line would have paid us under the contracted terms (same deductions as a settlement line)
            gross, pack, d_rest = D(o["gross"]), D(o["packaging"]), D(o["discount_restaurant"])
            taxable = gross - D(o.get("discount_platform", 0)) - d_rest + pack
            owed = (gross + pack - q2(gross * rate) - q2(gross * PG_FEE_RATE[platform])
                    - q2(taxable * TCS_RATE) - q2(taxable * TDS_RATE) - d_rest)
            add("missing_order", oid, owed, D(0), "delivered order missing from the payout statement")
        if o["status"] == "cancelled_after_prep" and oid not in comp_for:
            add("uncompensated_cancel_after_prep", oid, q2(D(o["gross"]) * CANCEL_COMPENSATION_SHARE), D(0),
                "customer cancelled after we cooked; no compensation credited")
    return findings


def statement_expected_net(stmt: dict) -> tuple[Decimal, Decimal]:
    s = stmt["summary"]
    detail = sum((D(row["net"]) for row in stmt["lines"]), D(0))
    adjustments = sum((D(row["amount"]) for row in stmt["adjustments"]), D(0))
    return detail + adjustments, D(s["net_payout"])


def dispute_text(stmt: dict, findings: list[dict], total: Decimal) -> str:
    head = (f"To {stmt['platform'].title()} partner support: settlement {stmt['statement_id']} "
            f"({stmt['period_start']} to {stmt['period_end']}) is short by INR {total:,.2f}. Details:")
    rows = [f"- {f['order_id']}: {f['note']} (claim INR {f['claim_inr']})" for f in findings[:12]]
    more = [f"- ...and {len(findings) - 12} more, full list attached"] if len(findings) > 12 else []
    return "\n".join([head, *rows, *more, "Please credit this amount in the next settlement."])


class PayoutReconciler(BaseCell):
    kind = "payout_reconciler"
    task_prefixes = ("payout.",)

    async def handle(self, task: Task, ctx) -> list[DecisionRecord]:
        hm, me, now = ctx.hivemind, self.cell, ctx.now()
        branch_filter = task.payload.get("branch_id")
        parts = [f"branch:{branch_filter}"] if branch_filter else None
        stmts = hm.query("", me.partition_id, partitions=parts, kinds=["payout_statement"], k=500,
                         company_id=me.company_id)
        batches = hm.query("", me.partition_id, partitions=parts, kinds=["order_batch"], k=5000,
                           company_id=me.company_id)
        # Order rows don't say WHY a refund happened. The cause comes from shared memory: refund_cause items
        # another cell (Ratings Sleuth) wrote after reading the support tickets. No cause, no platform-fault claim.
        # A real search, not a listing: only causes that are the platform's fault can be claimed back.
        causes = hm.query("refund cause late delivery rider issue", me.partition_id, partitions=parts,
                          kinds=["refund_cause"], k=5000,
                          company_id=me.company_id)
        cause_of: dict[str, str] = {}
        cause_ids: dict[tuple[str, str], str] = {}
        told_by: dict[str, MemoryItem] = {}  # order -> the memory its refund cause came from
        disputed = set()
        for cm in causes:
            c = json.loads(cm.content)
            # Live text is a lead for review, never sufficient proof of fault.
            if not cm.synthetic:
                continue
            for oid, reason in c["causes"].items():
                if not reason or (oid in cause_of and cause_of[oid] != reason):
                    disputed.add(oid)
                else:
                    told_by[oid] = cm
                    cause_of[oid] = reason
            cause_ids[(c["branch_id"], c["date"])] = cm.id
        for oid in disputed:
            cause_of.pop(oid, None)
        orders_by_branch: dict[str, dict[str, dict]] = defaultdict(dict)
        borrowed: set[str] = set()  # orders whose cause is known only from another cell's memory
        batch_ids: dict[tuple[str, str], str] = {}
        for b in batches:
            c = json.loads(b.content)
            batch_ids[(c["branch_id"], c["date"])] = b.id
            for o in c["orders"]:
                if b.synthetic and not o.get("refund_reason") and o["order_id"] in cause_of:
                    o = {**o, "refund_reason": cause_of[o["order_id"]]}
                    if told_by[o["order_id"]].author_cell_id not in (None, me.id):
                        borrowed.add(o["order_id"])
                orders_by_branch[o["branch_id"]][o["order_id"]] = o

        out: list[DecisionRecord] = []
        cited: dict[tuple[str, tuple[str, ...]], list[dict]] = {}  # one lookup per platform and set of finding kinds
        for item in sorted(stmts, key=lambda i: i.metadata.get("statement_id", i.id)):
            stmt = json.loads(item.content)
            branch = stmt["branch_id"]
            if stmt["platform"] not in PLATFORMS:
                continue
            start, end = date.fromisoformat(stmt["period_start"]), date.fromisoformat(stmt["period_end"])
            window_orders = {oid: o for oid, o in orders_by_branch[branch].items()
                             if start.isoformat() <= o["ts"][:10] <= end.isoformat()}
            findings = reconcile_statement(stmt, window_orders)
            total = sum((D(f["claim_inr"]) for f in findings), D(0))
            evidence = [item.id, *sorted({batch_ids[k] for k in batch_ids
                                          if k[0] == branch and start.isoformat() <= k[1] <= end.isoformat()}),
                        *sorted({cause_ids[k] for k in cause_ids
                                 if k[0] == branch and start.isoformat() <= k[1] <= end.isoformat()})]
            partition = f"branch:{branch}"

            report = MemoryItem(
                id=new_id("mem"), company_id=me.company_id, partition_id=partition, residency=Residency.IN,
                modality=Modality.TABLE, kind="reconciliation_report",
                content=json.dumps({"statement_id": stmt["statement_id"], "findings": findings,
                                    "claim_total_inr": str(total)}, sort_keys=True),
                metadata={"statement_id": stmt["statement_id"], "platform": stmt["platform"], "branch_id": branch,
                          "findings": len(findings), "claim_total_inr": float(total)},
                source_ref=f"cell:{me.id}", author_cell_id=me.id, created_at=now,
                synthetic=item.synthetic)
            report_id = hm.write(report, me.id)
            ctx.record_cost(model="deterministic", purpose="reconcile")  # zero tokens, on the meter on purpose

            expected, stated = statement_expected_net(stmt)
            balanced = expected == stated == D(stmt["summary"]["line_net"]) + D(stmt["summary"]["adjustments_total"])
            unique_lines = len({row["order_id"] for row in stmt["lines"]}) == len(stmt["lines"])
            ready = balanced and unique_lines
            kinds = sorted({f["kind"] for f in findings})
            gross = D(stmt["summary"]["gross"]) or D(1)
            recon = DecisionRecord(
                id=new_id("dec"), company_id=me.company_id, cell_id=me.id, partition_id=partition,
                decision_type="payout.reconcile", capability="payout.reconcile",
                proposed_action=ProposedAction(
                    kind="payout.record_reconciliation", capability="payout.reconcile",
                    params={"statement_id": stmt["statement_id"], "report_memory_id": report_id},
                    target_partition=partition),
                rationale=(f"Checked {len(stmt['lines'])} payout lines and {len(window_orders)} of our "
                           f"{stmt['platform']} orders for {branch}: {len(findings)} problem(s)"
                           + (f" ({', '.join(kinds)}), INR {total:,.2f} owed to us." if findings else ".")
                           + (" Check statement totals and duplicate rows before disputing." if not ready else "")),
                evidence_memory_ids=[*evidence, report_id],
                actual_outcome=Outcome(source=OutcomeSource.ARITHMETIC, observed_at=now,
                                       values={"stated_net_inr": float(stated), "summary_check_inr":
                                               float(expected - stated), "claim_inr": float(total),
                                               "findings": float(len(findings))},
                                       note="deterministic recomputation from orders + public terms"),
                created_at=now)
            out.append(recon)
            if not findings or not ready:
                continue
            key = (stmt["platform"], tuple(kinds))
            if key not in cited:
                cited[key] = cite(hm, me.partition_id, stmt["platform"], kinds)
            clauses = cited[key]
            # claims this cell could not have made alone: the glass box shows who it learned each one from
            shared = [{"order_id": f["order_id"], "claim_inr": f["claim_inr"], "reason": cause_of[f["order_id"]],
                       "memory_id": told_by[f["order_id"]].id, "author_cell_id": told_by[f["order_id"]].author_cell_id}
                      for f in findings if f["kind"] == "platform_fault_refund_charged" and f["order_id"] in borrowed]
            draft = dispute_text(stmt, findings, total) + "\n\nTerms relied on:\n" + "\n".join(
                f"- [{c['clause']}] {c['text']}" for c in clauses)
            out.append(DecisionRecord(
                id=new_id("dec"), company_id=me.company_id, cell_id=me.id, partition_id=partition,
                decision_type="payout.dispute", capability="payout.raise_dispute",
                proposed_action=ProposedAction(
                    kind="payout.raise_dispute", capability="payout.raise_dispute",
                    params={"statement_id": stmt["statement_id"], "platform": stmt["platform"],
                            "order_ids": [f["order_id"] for f in findings], "report_memory_id": report_id,
                            "cited_clauses": [{"clause": c["clause"], "found_by": c["found_by"]} for c in clauses],
                            **({"from_shared_memory": shared} if shared else {})},
                    amount=Money(amount=total, currency=Currency.INR), target_partition=partition,
                    external_facing=True, reversible=True, tags=["platform_dispute"],
                    draft=draft),
                rationale=(f"{stmt['platform'].title()} owes {branch} INR {total:,.2f} across {len(findings)} "
                           f"orders. Raising a dispute asks the platform to credit it in the next settlement."),
                evidence_memory_ids=[*evidence, report_id],
                reward_estimate={"cash": float(total / gross), "margin": float(total / gross)},
                created_at=now))
        return out

    async def apply(self, decision: DecisionRecord, ctx) -> dict:
        if decision.proposed_action.kind != "payout.raise_dispute":
            return {"recorded": True}
        # v0: the platform APIs are not connected, so the dispute goes to a simulated outbox in memory.
        p = decision.proposed_action
        ticket = MemoryItem(
            id=new_id("mem"), company_id=decision.company_id, partition_id=decision.partition_id,
            residency=Residency.IN, modality=Modality.TEXT, kind="dispute_ticket", content=p.draft or "",
            metadata={"decision_id": decision.id, "platform": p.params.get("platform"),
                      "statement_id": p.params.get("statement_id"), "claim_inr": float(p.amount.amount),
                      "outbox": "simulated"},
            source_ref=f"cell:{self.cell.id}", author_cell_id=self.cell.id, created_at=ctx.now())
        ctx.hivemind.write(ticket, self.cell.id)
        ctx.hivemind.link(decision.id, [ticket.id])
        return {"dispute_ticket_memory_id": ticket.id, "outbox": "simulated"}
