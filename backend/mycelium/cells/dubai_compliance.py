"""Dubai Compliance cell: UAE VAT return preparation & compliance issue detection for ``branch:dubai-karama``.

Task ``compliance.vat_return`` (payload ``{"quarter": "2026-Q4"}``). Reads ONLY UAE-resident memories in
``branch:dubai-karama`` (``dubai_sales_batch`` and ``purchase_invoice``), computes simplified demo UAE FTA
VAT 201 figures in AED using exact Decimal arithmetic, flags compliance issues with evidence memory IDs,
and proposes:
  * ``compliance.prepare_vat_return``  capability ``compliance.vat_return``, tags ``["tax_filing"]``,
                                       amount in AED, draft via StubLLM. Seed line ``uae_tax_filing`` is
                                       ``human_only``, so PolicyGuard always leaves this PENDING for the
                                       accountant (executor=HUMAN).
  * ``compliance.fix_issue``           one internal decision per flagged issue (missing supplier TRN,
                                       refund without tax credit note, platform statement mismatch).

Residency invariant: every memory written by this cell stays in ``branch:dubai-karama`` with
``Residency.UAE``. Nothing UAE-resident ever leaves the UAE partition.
"""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import date
from decimal import Decimal

from .. import llm
from ..contracts.cell import Task
from ..contracts.common import Currency, Money, Residency, new_id
from ..contracts.decision import DecisionRecord, Outcome, OutcomeSource, ProposedAction
from ..contracts.hivemind import MemoryItem, Modality
from ..domain.uae_vat import (
    DEFAULT_QUARTER,
    DEMO_DISCLAIMER,
    MISMATCH_TOLERANCE,
    OUTLET_ID,
    PARTITION,
    PURCHASE_INVOICE_KIND,
    SALES_BATCH_KIND,
    is_valid_uae_trn,
    q2,
    quarter_bounds,
)
from .base import BaseCell

D = Decimal

CAP_VAT_RETURN = "compliance.vat_return"
CAP_FIX_ISSUE = "compliance.fix_issue"


def _in_quarter(day_str: str, start: date, end: date) -> bool:
    d = date.fromisoformat(day_str)
    return start <= d <= end


