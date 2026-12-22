"""Tests for synthetic reviews + RatingsSleuth cell (runtime constructed directly)."""

import asyncio
import json
from datetime import date, datetime, timezone

import pytest

from mycelium.cells import RUNTIMES
from mycelium.cells.ratings_sleuth import RatingsSleuth, classify_themes
from mycelium.contracts import Autonomy, CellRole, Partition, PartitionKind, Residency, Task
from mycelium.contracts.decision import ApprovalStatus
from mycelium.contracts.hivemind import MemoryItem, Modality
from mycelium.runtime.organism import Organism
from mycelium.seed import load_company
from mycelium.synth.reviews import Review, generate_reviews, to_memory_items

START_DATE = date(2026, 11, 30)  # 4 weeks: Nov 30 .. Dec 27
SIM_NOW = datetime(2026, 12, 28, 9, 0, tzinfo=timezone.utc)
HYD_BRANCHES = {"hyd-banjara", "hyd-gachibowli", "hyd-tolichowki", "hyd-kondapur"}


def run(coro):
    return asyncio.run(coro)


def _make_org(tmp_path, *, seed: int = 42, reviews: list[Review] | None = None):
    base_cfg = load_company()
    cfg = base_cfg.model_copy(update={
        "partitions": [
            *base_cfg.partitions,
            Partition(id="dept:customer", kind=PartitionKind.DEPT, residency=Residency.IN, parent_id="global"),
        ],
        "autonomy_defaults": {
            **base_cfg.autonomy_defaults,
            "ratings.report": Autonomy.AUTO,
            "ratings.reply": Autonomy.APPROVE,
        },
    })
    org = Organism(
        cfg,
        tmp_path / "ratings.db",
        sim_start=SIM_NOW,
        runtimes={**RUNTIMES, RatingsSleuth.kind: RatingsSleuth},
    )
    orch = org.spawn_cell(
        "orchestrator",
        name="Orchestrator",
        role=CellRole.ORCHESTRATOR,
        partition_id="global",
        capabilities=["org.route"],
        cell_id="cell_orchestrator",
    )
    org.spawn_cell(
        "ratings_sleuth",
        name="Ratings Sleuth",
        role=CellRole.WORKER,
        partition_id="dept:customer",
        parent_id=orch.id,
        cell_id="cell_ratings_sleuth",
        capabilities=["ratings.report", "ratings.reply"],
    )
    revs = generate_reviews(seed=seed, start_date=START_DATE, weeks=4) if reviews is None else reviews
    items = to_memory_items(revs, cfg.id, start_date=START_DATE)
    org.ingest(items)
    return cfg, org, revs, items


def test_synth_reviews_determinism_and_memory_items():
    r1 = generate_reviews(seed=42, start_date=START_DATE, weeks=4)
    r2 = generate_reviews(seed=42, start_date=START_DATE, weeks=4)
    assert r1 == r2
    assert r1 != generate_reviews(seed=99, start_date=START_DATE, weeks=4)
    assert {r.branch_id for r in r1} == HYD_BRANCHES
    assert {r.platform for r in r1} == {"swiggy", "zomato"}
    assert all(1 <= r.stars <= 5 for r in r1)
    assert len({r.review_id for r in r1}) == len(r1)

    items = to_memory_items(r1, "co_dum_pukht_demo", start_date=START_DATE)
    assert len(items) == 4 * 4  # 4 branches x 4 weeks
    assert items == to_memory_items(r2, "co_dum_pukht_demo", start_date=START_DATE)
    for m in items:
        assert m.kind == "review_batch"
        assert m.modality == Modality.TABLE
        assert m.residency == Residency.IN
        assert m.partition_id.startswith("branch:hyd-")
        assert m.synthetic is True
        body = json.loads(m.content)
        assert body["review_count"] == len(body["reviews"]) > 0


