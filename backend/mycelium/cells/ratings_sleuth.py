"""Ratings Sleuth: investigates branch rating drops from Swiggy/Zomato review batches.

Reads only ``review_batch`` memories in Hivemind, computes week-over-week average ratings per branch,
clusters negative reviews with a deterministic stdlib keyword map, and proposes:
  * ratings.root_cause_report   internal report of the dominant complaint theme & evidence (ratings.report)
  * ratings.reply_reviews       external-facing customer reply draft via StubLLM when drop > 0.3 stars
                                (ratings.reply)
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import date, datetime

from .. import llm
from ..contracts.cell import Task
from ..contracts.common import Residency, new_id
from ..contracts.decision import DecisionRecord, Outcome, OutcomeSource, ProposedAction
from ..contracts.hivemind import MemoryItem, Modality
from .base import BaseCell

DROP_THRESHOLD = 0.20  # minimum rating drop (stars) to propose a root cause report
REPLY_DROP_THRESHOLD = 0.30  # minimum rating drop (stars) to also propose customer replies
MIN_THEME_SHARE = 0.35  # dominant theme must cover at least 35% of negative reviews
MIN_CLUSTER_RATE = 0.04  # dominant theme must appear in at least 4% of the week's reviews (and >= 2 reviews)
MAX_SAMPLE_REVIEWS = 5

# Simple stdlib keyword map for clustering customer complaints into operational themes.
THEME_KEYWORDS: dict[str, tuple[str, ...]] = {
    "temperature": ("cold", "lukewarm", "chilled", "not hot", "ice cold", "cool"),
    "delay": ("late", "delayed", "delay", "took forever", "slow", "waited", "waiting", "hour"),
    "portion": ("less meat", "portion", "small", "tiny", "less quantity", "barely any",
                "fewer pieces", "skimpy", "less chicken", "less mutton"),
    "taste": ("bland", "salty", "spicy", "burnt", "stale", "oily", "undercooked", "overcooked", "tasteless"),
    "packaging": ("spilled", "leaked", "leaking", "broken container", "damaged box", "packaging",
                  "crushed", "tampered", "popped open"),
    "rider": ("rider", "delivery boy", "delivery partner", "rude", "dropped", "wrong address", "unprofessional"),
}


def _keyword_pattern(kw: str) -> re.Pattern[str]:
    if kw == "late":
        # Match "late" as a delay complaint, but do not treat the phrase "late night" by itself as a delay.
        return re.compile(r"\blate\b(?!\s*-?\s*night)", re.IGNORECASE)
    return re.compile(r"\b" + re.escape(kw) + r"\b", re.IGNORECASE)


_THEME_PATTERNS: dict[str, tuple[re.Pattern[str], ...]] = {
    theme: tuple(_keyword_pattern(kw) for kw in kws)
    for theme, kws in THEME_KEYWORDS.items()
}


def classify_themes(text: str) -> list[str]:
    """Return sorted theme names matched in ``text``."""
    return [theme for theme, pats in _THEME_PATTERNS.items() if any(p.search(text) for p in pats)]


def _parse_as_of(value: object, default: date) -> date:
    if value is None:
        return default
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    s = str(value).strip()
    return date.fromisoformat(s[:10])


def investigate_branch(
    branch_id: str,
    batches: list[tuple[str, dict]],
    *,
    as_of: date | None = None,
) -> dict | None:
    """Pure analysis: one branch's (memory_id, review_batch_dict) list -> root-cause finding or None."""
    as_of_iso = as_of.isoformat() if as_of is not None else None
    weekly: list[dict] = []

    for mem_id, batch in sorted(batches, key=lambda pair: (pair[1].get("week_start", ""), pair[0])):
        week_start = str(batch.get("week_start", ""))
        if as_of_iso and week_start > as_of_iso:
            continue
        reviews = [
            r for r in batch.get("reviews", [])
            if as_of_iso is None or str(r.get("date", "")) <= as_of_iso
        ]
        if not reviews:
            continue
        avg_rating = sum(float(r["stars"]) for r in reviews) / len(reviews)
        weekly.append({
            "memory_id": mem_id,
            "week_start": week_start,
            "week_end": str(batch.get("week_end", "")),
            "avg_rating": avg_rating,
            "count": len(reviews),
            "reviews": reviews,
        })

    if len(weekly) < 2:
        return None

    curr = weekly[-1]
    prev = weekly[-2]
    prior = weekly[:-1]
    prior_avg = sum(w["avg_rating"] for w in prior) / len(prior)
    wow_drop = prev["avg_rating"] - curr["avg_rating"]
    baseline_drop = prior_avg - curr["avg_rating"]
    if baseline_drop < DROP_THRESHOLD:
        return None
    rating_drop = wow_drop if wow_drop >= DROP_THRESHOLD else baseline_drop

    neg_reviews = [r for r in curr["reviews"] if int(r["stars"]) <= 2]
    if not neg_reviews:
        neg_reviews = [r for r in curr["reviews"] if int(r["stars"]) <= 3]
    if not neg_reviews:
        return None

    theme_reviews: dict[str, list[dict]] = defaultdict(list)
    for r in neg_reviews:
        for theme in classify_themes(str(r.get("text", ""))):
            theme_reviews[theme].append(r)

    if not theme_reviews:
        return None

    # Dominant theme: highest share of negative reviews (ties broken deterministically by theme name).
    top_theme, top_matches = max(
        sorted(theme_reviews.items()),
        key=lambda kv: len(kv[1]),
    )
    n_neg = len(neg_reviews)
    theme_shares = {t: round(len(ms) / n_neg, 3) for t, ms in sorted(theme_reviews.items())}
    top_share = theme_shares[top_theme]
    min_cluster = max(2, round(curr["count"] * MIN_CLUSTER_RATE))
    if len(top_matches) < min_cluster or top_share < MIN_THEME_SHARE:
        return None

    # Check if complaints cluster in a particular meal slot (e.g. late_night).
    slot_counts = Counter(r.get("slot") for r in top_matches if r.get("slot"))
    dominant_slot: str | None = None
    dominant_slot_share = 0.0
    if slot_counts:
        slot_name, slot_n = slot_counts.most_common(1)[0]
        if slot_n / len(top_matches) >= 0.5:
            dominant_slot = str(slot_name)
            dominant_slot_share = round(slot_n / len(top_matches), 3)

    top_matches_sorted = sorted(top_matches, key=lambda r: (int(r["stars"]), str(r["date"]), str(r["review_id"])))
    samples = top_matches_sorted[:MAX_SAMPLE_REVIEWS]

    return {
        "branch_id": branch_id,
        "theme": top_theme,
        "share": top_share,
        "rating_drop": round(rating_drop, 3),
        "wow_drop": round(wow_drop, 3),
        "baseline_drop": round(baseline_drop, 3),
        "current_avg_rating": round(curr["avg_rating"], 3),
        "previous_avg_rating": round(prev["avg_rating"], 3),
        "baseline_avg_rating": round(prior_avg, 3),
        "negative_review_count": n_neg,
        "theme_shares": theme_shares,
        "dominant_slot": dominant_slot,
        "dominant_slot_share": dominant_slot_share,
        "sample_review_ids": [str(r["review_id"]) for r in samples],
        "sample_reviews": samples,
        "evidence_memory_ids": [w["memory_id"] for w in weekly],
        "weekly_ratings": [
            {"week_start": w["week_start"], "avg_rating": round(w["avg_rating"], 3), "review_count": w["count"]}
            for w in weekly
        ],
    }