def compute_vat_return(
    quarter: str,
    batches: list[tuple[dict, str]],
    invoices: list[tuple[dict, str]],
) -> tuple[dict, list[dict]]:
    """Pure deterministic UAE VAT201 (simplified demo) calculation + compliance issue detector."""
    start, end = quarter_bounds(quarter)

    std_sales_net = D("0.00")
    std_sales_vat = D("0.00")
    zero_rated_net = D("0.00")
    exempt_net = D("0.00")
    credited_refund_net = D("0.00")
    credited_refund_vat = D("0.00")
    uncredited_refund_net = D("0.00")
    uncredited_refund_vat = D("0.00")
    order_count = 0
    refund_count = 0

    channel_totals: dict[str, dict[str, Decimal]] = defaultdict(
        lambda: {"net": D("0.00"), "vat": D("0.00"), "gross": D("0.00"), "orders": D("0")}
    )

    issues: list[dict] = []
    issue_seq = 0

    def add_issue(
        *,
        issue_type: str,
        ref_id: str,
        severity: str,
        summary: str,
        amount_aed: Decimal,
        vat_impact_aed: Decimal,
        evidence_memory_ids: list[str],
        recommended_action: str,
        details: dict,
    ) -> None:
        nonlocal issue_seq
        issue_seq += 1
        issues.append({
            "issue_id": f"iss_{quarter.lower().replace('-', '_')}_{issue_seq:03d}",
            "issue_type": issue_type,
            "ref_id": ref_id,
            "severity": severity,
            "summary": summary,
            "amount_aed": str(q2(amount_aed)),
            "vat_impact_aed": str(q2(vat_impact_aed)),
            "evidence_memory_ids": evidence_memory_ids,
            "recommended_action": recommended_action,
            "details": details,
        })

    for batch, mem_id in sorted(batches, key=lambda pair: (pair[0].get("period_start", ""), pair[1])):
        batch_channel_net: dict[str, Decimal] = defaultdict(lambda: D("0.00"))
        batch_channel_vat: dict[str, Decimal] = defaultdict(lambda: D("0.00"))
        batch_channel_gross: dict[str, Decimal] = defaultdict(lambda: D("0.00"))
        batch_channel_count: dict[str, int] = defaultdict(int)

        for o in batch.get("orders", []):
            if not _in_quarter(o["date"], start, end):
                continue
            net, vat, gross = D(o["net_aed"]), D(o["vat_aed"]), D(o["gross_aed"])
            ch = o["channel"]
            order_count += 1
            treatment = o["tax_treatment"]
            if treatment == "standard":
                std_sales_net += net
                std_sales_vat += vat
            elif treatment == "zero_rated":
                zero_rated_net += net
            elif treatment == "exempt":
                exempt_net += net
            batch_channel_net[ch] += net
            batch_channel_vat[ch] += vat
            batch_channel_gross[ch] += gross
            batch_channel_count[ch] += 1
            channel_totals[ch]["net"] += net
            channel_totals[ch]["vat"] += vat
            channel_totals[ch]["gross"] += gross
            channel_totals[ch]["orders"] += D("1")

        for r in batch.get("refunds", []):
            if not _in_quarter(r["date"], start, end):
                continue
            refund_count += 1
            r_net, r_vat, r_gross = D(r["net_aed"]), D(r["vat_aed"]), D(r["gross_aed"])
            if r.get("credit_note_id"):
                credited_refund_net += r_net
                credited_refund_vat += r_vat
            else:
                # Under UAE FTA rules, output VAT cannot be reduced without a valid Tax Credit Note.
                uncredited_refund_net += r_net
                uncredited_refund_vat += r_vat
                add_issue(
                    issue_type="refund_missing_credit_note",
                    ref_id=r["refund_id"],
                    severity="high",
                    summary=(
                        f"Refund {r['refund_id']} ({r['channel']}, order {r['order_id']}, AED {q2(r_gross)}) "
                        f"has no tax credit note; output VAT adjustment of AED {q2(r_vat)} is excluded."
                    ),
                    amount_aed=r_gross,
                    vat_impact_aed=r_vat,
                    evidence_memory_ids=[mem_id],
                    recommended_action=(
                        f"Issue a UAE Tax Credit Note for refund {r['refund_id']} (order {r['order_id']}, "
                        f"net AED {q2(r_net)}, VAT AED {q2(r_vat)}) so output VAT can be lawfully adjusted."
                    ),
                    details={
                        "batch_id": batch.get("batch_id"),
                        "refund_id": r["refund_id"],
                        "order_id": r["order_id"],
                        "channel": r["channel"],
                        "date": r["date"],
                        "net_aed": str(q2(r_net)),
                        "vat_aed": str(q2(r_vat)),
                    },
                )

        for st in batch.get("platform_statements", []):
            ch = st["channel"]
            rec_net = q2(batch_channel_net[ch])
            rec_vat = q2(batch_channel_vat[ch])
            rec_gross = q2(batch_channel_gross[ch])
            rep_net = q2(D(st["reported_net_aed"]))
            rep_vat = q2(D(st["reported_vat_aed"]))
            rep_gross = q2(D(st["reported_gross_aed"]))
            diff_gross = q2(rep_gross - rec_gross)
            diff_vat = q2(rep_vat - rec_vat)
            if abs(diff_gross) > MISMATCH_TOLERANCE:
                add_issue(
                    issue_type="platform_statement_mismatch",
                    ref_id=st["statement_id"],
                    severity="high",
                    summary=(
                        f"{ch.title()} statement {st['statement_id']} ({st['period_start']} to {st['period_end']}) "
                        f"reports AED {rep_gross} gross vs AED {rec_gross} recorded (diff AED {diff_gross}, "
                        f"VAT impact AED {abs(diff_vat)})."
                    ),
                    amount_aed=abs(diff_gross),
                    vat_impact_aed=abs(diff_vat),
                    evidence_memory_ids=[mem_id],
                    recommended_action=(
                        f"Reconcile {ch.title()} statement {st['statement_id']} against POS order logs for "
                        f"{st['period_start']}–{st['period_end']} and post any missing sales before VAT filing."
                    ),
                    details={
                        "batch_id": batch.get("batch_id"),
                        "statement_id": st["statement_id"],
                        "channel": ch,
                        "period_start": st["period_start"],
                        "period_end": st["period_end"],
                        "recorded_orders": batch_channel_count[ch],
                        "reported_orders": st.get("reported_order_count"),
                        "recorded_net_aed": str(rec_net),
                        "reported_net_aed": str(rep_net),
                        "recorded_gross_aed": str(rec_gross),
                        "reported_gross_aed": str(rep_gross),
                        "diff_gross_aed": str(diff_gross),
                        "diff_vat_aed": str(diff_vat),
                    },
                )

    recoverable_expenses_net = D("0.00")
    recoverable_input_vat = D("0.00")
    non_recoverable_expenses_net = D("0.00")
    non_recoverable_input_vat = D("0.00")
    invoice_count = 0

    for inv, mem_id in sorted(invoices, key=lambda pair: (pair[0].get("date", ""), pair[0].get("invoice_id", ""))):
        if not _in_quarter(inv["date"], start, end):
            continue
        invoice_count += 1
        net, vat, gross = D(inv["net_aed"]), D(inv["vat_aed"]), D(inv["gross_aed"])
        trn = inv.get("supplier_trn")
        if is_valid_uae_trn(trn):
            recoverable_expenses_net += net
            recoverable_input_vat += vat
        else:
            non_recoverable_expenses_net += net
            non_recoverable_input_vat += vat
            if vat > D("0.00"):
                add_issue(
                    issue_type="missing_supplier_trn",
                    ref_id=inv["invoice_id"],
                    severity="medium",
                    summary=(
                        f"Purchase invoice {inv['invoice_id']} from {inv['supplier_name']} ({inv['date']}, "
                        f"gross AED {q2(gross)}) is missing a valid 15-digit UAE supplier TRN; "
                        f"AED {q2(vat)} input VAT is non-recoverable."
                    ),
                    amount_aed=gross,
                    vat_impact_aed=vat,
                    evidence_memory_ids=[mem_id],
                    recommended_action=(
                        f"Request a compliant Tax Invoice bearing a valid 15-digit UAE TRN from "
                        f"{inv['supplier_name']} for {inv['invoice_id']} to recover AED {q2(vat)} input VAT."
                    ),
                    details={
                        "invoice_id": inv["invoice_id"],
                        "supplier_name": inv["supplier_name"],
                        "supplier_trn": trn,
                        "date": inv["date"],
                        "category": inv.get("category"),
                        "net_aed": str(q2(net)),
                        "vat_aed": str(q2(vat)),
                        "gross_aed": str(q2(gross)),
                    },
                )

    box_1b_supplies = q2(std_sales_net - credited_refund_net)
    box_1b_vat = q2(std_sales_vat - credited_refund_vat)
    box_4_zero_rated = q2(zero_rated_net)
    box_5_exempt = q2(exempt_net)
    box_8_total_supplies = q2(box_1b_supplies + box_4_zero_rated + box_5_exempt)
    box_8_total_output_vat = box_1b_vat
    box_9_expenses = q2(recoverable_expenses_net)
    box_9_input_vat = q2(recoverable_input_vat)
    box_12_due_tax = box_8_total_output_vat
    box_13_recoverable_tax = box_9_input_vat
    box_14_net_payable = q2(box_12_due_tax - box_13_recoverable_tax)

    vat_return = {
        "outlet_id": OUTLET_ID,
        "quarter": quarter,
        "period_start": start.isoformat(),
        "period_end": end.isoformat(),
        "currency": "AED",
        "simplified_demo": True,
        "disclaimer": DEMO_DISCLAIMER,
        "output_vat_aed": str(box_12_due_tax),
        "recoverable_input_vat_aed": str(box_13_recoverable_tax),
        "non_recoverable_input_vat_aed": str(q2(non_recoverable_input_vat)),
        "uncredited_refund_vat_aed": str(q2(uncredited_refund_vat)),
        "net_vat_payable_aed": str(box_14_net_payable),
        "counts": {
            "batches": len(batches),
            "orders": order_count,
            "refunds": refund_count,
            "purchase_invoices": invoice_count,
            "issues": len(issues),
        },
        "vat201_boxes": {
            "box_1b_dubai_standard_rated_supplies_aed": str(box_1b_supplies),
            "box_1b_dubai_standard_rated_vat_aed": str(box_1b_vat),
            "box_4_zero_rated_supplies_aed": str(box_4_zero_rated),
            "box_5_exempt_supplies_aed": str(box_5_exempt),
            "box_8_total_supplies_aed": str(box_8_total_supplies),
            "box_8_total_output_vat_aed": str(box_8_total_output_vat),
            "box_9_standard_rated_expenses_aed": str(box_9_expenses),
            "box_9_recoverable_input_vat_aed": str(box_9_input_vat),
            "box_12_total_due_tax_aed": str(box_12_due_tax),
            "box_13_total_recoverable_tax_aed": str(box_13_recoverable_tax),
            "box_14_net_vat_payable_aed": str(box_14_net_payable),
        },
        "channel_breakdown": {
            ch: {
                "orders": int(vals["orders"]),
                "net_aed": str(q2(vals["net"])),
                "vat_aed": str(q2(vals["vat"])),
                "gross_aed": str(q2(vals["gross"])),
            }
            for ch, vals in sorted(channel_totals.items())
        },
    }
    return vat_return, issues