@pytest.mark.parametrize("seed", [7, 42, 2026])
def test_finds_both_planted_causes_and_no_false_positives(tmp_path, seed):
    cfg, org, _, items = _make_org(tmp_path, seed=seed)
    batch_ids_by_branch = {
        b: {m.id for m in items if m.partition_id == f"branch:{b}"}
        for b in HYD_BRANCHES
    }

    decs = run(org.submit(Task(
        id="t_inv",
        company_id=cfg.id,
        kind="ratings.investigate",
        payload={"as_of": "2026-12-27"},
    )))
    reports = [d for d in decs if d.decision_type == "ratings.root_cause_report"]
    replies = [d for d in decs if d.decision_type == "ratings.reply_reviews"]

    # Exactly the two planted branches are flagged; stable branches (banjara, kondapur) have no false causes.
    assert {d.proposed_action.params["branch_id"] for d in reports} == {"hyd-gachibowli", "hyd-tolichowki"}
    assert {d.proposed_action.params["branch_id"] for d in replies} == {"hyd-gachibowli", "hyd-tolichowki"}

    by_branch = {d.proposed_action.params["branch_id"]: d for d in reports}
    gac = by_branch["hyd-gachibowli"]
    tol = by_branch["hyd-tolichowki"]

    # Gachibowli: cold/late tied to late_night orders
    assert gac.proposed_action.params["theme"] == "temperature"
    assert gac.proposed_action.params["theme_shares"].get("delay", 0) > 0.3
    assert gac.proposed_action.params["dominant_slot"] == "late_night"
    assert gac.proposed_action.params["share"] >= 0.5
    assert gac.proposed_action.params["rating_drop"] > 0.3
    assert len(gac.proposed_action.params["sample_review_ids"]) > 0

    # Tolichowki: less meat / portion complaints
    assert tol.proposed_action.params["theme"] == "portion"
    assert tol.proposed_action.params["share"] >= 0.5
    assert tol.proposed_action.params["rating_drop"] > 0.3
    assert len(tol.proposed_action.params["sample_review_ids"]) > 0

    # Evidence traces back to the exact review_batch memory ids
    for d in reports + replies:
        branch = d.proposed_action.params["branch_id"]
        assert set(d.evidence_memory_ids) == batch_ids_by_branch[branch]
        traced = org.hivemind.trace(d.id, "dept:customer")
        traced_batches = {m.id for m in traced if m.kind == "review_batch"}
        assert traced_batches == batch_ids_by_branch[branch]

    org.close()


def test_policy_stubllm_cost_and_approval_flow(tmp_path):
    cfg, org, _, _ = _make_org(tmp_path, seed=42)
    decs = run(org.submit(Task(
        id="t_flow",
        company_id=cfg.id,
        kind="ratings.investigate",
        payload={"as_of": "2026-12-27"},
    )))
    reports = [d for d in decs if d.decision_type == "ratings.root_cause_report"]
    replies = [d for d in decs if d.decision_type == "ratings.reply_reviews"]

    assert reports and all(d.approval_status == ApprovalStatus.AUTO for d in reports)
    assert all(d.proposed_action.external_facing is False for d in reports)
    assert all(d.capability == "ratings.report" for d in reports)

    assert replies and all(d.approval_status == ApprovalStatus.PENDING for d in replies)
    assert all(d.proposed_action.external_facing is True for d in replies)
    assert all(d.capability == "ratings.reply" for d in replies)
    for r in replies:
        assert r.proposed_action.draft and r.proposed_action.params["branch_id"] in r.proposed_action.draft
        assert r.proposed_action.params["llm_stub"] is True
        assert r.token_cost > 0 and r.cost_usd > 0
        assert "builtin.irreversible_external" in r.policy.matched_line_ids

    summary = org.costs.summary(cfg.id)
    assert summary["cell_ratings_sleuth"]["tokens"] > 0
    assert summary["cell_ratings_sleuth"]["cost_usd"] > 0

    # Approve one external reply -> executes simulated outbox and links review_reply memory
    approved = run(org.approve(replies[0].id))
    assert approved.approval_status == ApprovalStatus.EXECUTED
    traced_kinds = {m.kind for m in org.hivemind.trace(replies[0].id, "dept:customer")}
    assert {"review_batch", "review_reply"} <= traced_kinds
    org.close()


