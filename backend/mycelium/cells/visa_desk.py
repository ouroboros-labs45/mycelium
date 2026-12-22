"""Visa Desk: checks a pilgrim group's visa documents and drafts the next step.

Task ``visa.check`` (payload ``{application_memory_id}``). The cell reads one ``visa_application`` memory
(``dept:ops``) and runs deterministic checks: every document the visa type requires is present, and the
earliest passport expiry leaves at least ``PASSPORT_MIN_VALIDITY_DAYS`` beyond the travel date. It proposes:
  * ``visa.check_documents``     internal report (AUTO by default), written back as a ``visa_check`` memory.
  * ``visa.request_documents``   when something is wrong: a polite message to the client listing exactly what is
                                 missing (external-facing, owner/approver sees it first).
  * ``visa.submit_application``  when everything is in order: the submission draft. Seed line
                                 ``visa_submission_human_only`` (capability prefix ``visa.submit``, external)
                                 makes PolicyGuard leave it PENDING for a person, always: the portal belongs
                                 to a human.
``params.cluster`` is the visa type, so the evolution engine can see which kind of visa dominates the work.
"""

from __future__ import annotations

import json
from datetime import date, timedelta

from .. import llm
from ..contracts.cell import Task
from ..contracts.common import Residency, new_id
from ..contracts.decision import DecisionRecord, ProposedAction
from ..contracts.hivemind import MemoryItem, Modality
from ..domain.umrah import PARTITION_OPS, PASSPORT_MIN_VALIDITY_DAYS, REQUIRED_DOCS
from .base import BaseCell

CAP_CHECK, CAP_REQUEST, CAP_SUBMIT = "visa.check_documents", "visa.request_documents", "visa.submit_application"


def check_application(app: dict) -> list[dict]:
    """Pure: the list of issues with one application (empty = clean)."""
    issues: list[dict] = []
    required = REQUIRED_DOCS[app["visa_type"]]
    for doc in required:
        if doc not in app["docs_provided"]:
            issues.append({"issue": "missing_doc", "doc": doc})
    travel = date.fromisoformat(app["travel_date"])
    expiry = date.fromisoformat(app["passport_expiry"])
    if expiry < travel + timedelta(days=PASSPORT_MIN_VALIDITY_DAYS):
        issues.append({"issue": "passport_validity", "expiry": app["passport_expiry"],
                       "needs_valid_until": (travel + timedelta(days=PASSPORT_MIN_VALIDITY_DAYS)).isoformat()})
    return issues


def _issue_text(i: dict) -> str:
    if i["issue"] == "missing_doc":
        return f"{i['doc'].replace('_', ' ')} is missing"
    return (f"a passport expires on {i['expiry']}, it must be valid until at least {i['needs_valid_until']} "
            f"(six months after travel)")


