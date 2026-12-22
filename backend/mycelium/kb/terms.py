"""The platform terms as a knowledge-base document, so a dispute can quote the clause it relies on.

The document is generated from ``domain/platform_terms.py``: the numbers a dispute quotes cannot drift from the
numbers the reconciler computes with. SYNTHETIC terms, not real Swiggy or Zomato contracts.

On Meko the document is uploaded to the knowledge base and Meko's search picks the clause. The wording always
comes from this module, and if Meko's top hit is not the expected clause (or there is no Meko) the clause is taken
from here and marked ``found_by: local``, so a dispute never quotes the wrong one.
"""

from __future__ import annotations

import logging

from ..domain.platform_terms import CANCEL_COMPENSATION_SHARE, COMMISSION_RATE, PLATFORM_FAULT_REASONS, PLATFORMS

log = logging.getLogger("mycelium.kb")
FILENAME = "platform-terms.md"
TITLE = "SYNTHETIC platform settlement terms"


def clauses() -> dict[str, str]:
    reasons = " or ".join(sorted(r.replace("_", " ") for r in PLATFORM_FAULT_REASONS))
    out = {f"{p}-commission": (f"{p.title()} charges commission at {COMMISSION_RATE[p]:.0%} of the gross item value, "
                               "deducted once per order.") for p in PLATFORMS}
    out["platform-fault-refunds"] = (f"A refund for {reasons} is the platform's fault and is never charged to the "
                                     "restaurant.")
    out["cancel-after-prep"] = ("When a customer cancels after preparation has started, the platform pays the "
                                f"restaurant {CANCEL_COMPENSATION_SHARE:.0%} of the gross item value.")
    out["settlement-completeness"] = "Every delivered order is paid in the settlement that covers its delivery date."
    return out


def document() -> str:
    return f"# {TITLE}\n\n" + "".join(f"## {cid}\n{text}\n\n" for cid, text in clauses().items())


# finding kind -> (clause id, the question put to the knowledge base)
_LOOKUP = {
    "wrong_commission_rate": ("{platform}-commission", "{platform} commission charged at the wrong rate"),
    "duplicate_deduction": ("{platform}-commission", "{platform} commission deducted twice for one order"),
    "platform_fault_refund_charged": ("platform-fault-refunds", "refund for late delivery charged to the restaurant"),
    "uncompensated_cancel_after_prep": ("cancel-after-prep", "customer cancelled after preparation, no compensation"),
    "missing_order": ("settlement-completeness", "delivered order missing from the settlement payment"),
}


def _clause_of(chunk: str) -> str:
    section = next((line for line in chunk.splitlines() if line.startswith("Section:")), "")
    return section.rsplit(">", 1)[-1].strip()


def cite(hivemind, requester_partition: str, platform: str, kinds: list[str]) -> list[dict]:
    """One entry per clause the findings rely on: ``{clause, text, found_by}``."""
    search = getattr(hivemind, "search_knowledge", None)  # only the Meko hivemind has a knowledge base
    texts, out = clauses(), {}
    for kind in kinds:
        if kind not in _LOOKUP:
            continue
        clause, question = (part.format(platform=platform) for part in _LOOKUP[kind])
        if clause in out:
            continue
        found_by = "local"
        if search:
            try:
                hits = search(FILENAME, document(), question, requester_partition, limit=3)
                if hits and _clause_of(hits[0]) == clause:
                    found_by = "meko"
            except Exception:  # a knowledge-base outage must not stop a reconciliation
                log.warning("knowledge base lookup failed; using the local terms", exc_info=True)
        out[clause] = {"clause": clause, "text": texts[clause], "found_by": found_by}
    return list(out.values())