def test_as_of_before_week3_has_no_drops_and_branch_filter_works(tmp_path):
    cfg, org, _, _ = _make_org(tmp_path, seed=42)

    # End of week 2: before planted causes begin
    early = run(org.submit(Task(
        id="t_w2",
        company_id=cfg.id,
        kind="ratings.investigate",
        payload={"as_of": "2026-12-13"},
    )))
    assert early == []

    # Week 3, filtered to a single planted branch
    w3_tol = run(org.submit(Task(
        id="t_w3_tol",
        company_id=cfg.id,
        kind="ratings.investigate",
        payload={"branch_id": "hyd-tolichowki", "as_of": "2026-12-20"},
    )))
    assert {d.decision_type for d in w3_tol} == {"ratings.root_cause_report", "ratings.reply_reviews"}
    assert all(d.proposed_action.params["branch_id"] == "hyd-tolichowki" for d in w3_tol)
    assert w3_tol[0].proposed_action.params["theme"] == "portion"

    # Week 3, filtered to a stable branch
    w3_ban = run(org.submit(Task(
        id="t_w3_ban",
        company_id=cfg.id,
        kind="ratings.investigate",
        payload={"branch_id": "hyd-banjara", "as_of": "2026-12-20"},
    )))
    assert w3_ban == []
    org.close()


def test_moderate_drop_under_0_3_reports_without_reply(tmp_path):
    # Construct 2 weeks for one branch: avg 4.50 -> 4.25 (drop = 0.25, >= 0.20 and <= 0.30).
    w1 = [
        Review(
            review_id=f"rev_w1_{i}", branch_id="hyd-banjara", platform="swiggy",
            order_id=f"SWI-BAN-261130-{i:04d}", stars=5 if i < 10 else 4,
            text="Great dum biryani as always.", date=date(2026, 12, 1), slot="dinner",
        )
        for i in range(20)
    ]
    w2 = [
        Review(
            review_id=f"rev_w2_{i}", branch_id="hyd-banjara", platform="zomato",
            order_id=f"ZOM-BAN-261207-{i:04d}",
            stars=2 if i < 2 else (5 if i < 12 else 4),
            text="Container popped open and packaging leaked." if i < 2 else "Good biryani.",
            date=date(2026, 12, 8), slot="dinner",
        )
        for i in range(20)
    ]
    # w1 avg = (10*5 + 10*4)/20 = 4.50; w2 avg = (2*2 + 10*5 + 8*4)/20 = 86/20 = 4.30 -> drop 0.20 (let's make drop 0.25)
    w2[19] = w2[19].model_copy(update={"stars": 3, "text": "Average meal."})
    # w2 avg = 85/20 = 4.25 -> drop = 0.25 stars

    cfg, org, _, _ = _make_org(tmp_path, reviews=w1 + w2)
    decs = run(org.submit(Task(
        id="t_mod",
        company_id=cfg.id,
        kind="ratings.investigate",
        payload={"branch_id": "hyd-banjara", "as_of": "2026-12-13"},
    )))
    assert [d.decision_type for d in decs] == ["ratings.root_cause_report"]
    assert decs[0].proposed_action.params["theme"] == "packaging"
    assert decs[0].proposed_action.params["rating_drop"] == pytest.approx(0.25, abs=0.01)
    org.close()


def test_classify_themes_distinguishes_late_night_from_delay():
    assert classify_themes("Late night order arrived cold.") == ["temperature"]
    assert set(classify_themes("Late night order arrived cold and 40 mins late.")) == {"temperature", "delay"}
    assert classify_themes("Way less meat and small portion.") == ["portion"]
    assert classify_themes("Delivery rider was rude.") == ["rider"]