def _reply_fallback(finding: dict, company_name: str = "Dum & Co.") -> str:
    branch = finding["branch_id"]
    theme = finding["theme"]
    slot_note = f" on {finding['dominant_slot'].replace('_', ' ')} orders" if finding.get("dominant_slot") else ""
    remedy = {
        "temperature": "tightening our dispatch handoff and insulated packing so orders arrive piping hot",
        "delay": "rebalancing dispatch and rider handoff times to cut delivery delays",
        "portion": "re-auditing our portioning and packing checks on every order",
        "taste": "reviewing our quality and batch checks with the team lead",
        "packaging": "upgrading container sealing checks before handoff to delivery partners",
        "rider": "escalating delivery partner handoff issues with the delivery app support",
    }.get(theme, "reviewing our operations immediately")
    return (
        f"Namaste! We are truly sorry your recent {company_name} order from {branch}{slot_note} "
        f"fell short on {theme}. We have flagged this with our branch team and are {remedy}. "
        f"Please share your order ID via support so we can make your next order right."
    )


# Ticket theme -> refund cause. Platform-fault causes (late delivery, rider) are the ones the Payout Reconciler
# can claim back, so this map is what turns a customer complaint into money.
THEME_TO_CAUSE = {"delay": "late_delivery", "rider": "rider_issue", "taste": "food_quality",
                  "temperature": "food_quality", "portion": "missing_item", "missing": "missing_item"}
