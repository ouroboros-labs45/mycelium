"""One-click 'why' export: everything behind one decision as a Markdown page an owner or auditor can keep."""

from __future__ import annotations

from ..contracts.events import EventType

_EVENTS = {EventType.DECISION_PROPOSED, EventType.DECISION_APPROVED, EventType.DECISION_REJECTED,
           EventType.DECISION_EXECUTED, EventType.DECISION_DENIED}


def _money(a) -> str:
    return f"{a.currency} {float(a.amount):,.2f}" if a is not None else "-"


def _pred(title: str, p) -> list[str]:
    if p is None:
        return []
    out = [f"### {title} ({p.source.value}, confidence {p.confidence:.0%}, horizon {p.horizon_days}d)", ""]
    out += [f"- {k}: {v:,.2f}" for k, v in p.outcomes.items()]
    if p.drivers_used:
        out.append(f"- drivers used: {', '.join(p.drivers_used)}")
    out += [f"- ASSUMED: {a}" for a in p.assumptions]
    if p.rationale:
        out.append(f"- {p.rationale}")
    return out + [""]


def why_markdown(org, rec) -> str:
    cell = org.cells.get(rec.cell_id)
    act = rec.proposed_action
    lines = [f"# Why: {rec.decision_type} ({rec.id})", "",
             f"Company `{rec.company_id}` · cell **{cell.name if cell else rec.cell_id}** · partition "
             f"`{rec.partition_id}` · created {rec.created_at:%Y-%m-%d %H:%M} (sim time)", "",
             "## What it proposed", "",
             f"- action: `{act.kind}` on capability `{rec.capability}`",
             f"- amount: {_money(act.amount)} · external-facing: {'yes' if act.external_facing else 'no'} · "
             f"reversible: {'yes' if act.reversible else 'no'}",
             f"- status: **{rec.approval_status.value}**" + (f" by {rec.approved_by}" if rec.approved_by else ""),
             ""]
    if act.params:
        lines += ["| param | value |", "|---|---|"]
        lines += [f"| {k} | {str(v)[:120]} |" for k, v in act.params.items() if k != "from_shared_memory"]
        lines.append("")
    if act.draft:
        lines += ["Draft (not sent unless executed):", "", *[f"> {x}" for x in act.draft.splitlines()], ""]
    lines += ["## Reasoning", "", rec.rationale or "-", ""]
    if rec.routed_to.value != "none" or rec.route_rationale:
        lines += [f"Routed to **{rec.routed_to.value}**. {rec.route_rationale}".rstrip(), ""]
    if shared := act.params.get("from_shared_memory"):
        lines += ["## Learned from another cell", "",
                  "These claims exist only because another cell wrote down why the refund happened.", "",
                  "| order | claim INR | cause | learned from | memory |", "|---|---|---|---|---|"]
        for s in shared:
            by = org.cells.get(s["author_cell_id"])
            lines.append(f"| {s['order_id']} | {s['claim_inr']} | {s['reason']} | "
                         f"{by.name if by else s['author_cell_id']} | `{s['memory_id']}` |")
        lines.append("")
    lines += _pred("World Engine prediction", rec.world_prediction) + _pred("LLM prediction", rec.llm_prediction)
    if rec.policy:
        p = rec.policy
        lines += ["## Policy guard", "", f"- verdict: {p.verdict.value} · executor: {p.executor.value} · "
                  f"autonomy: {p.effective_autonomy.name if p.effective_autonomy is not None else '-'}"]
        lines += [f"- human-touch line: `{x}`" for x in p.matched_line_ids]
        lines += [f"- {x}" for x in p.reasons] + [""]
    trace = org.hivemind.trace(rec.id, rec.partition_id)
    lines += [f"## Evidence ({len(trace)} memories)", "", "| id | kind | partition | residency | source | synthetic |",
              "|---|---|---|---|---|---|"]
    for m in trace:
        lines.append(f"| `{m.id}` | {m.kind} | {m.partition_id} | {m.residency.value} | {m.source_ref or '-'} | "
                     f"{'yes' if m.synthetic else 'no'} |")
    lines.append("")
    hist = [e for e in org.bus.replay(org.config.id) if e.type in _EVENTS
            and (e.payload.get("decision_id") or e.payload.get("id")) == rec.id]
    if hist:
        lines += ["## History", ""]
        for e in hist:
            who = e.payload.get("by")
            why = e.payload.get("reason")
            lines.append(f"- {e.sim_time:%Y-%m-%d %H:%M} {e.type.value}" + (f" by {who}" if who else "")
                         + (f": {why}" if why else ""))
        lines.append("")
    lines += ["## Cost", "", f"- tokens: {rec.token_cost:,} · USD {rec.cost_usd:.4f}", ""]
    if rec.actual_outcome:
        o = rec.actual_outcome
        lines += ["## What actually happened", "", f"- source: {o.source.value}"]
        lines += [f"- {k}: {v}" for k, v in o.values.items()] + [""]
    lines += ["---", "Exported from Mycelium's glass box. Data in this demo is SYNTHETIC unless a source says otherwise."]
    return "\n".join(lines) + "\n"