class VisaDesk(BaseCell):
    kind = "visa_desk"
    task_prefixes = ("visa.",)

    async def handle(self, task: Task, ctx) -> list[DecisionRecord]:
        mem = ctx.hivemind.read(task.payload["application_memory_id"], PARTITION_OPS)
        app = json.loads(mem.content)
        issues = check_application(app)
        cluster = app["visa_type"]
        who = f"{app['group_id']} ({app['applicants']} pilgrim(s), {cluster}, attempt {app['attempt']})"
        out: list[DecisionRecord] = []

        report_id = new_id("dec")
        verdict = ("clean: all required documents present and passports valid" if not issues else
                   "; ".join(_issue_text(i) for i in issues))
        out.append(DecisionRecord(
            id=report_id, company_id=ctx.company_id, cell_id=self.cell.id, partition_id=PARTITION_OPS,
            decision_type="visa.check", capability=CAP_CHECK,
            proposed_action=ProposedAction(
                kind="visa.record_check", capability=CAP_CHECK, target_partition=PARTITION_OPS,
                external_facing=False, reversible=True, tags=["visa"],
                params={"application_id": app["application_id"], "group_id": app["group_id"], "cluster": cluster,
                        "attempt": app["attempt"], "issues": issues, "clean": not issues}),
            rationale=f"{who}: {verdict}", evidence_memory_ids=[mem.id], created_at=ctx.now(),
            reward_estimate={"compliance": 1.0}))

        nid = new_id("dec")
        if issues:
            fallback = (f"Dear {app['group_id']} lead, before we can submit your visa application we need: "
                        + "; ".join(_issue_text(i) for i in issues) + ". Please send it today so your travel date holds.")
            res = llm.complete(ctx, purpose="visa.draft", decision_id=nid, fallback=fallback,
                               prompt=f"Draft a short, kind note to an Umrah client about their visa application: {verdict}")
            out.append(DecisionRecord(
                id=nid, company_id=ctx.company_id, cell_id=self.cell.id, partition_id=PARTITION_OPS,
                decision_type="visa.next_step", capability=CAP_REQUEST,
                proposed_action=ProposedAction(
                    kind="visa.request_documents", capability=CAP_REQUEST, target_partition=PARTITION_OPS,
                    external_facing=True, reversible=True, tags=["visa"], draft=res.text,
                    params={"application_id": app["application_id"], "group_id": app["group_id"],
                            "cluster": cluster, "issues": issues, "llm_stub": res.stub}),
                rationale=f"{who} cannot be submitted yet: {verdict}. Ask the client for exactly that.",
                evidence_memory_ids=[mem.id], token_cost=res.tokens_in + res.tokens_out, cost_usd=res.cost_usd,
                reward_estimate={"customer": 0.5, "compliance": 1.0}, created_at=ctx.now()))
        else:
            fallback = (f"Visa submission draft for {app['group_id']}: {app['applicants']} applicant(s), "
                        f"{cluster} visa, travel {app['travel_date']}. All documents verified by the visa desk. "
                        f"Submit on the portal and attach the receipt.")
            res = llm.complete(ctx, purpose="visa.draft", decision_id=nid, fallback=fallback,
                               prompt=f"Draft the visa submission note for {who}.")
            out.append(DecisionRecord(
                id=nid, company_id=ctx.company_id, cell_id=self.cell.id, partition_id=PARTITION_OPS,
                decision_type="visa.next_step", capability=CAP_SUBMIT,
                proposed_action=ProposedAction(
                    kind="visa.submit_application", capability=CAP_SUBMIT, target_partition=PARTITION_OPS,
                    external_facing=True, reversible=False, tags=["visa", "visa_submission"], draft=res.text,
                    params={"application_id": app["application_id"], "group_id": app["group_id"],
                            "cluster": cluster, "llm_stub": res.stub}),
                rationale=f"{who} is clean; submission drafted. Visa submissions are filed by a person.",
                evidence_memory_ids=[mem.id], token_cost=res.tokens_in + res.tokens_out, cost_usd=res.cost_usd,
                reward_estimate={"staff_load": 0.5, "compliance": 1.0}, created_at=ctx.now()))
        return out

    async def apply(self, decision: DecisionRecord, ctx) -> dict:
        p = decision.proposed_action
        if p.kind == "visa.record_check":
            kind, content = "visa_check", json.dumps(p.params, sort_keys=True)
        else:
            kind, content = ("client_message" if p.kind == "visa.request_documents" else "visa_submission_draft",
                             p.draft or "")
        mem = MemoryItem(
            id=new_id("mem"), company_id=decision.company_id, partition_id=PARTITION_OPS, residency=Residency.IN,
            modality=Modality.TABLE if kind == "visa_check" else Modality.TEXT, kind=kind, content=content,
            metadata={"decision_id": decision.id, "application_id": p.params.get("application_id"),
                      "outbox": "simulated"},
            source_ref=f"cell:{self.cell.id}", author_cell_id=self.cell.id, created_at=ctx.now())
        ctx.hivemind.write(mem, self.cell.id)
        ctx.hivemind.link(decision.id, [mem.id])
        return {"memory_id": mem.id}