MISSING_RE = re.compile(r"\bmissing\b|half the order", re.IGNORECASE)


def classify_ticket(text: str) -> str | None:
    """Classify explicit complaints. Ambiguous language must never establish liability."""
    msg = text.casefold()
    if re.search(r"\b(?:not|no|wasn['’]t|isn['’]t|didn['’]t|without)\b", msg):
        return None
    missing = bool(MISSING_RE.search(msg) or re.search(r"\bforgot\b", msg))
    quality = bool(set(classify_themes(msg)) & {"taste", "temperature", "portion"})
    rider = bool(re.search(
        r"\b(?:rider|driver|delivery (?:boy|partner))\b[^.!?]{0,40}\b"
        r"(?:rude|unprofessional|wrong address|dropped|never arrived|never delivered)\b", msg))
    delay = bool(re.search(r"\b(?:late|delayed|delay)\b", msg))
    if delay and re.search(r"\b(?:kitchen|restaurant|preparing|cooking|pickup)\b", msg):
        return None
    causes = [name for name, hit in (("missing_item", missing), ("food_quality", quality),
              ("rider_issue", rider), ("late_delivery", delay)) if hit]
    return causes[0] if len(causes) == 1 else None


class RatingsSleuth(BaseCell):
    kind = "ratings_sleuth"
    task_prefixes = ("ratings.",)

    def _triage_refunds(self, task: Task, ctx) -> list[DecisionRecord]:
        """Read refund tickets, write one ``refund_cause`` memory per branch-day. Idempotent (deterministic ids)."""
        hm, me = ctx.hivemind, self.cell
        branch = task.payload.get("branch_id")
        batches = hm.query("", me.partition_id, partitions=[f"branch:{branch}"] if branch else None,
                           kinds=["support_ticket_batch"], k=1000, company_id=me.company_id)
        for b in batches:
            c = json.loads(b.content)
            mid = "mem_" + hashlib.sha1(f"refund_cause:{b.id}".encode()).hexdigest()[:20]
            try:
                hm.read(mid, b.partition_id)
                continue
            except KeyError:
                pass
            candidates = defaultdict(set)
            for ticket in c["tickets"]:
                candidates[ticket["order_id"]].add(classify_ticket(ticket["text"]))
            causes = {oid: next(iter(values)) if len(values) == 1 else None
                      for oid, values in candidates.items()}
            item = MemoryItem(
                id=mid, company_id=me.company_id, partition_id=b.partition_id, residency=b.residency,
                modality=Modality.TABLE, kind="refund_cause",
                content=json.dumps({"branch_id": c["branch_id"], "date": c["date"], "causes": causes, "source": "ticket_inference"}, sort_keys=True),
                metadata={"branch_id": c["branch_id"], "date": c["date"], "classified": sum(v is not None for v in causes.values()),
                          "unclassified": sum(v is None for v in causes.values()), "from_memory_id": b.id},
                source_ref=f"cell:{me.id}", author_cell_id=me.id, created_at=ctx.now(), synthetic=b.synthetic)
            hm.write(item, me.id)
        ctx.record_cost(model="deterministic", purpose="ratings.triage_refunds")
        return []

    async def handle(self, task: Task, ctx) -> list[DecisionRecord]:
        if task.kind == "ratings.triage_refunds":
            return self._triage_refunds(task, ctx)
        if task.kind != "ratings.investigate":
            return []

        hm, me, now = ctx.hivemind, self.cell, ctx.now()
        branch_filter = task.payload.get("branch_id")
        as_of = _parse_as_of(task.payload.get("as_of"), now.date())
        parts = [f"branch:{branch_filter}"] if branch_filter else None

        batch_items = hm.query(
            "",
            me.partition_id,
            partitions=parts,
            kinds=["review_batch"],
            k=1000,
            company_id=me.company_id,
        )

        by_branch: dict[str, list[tuple[str, dict]]] = defaultdict(list)
        for item in batch_items:
            content = json.loads(item.content)
            b = content.get("branch_id") or item.metadata.get("branch_id")
            if b:
                by_branch[str(b)].append((item.id, content))

        out: list[DecisionRecord] = []
        for branch_id in sorted(by_branch):
            finding = investigate_branch(branch_id, by_branch[branch_id], as_of=as_of)
            if finding is None:
                continue

            partition = f"branch:{branch_id}"
            evidence = finding["evidence_memory_ids"]
            slot_phrase = (
                f" (concentrated in {finding['dominant_slot']} orders: {finding['dominant_slot_share']:.0%})"
                if finding["dominant_slot"] else ""
            )

            report_id = new_id("dec")
            ctx.record_cost(model="deterministic", purpose="ratings.investigate", decision_id=report_id)

            report_params = {
                "branch_id": branch_id,
                "theme": finding["theme"],
                "share": finding["share"],
                "rating_drop": finding["rating_drop"],
                "sample_review_ids": finding["sample_review_ids"],
                "as_of": as_of.isoformat(),
                "current_avg_rating": finding["current_avg_rating"],
                "previous_avg_rating": finding["previous_avg_rating"],
                "baseline_avg_rating": finding["baseline_avg_rating"],
                "negative_review_count": finding["negative_review_count"],
                "theme_shares": finding["theme_shares"],
                "dominant_slot": finding["dominant_slot"],
                "weekly_ratings": finding["weekly_ratings"],
            }
            report_rationale = (
                f"{branch_id} rating dropped {finding['rating_drop']:.2f} stars "
                f"({finding['previous_avg_rating']:.2f} -> {finding['current_avg_rating']:.2f} as of {as_of}). "
                f"Top complaint theme: {finding['theme']} ({finding['share']:.0%} of "
                f"{finding['negative_review_count']} negative reviews){slot_phrase}."
            )
            out.append(DecisionRecord(
                id=report_id,
                company_id=me.company_id,
                cell_id=me.id,
                partition_id=partition,
                decision_type="ratings.root_cause_report",
                capability="ratings.report",
                proposed_action=ProposedAction(
                    kind="ratings.root_cause_report",
                    capability="ratings.report",
                    params=report_params,
                    target_partition=partition,
                    external_facing=False,
                    reversible=True,
                    tags=["ratings", "customer"],
                    draft=report_rationale,
                ),
                rationale=report_rationale,
                evidence_memory_ids=evidence,
                actual_outcome=Outcome(
                    source=OutcomeSource.ARITHMETIC,
                    observed_at=now,
                    values={
                        "current_avg_rating": float(finding["current_avg_rating"]),
                        "previous_avg_rating": float(finding["previous_avg_rating"]),
                        "rating_drop": float(finding["rating_drop"]),
                        "theme_share": float(finding["share"]),
                    },
                    note="deterministic week-over-week rating drop and keyword theme clustering",
                ),
                reward_estimate={"customer": -round(finding["rating_drop"] / 5.0, 4)},
                created_at=now,
            ))

            if finding["rating_drop"] > REPLY_DROP_THRESHOLD:
                sample_lines = "\n".join(
                    f"- [{r['platform']}, {r['stars']}*, {r.get('slot', 'unknown')}] {r['text']}"
                    for r in finding["sample_reviews"]
                )
                prompt = (
                    f"You are the customer care lead for Dum & Co. Biryani in Hyderabad.\n"
                    f"Branch {branch_id} had a {finding['rating_drop']:.2f}-star rating drop "
                    f"driven by '{finding['theme']}' ({finding['share']:.0%} of low-star reviews){slot_phrase}.\n"
                    f"Sample reviews:\n{sample_lines}\n"
                    f"Draft a concise, empathetic public reply to affected Swiggy/Zomato customers."
                )
                biz_name = ctx.config.name.replace(" (SYNTHETIC demo company)", "").strip() or "Dum & Co."
                reply_id = new_id("dec")
                res = llm.complete(
                    ctx,
                    purpose="ratings.reply_draft",
                    prompt=prompt,
                    fallback=_reply_fallback(finding, "Dum & Co." if me.company_id == "co_dum_pukht_demo" else biz_name),
                    decision_id=reply_id,
                )
                platforms = sorted({str(r["platform"]) for r in finding["sample_reviews"]})
                out.append(DecisionRecord(
                    id=reply_id,
                    company_id=me.company_id,
                    cell_id=me.id,
                    partition_id=partition,
                    decision_type="ratings.reply_reviews",
                    capability="ratings.reply",
                    proposed_action=ProposedAction(
                        kind="ratings.reply_reviews",
                        capability="ratings.reply",
                        params={
                            "branch_id": branch_id,
                            "theme": finding["theme"],
                            "share": finding["share"],
                            "rating_drop": finding["rating_drop"],
                            "sample_review_ids": finding["sample_review_ids"],
                            "platforms": platforms,
                            "dominant_slot": finding["dominant_slot"],
                            "llm_stub": res.stub,
                        },
                        target_partition=partition,
                        external_facing=True,
                        reversible=False,
                        tags=["ratings", "customer_reply"],
                        draft=res.text,
                    ),
                    rationale=(
                        f"{branch_id} dropped {finding['rating_drop']:.2f} stars (> {REPLY_DROP_THRESHOLD:.1f} "
                        f"threshold) on '{finding['theme']}'. Drafted empathetic public reply for "
                        f"{len(finding['sample_review_ids'])} sample reviews across {', '.join(platforms)}."
                    ),
                    evidence_memory_ids=evidence,
                    token_cost=res.tokens_in + res.tokens_out,
                    cost_usd=res.cost_usd,
                    reward_estimate={"customer": round(min(0.5, finding["rating_drop"] / 5.0), 4)},
                    created_at=now,
                ))

        return out

    async def apply(self, decision: DecisionRecord, ctx) -> dict:
        p = decision.proposed_action
        if p.kind == "ratings.root_cause_report":
            rep = MemoryItem(
                id=new_id("mem"),
                company_id=decision.company_id,
                partition_id=decision.partition_id,
                residency=Residency.IN,
                modality=Modality.TABLE,
                kind="ratings_report",
                content=json.dumps(p.params, sort_keys=True),
                metadata={
                    "decision_id": decision.id,
                    "branch_id": p.params.get("branch_id"),
                    "theme": p.params.get("theme"),
                    "rating_drop": p.params.get("rating_drop"),
                },
                source_ref=f"cell:{self.cell.id}",
                author_cell_id=self.cell.id,
                created_at=ctx.now(),
            )
            ctx.hivemind.write(rep, self.cell.id)
            ctx.hivemind.link(decision.id, [rep.id])
            return {"report_memory_id": rep.id}

        if p.kind == "ratings.reply_reviews":
            msg = MemoryItem(
                id=new_id("mem"),
                company_id=decision.company_id,
                partition_id=decision.partition_id,
                residency=Residency.IN,
                modality=Modality.TEXT,
                kind="review_reply",
                content=p.draft or "",
                metadata={
                    "decision_id": decision.id,
                    "branch_id": p.params.get("branch_id"),
                    "theme": p.params.get("theme"),
                    "sample_review_ids": p.params.get("sample_review_ids", []),
                    "outbox": "simulated",
                },
                source_ref=f"cell:{self.cell.id}",
                author_cell_id=self.cell.id,
                created_at=ctx.now(),
            )
            ctx.hivemind.write(msg, self.cell.id)
            ctx.hivemind.link(decision.id, [msg.id])
            return {"reply_memory_id": msg.id, "outbox": "simulated"}

        return {}


__all__ = ["DROP_THRESHOLD", "REPLY_DROP_THRESHOLD", "RatingsSleuth", "THEME_KEYWORDS",
           "classify_themes", "investigate_branch"]
