"""The example plan for the biryani seed (co_dum_pukht_demo): Hyderabad (A) and Dubai (B) part ways."""

from __future__ import annotations

from ..contracts.common import Residency
from ..contracts.config import CompanyConfig
from .models import FissionAction as A
from .models import FissionPlan, FissionRule, FissionSide, Selector

SEED_COMPANY = "co_dum_pukht_demo"


def example_plan(config: CompanyConfig) -> FissionPlan:
    if config.id != SEED_COMPANY:
        raise ValueError(f"no example plan for {config.id}; send a plan")
    ids = {p.id for p in config.partitions}
    hyd = [p for p in sorted(ids) if p.startswith("branch:hyd-")]
    dept = [p for p in sorted(ids) if p.startswith("dept:")]
    return FissionPlan(
        company_id=config.id,
        side_a=FissionSide(org_id="co_dum_pukht_hyderabad", name="Dum & Co. Hyderabad",
                           residencies=[Residency.IN], partitions=dept + hyd),
        side_b=FissionSide(org_id="co_dum_pukht_dubai", name="Dum & Co. Dubai",
                           residencies=[Residency.UAE, Residency.IN],  # IN only to hold the shared supplier memories
                           partitions=["branch:dubai-karama", "dept:procurement"]),
        default_owner="a",
        rules=[
            FissionRule(id="udhaar-family-private", selector=Selector(kind="catering_invoice", tag="family_client"),
                        action=A.PRIVATE, owner="a", note="udhaar family credit stays with A"),
            FissionRule(id="udhaar-rest", selector=Selector(kind="catering_invoice"), action=A.KEEP_A),
            FissionRule(id="dubai-aggregates", selector=Selector(partition="branch:dubai-karama", kind="aggregate"),
                        action=A.COPY_BOTH, note="non-personal aggregates; A gets them re-homed to global"),
            FissionRule(id="dubai-rest", selector=Selector(partition="branch:dubai-karama"), action=A.KEEP_B),
            FissionRule(id="supplier-quotes-redacted", selector=Selector(kind="supplier_quote"),
                        action=A.REDACT, redact_fields=["price_per_kg"], owner="a",
                        note="B sees the supplier relationship, not A's negotiated price"),
            FissionRule(id="hyd-outlets", selector=Selector(partition="branch:hyd-*"), action=A.KEEP_A),
        ],
    )