def vat_return_draft_text(vat_return: dict, issues: list[dict]) -> str:
    boxes = vat_return["vat201_boxes"]
    lines = [
        f"UAE FTA VAT 201 DRAFT (SIMPLIFIED DEMO) — {vat_return['outlet_id']} ({vat_return['quarter']})",
        f"Tax Period: {vat_return['period_start']} to {vat_return['period_end']} | Currency: AED",
        f"Note: {vat_return['disclaimer']}",
        "",
        "VAT on Sales and All Other Outputs:",
        f"  Box 1b (Dubai standard-rated supplies, 5%): AED {boxes['box_1b_dubai_standard_rated_supplies_aed']} "
        f"| Output VAT: AED {boxes['box_1b_dubai_standard_rated_vat_aed']}",
        f"  Box 4  (Zero-rated supplies, 0%):           AED {boxes['box_4_zero_rated_supplies_aed']}",
        f"  Box 5  (Exempt supplies):                   AED {boxes['box_5_exempt_supplies_aed']}",
        f"  Box 8  (Total supplies / Output VAT):       AED {boxes['box_8_total_supplies_aed']} "
        f"| Output VAT: AED {boxes['box_8_total_output_vat_aed']}",
        "",
        "VAT on Expenses and All Other Inputs:",
        f"  Box 9  (Standard-rated expenses, valid TRN): AED {boxes['box_9_standard_rated_expenses_aed']} "
        f"| Recoverable Input VAT: AED {boxes['box_9_recoverable_input_vat_aed']}",
        f"  Excluded non-recoverable input VAT (missing TRN): AED {vat_return['non_recoverable_input_vat_aed']}",
        "",
        "Net VAT Due:",
        f"  Box 12 (Total value of due tax):            AED {boxes['box_12_total_due_tax_aed']}",
        f"  Box 13 (Total value of recoverable tax):    AED {boxes['box_13_total_recoverable_tax_aed']}",
        f"  Box 14 (Payable tax for the period):        AED {boxes['box_14_net_vat_payable_aed']}",
    ]
    if issues:
        lines.append("")
        lines.append(f"Compliance Issues Flagged for Accountant Review ({len(issues)}):")
        for iss in issues:
            lines.append(f"  - [{iss['issue_type']}] {iss['summary']}")
    lines.append("")
    lines.append("Prepared for UAE accountant review and manual submission on the FTA EmaraTax portal.")
    return "\n".join(lines)


