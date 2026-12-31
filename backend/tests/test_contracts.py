from datetime import datetime, timezone
from decimal import Decimal

import pytest
from pydantic import ValidationError

from mycelium.contracts import (
    Autonomy, Cell, CellRole, CellStatus, CompanyConfig, ConfigPolicyGuard, DecisionRecord, Executor, Money,
    ProposedAction, Verdict, new_id,
)
from mycelium.contracts.common import Currency
from mycelium.seed import load_company

T0 = datetime(2026, 12, 21, tzinfo=timezone.utc)


@pytest.fixture
def cfg() -> CompanyConfig:
    return load_company()


def reconciler(**kw) -> Cell:
    base = dict(
        id="cell_rec", company_id="co", name="Payout Reconciler", role=CellRole.WORKER,
        partition_id="dept:finance",
        capabilities=["payout.reconcile", "payout.raise_dispute", "payout.refund"],
        autonomy={"payout.raise_dispute": Autonomy.AUTO, "payout.refund": Autonomy.AUTO},
    )
    base.update(kw)
    return Cell(**base)


def act(**kw) -> ProposedAction:
    base = dict(kind="payout.raise_dispute", capability="payout.raise_dispute", target_partition="dept:finance")
    base.update(kw)
    return ProposedAction(**base)


def test_seed_config_loads(cfg):
    assert cfg.synthetic
    assert cfg.partition("branch:dubai-karama").residency == "UAE"
    assert abs(sum(cfg.reward_weights.values()) - 1) < 1e-9


def test_reward_weights_must_sum_to_one(cfg):
    data = cfg.model_dump()
    data["reward_weights"] = {"margin": 0.5, "cash": 0.2}
    with pytest.raises(ValidationError):
        CompanyConfig.model_validate(data)


def test_auto_dial_acts_alone_below_a_lines_minimum(cfg):
    """A line with a minimum leaves smaller amounts to the dial. The shipped refund line has none."""
    lines = [h.model_copy(update={"min_amount": Decimal("2000")}) if h.id == "refund_over_2k" else h for h in cfg.human_touch_lines]
    v = ConfigPolicyGuard(cfg.model_copy(update={"human_touch_lines": lines})).check(reconciler(), act(amount=Money(amount=Decimal("450"))))
    assert v.verdict == Verdict.ALLOW and v.executor == Executor.CELL


def test_human_touch_line_beats_auto_dial(cfg):
    v = ConfigPolicyGuard(cfg).check(reconciler(), act(amount=Money(amount=Decimal("2500"))))
    assert v.verdict == Verdict.REQUIRE_APPROVAL
    assert "refund_over_2k" in v.matched_line_ids


def test_aed_amount_converted_for_lines(cfg):
    dubai = reconciler(partition_id="branch:dubai-karama")
    a = act(amount=Money(amount=Decimal("100"), currency=Currency.AED), target_partition="branch:dubai-karama")
    assert ConfigPolicyGuard(cfg).check(dubai, a).verdict == Verdict.REQUIRE_APPROVAL  # 100 AED = 2300 INR


def test_forbid_line_denies(cfg):
    cell = reconciler(capabilities=["udhaar.remind"], autonomy={"udhaar.remind": Autonomy.AUTO})
    a = act(kind="udhaar.send_reminder", capability="udhaar.remind", tags=["family_client"])
    v = ConfigPolicyGuard(cfg).check(cell, a)
    assert v.verdict == Verdict.DENY and "udhaar_regular_clients" in v.matched_line_ids


def test_builtin_staff_line_is_human_only(cfg):
    cell = reconciler(capabilities=["kitchen.roster"], autonomy={"kitchen.roster": Autonomy.AUTO})
    v = ConfigPolicyGuard(cfg).check(cell, act(kind="kitchen.cut_shift", capability="kitchen.roster", tags=["staff"]))
    assert v.verdict == Verdict.REQUIRE_APPROVAL and v.executor == Executor.HUMAN


def test_irreversible_external_needs_approval(cfg):
    v = ConfigPolicyGuard(cfg).check(reconciler(), act(external_facing=True, reversible=False))
    assert v.verdict == Verdict.REQUIRE_APPROVAL and "builtin.irreversible_external" in v.matched_line_ids


def test_missing_capability_denied(cfg):
    v = ConfigPolicyGuard(cfg).check(reconciler(), act(kind="prep.set", capability="prep.set_quantities"))
    assert v.verdict == Verdict.DENY


def test_inactive_cell_denied(cfg):
    v = ConfigPolicyGuard(cfg).check(reconciler(status=CellStatus.MERGED), act())
    assert v.verdict == Verdict.DENY


def test_residency_india_cell_cannot_touch_uae(cfg):
    v = ConfigPolicyGuard(cfg).check(reconciler(), act(target_partition="branch:dubai-karama"))
    assert v.verdict == Verdict.DENY and "residency" in v.reasons[0]


def test_global_cell_cannot_handle_uae_personal_data(cfg):
    orch = reconciler(partition_id="global")
    v = ConfigPolicyGuard(cfg).check(orch, act(target_partition="branch:dubai-karama", tags=["personal_data"]))
    assert v.verdict == Verdict.DENY


def test_default_dial_is_suggest(cfg):
    v = ConfigPolicyGuard(cfg).check(reconciler(autonomy={}), act())
    assert v.verdict == Verdict.REQUIRE_APPROVAL and v.executor == Executor.HUMAN


def test_decision_record_roundtrip(cfg):
    a = act()
    rec = DecisionRecord(
        id=new_id("dec"), company_id="co", cell_id="cell_rec", partition_id="dept:finance",
        decision_type="payout.dispute", capability=a.capability, proposed_action=a, rationale="short payout",
        evidence_memory_ids=["mem_1", "mem_1", "mem_2"], policy=ConfigPolicyGuard(cfg).check(reconciler(), a),
        created_at=T0,
    )
    assert rec.evidence_memory_ids == ["mem_1", "mem_2"]
    assert DecisionRecord.model_validate_json(rec.model_dump_json()) == rec