class DubaiCompliance(BaseCell):
    kind = "dubai_compliance"
    task_prefixes = ("compliance.",)

    async def handle(self, task: Task, ctx) -> list[DecisionRecord]:
        if task.kind != "compliance.vat_return":
            return []

        me, now, hm = self.cell, ctx.now(), ctx.hivemind
        quarter = task.payload.get("quarter") or DEFAULT_QUARTER
        start, end = quarter_bounds(quarter)

        raw_batches = hm.query(
            "",
            me.partition_id,
            partitions=[PARTITION],
            kinds=[SALES_BATCH_KIND],
            k=500,
            company_id=me.company_id,
        )
        raw_invoices = hm.query(
            "",
            me.partition_id,
            partitions=[PARTITION],
            kinds=[PURCHASE_INVOICE_KIND],
            k=5000,
            company_id=me.company_id,
        )

        batches: list[tuple[dict, str]] = []
        for item in raw_batches:
            data = json.loads(item.content)
            if data.get("quarter") == quarter or (
                data.get("period_start") and data.get("period_end")
                and date.fromisoformat(data["period_start"]) <= end
                and date.fromisoformat(data["period_end"]) >= start
            ):
                batches.append((data, item.id))

        invoices: list[tuple[dict, str]] = []
        for item in raw_invoices:
            data = json.loads(item.content)
            if data.get("quarter") == quarter or (
                data.get("date") and _in_quarter(data["date"], start, end)
            ):
                invoices.append((data, item.id))

        vat_return, issues = compute_vat_return(quarter, batches, invoices)
        ctx.record_cost(model="deterministic", purpose="compliance.vat_return")

        # Persist UAE-resident working paper strictly inside branch:dubai-karama.
        workpaper = MemoryItem(
            id=new_id("mem"),
            company_id=me.company_id,
            partition_id=PARTITION,
            residency=Residency.UAE,
            modality=Modality.TABLE,
            kind="vat_return_workpaper",
            content=json.dumps({"vat_return": vat_return, "issues": issues}, sort_keys=True),
            metadata={
                "outlet_id": OUTLET_ID,
                "quarter": quarter,
                "net_vat_payable_aed": vat_return["net_vat_payable_aed"],
                "issues": len(issues),
                "simplified_demo": True,
            },
            source_ref=f"cell:{me.id}",
            author_cell_id=me.id,
            created_at=now,
            synthetic=any(i.synthetic for i in (*raw_batches, *raw_invoices)),
        )
        workpaper_id = hm.write(workpaper, me.id)

        vat_dec_id = new_id("dec")
        prompt = (
            f"Draft a concise UAE FTA VAT 201 cover summary (simplified demo) for {OUTLET_ID} "
            f"quarter {quarter}. Output VAT AED {vat_return['output_vat_aed']}, "
            f"recoverable input VAT AED {vat_return['recoverable_input_vat_aed']}, "
            f"net VAT payable AED {vat_return['net_vat_payable_aed']}, "
            f"issues flagged: {len(issues)}."
        )
        res = llm.complete(
            ctx,
            purpose="compliance.vat_return_draft",
            prompt=prompt,
            fallback=vat_return_draft_text(vat_return, issues),
            decision_id=vat_dec_id,
        )

        net_payable = D(vat_return["net_vat_payable_aed"])
        all_evidence = sorted({mid for _, mid in batches} | {mid for _, mid in invoices}) + [workpaper_id]

        vat_decision = DecisionRecord(
            id=vat_dec_id,
            company_id=me.company_id,
            cell_id=me.id,
            partition_id=PARTITION,
            decision_type="compliance.prepare_vat_return",
            capability=CAP_VAT_RETURN,
            proposed_action=ProposedAction(
                kind="compliance.prepare_vat_return",
                capability=CAP_VAT_RETURN,
                params={
                    "quarter": quarter,
                    "outlet_id": OUTLET_ID,
                    "workpaper_memory_id": workpaper_id,
                    "simplified_demo": True,
                    "disclaimer": DEMO_DISCLAIMER,
                    "output_vat_aed": vat_return["output_vat_aed"],
                    "recoverable_input_vat_aed": vat_return["recoverable_input_vat_aed"],
                    "non_recoverable_input_vat_aed": vat_return["non_recoverable_input_vat_aed"],
                    "uncredited_refund_vat_aed": vat_return["uncredited_refund_vat_aed"],
                    "net_vat_payable_aed": vat_return["net_vat_payable_aed"],
                    "vat201_boxes": vat_return["vat201_boxes"],
                    "issue_count": len(issues),
                    "issue_ids": [iss["issue_id"] for iss in issues],
                    "llm_stub": res.stub,
                },
                amount=Money(amount=abs(net_payable), currency=Currency.AED),
                target_partition=PARTITION,
                external_facing=True,
                reversible=False,
                tags=["tax_filing"],
                draft=res.text,
            ),
            rationale=(
                f"Simplified demo UAE VAT 201 for {OUTLET_ID} ({quarter}): "
                f"output VAT AED {vat_return['output_vat_aed']}, "
                f"recoverable input VAT AED {vat_return['recoverable_input_vat_aed']}, "
                f"net payable AED {vat_return['net_vat_payable_aed']}; "
                f"{len(issues)} compliance issue(s) flagged. Awaiting UAE accountant submission."
            ),
            evidence_memory_ids=all_evidence,
            token_cost=res.tokens_in + res.tokens_out,
            cost_usd=res.cost_usd,
            reward_estimate={"compliance": 1.0},
            actual_outcome=Outcome(
                source=OutcomeSource.ARITHMETIC,
                observed_at=now,
                values={
                    "output_vat_aed": float(D(vat_return["output_vat_aed"])),
                    "recoverable_input_vat_aed": float(D(vat_return["recoverable_input_vat_aed"])),
                    "non_recoverable_input_vat_aed": float(D(vat_return["non_recoverable_input_vat_aed"])),
                    "uncredited_refund_vat_aed": float(D(vat_return["uncredited_refund_vat_aed"])),
                    "net_vat_payable_aed": float(net_payable),
                    "issues": float(len(issues)),
                },
                note="deterministic simplified UAE FTA VAT201 arithmetic",
            ),
            created_at=now,
        )

        out: list[DecisionRecord] = [vat_decision]
        for iss in issues:
            out.append(DecisionRecord(
                id=new_id("dec"),
                company_id=me.company_id,
                cell_id=me.id,
                partition_id=PARTITION,
                decision_type="compliance.fix_issue",
                capability=CAP_FIX_ISSUE,
                proposed_action=ProposedAction(
                    kind="compliance.fix_issue",
                    capability=CAP_FIX_ISSUE,
                    params={
                        "quarter": quarter,
                        "outlet_id": OUTLET_ID,
                        "issue_id": iss["issue_id"],
                        "issue_type": iss["issue_type"],
                        "ref_id": iss["ref_id"],
                        "severity": iss["severity"],
                        "amount_aed": iss["amount_aed"],
                        "vat_impact_aed": iss["vat_impact_aed"],
                        "workpaper_memory_id": workpaper_id,
                        "details": iss["details"],
                    },
                    amount=Money(amount=D(iss["vat_impact_aed"]), currency=Currency.AED),
                    target_partition=PARTITION,
                    external_facing=False,
                    reversible=True,
                    tags=["compliance", iss["issue_type"]],
                    draft=iss["recommended_action"],
                ),
                rationale=iss["summary"],
                evidence_memory_ids=list(iss["evidence_memory_ids"]),
                reward_estimate={"compliance": 0.25},
                created_at=now,
            ))

        return out

    async def apply(self, decision: DecisionRecord, ctx) -> dict:
        """All writes stay strictly in ``branch:dubai-karama`` with ``Residency.UAE``."""
        p = decision.proposed_action
        if p.kind == "compliance.fix_issue":
            kind = "compliance_issue_action"
            modality = Modality.TABLE
            content = json.dumps({
                "decision_id": decision.id,
                "issue_id": p.params.get("issue_id"),
                "issue_type": p.params.get("issue_type"),
                "ref_id": p.params.get("ref_id"),
                "action": p.draft or "",
                "status": "queued_internal",
            }, sort_keys=True)
            meta = {
                "decision_id": decision.id,
                "issue_id": p.params.get("issue_id"),
                "issue_type": p.params.get("issue_type"),
                "outbox": "simulated",
            }
        else:
            kind = "vat_filing_pack"
            modality = Modality.TEXT
            content = p.draft or ""
            meta = {
                "decision_id": decision.id,
                "quarter": p.params.get("quarter"),
                "outbox": "simulated",
            }

        item = MemoryItem(
            id=new_id("mem"),
            company_id=decision.company_id,
            partition_id=PARTITION,
            residency=Residency.UAE,
            modality=modality,
            kind=kind,
            content=content,
            metadata=meta,
            source_ref=f"cell:{self.cell.id}",
            author_cell_id=self.cell.id,
            created_at=ctx.now(),
        )
        ctx.hivemind.write(item, self.cell.id)
        ctx.hivemind.link(decision.id, [item.id])
        return {"memory_id": item.id, "kind": kind, "partition_id": PARTITION, "outbox": "simulated"}
