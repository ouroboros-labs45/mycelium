"""Disputes quote the clause they rely on; Meko's knowledge base picks it when there is one."""

from fastapi.testclient import TestClient

from mycelium.api import create_app
from mycelium.domain.platform_terms import COMMISSION_RATE
from mycelium.kb import cite, document
from mycelium.seed import load_company
from mycelium.store.meko import MekoHivemind
from mycelium.store.meko_local import MekoLocalClient
from tests.meko_stub import StubMeko

KINDS = ["wrong_commission_rate", "duplicate_deduction", "platform_fault_refund_charged",
         "uncompensated_cancel_after_prep", "missing_order"]


def _meko(stub):
    client = MekoLocalClient("http://stub", "t", request=stub, upload=stub.upload)
    return MekoHivemind(client, load_company().partitions, namespace_prefix="t")


def test_the_document_quotes_the_rates_the_reconciler_computes_with():
    for platform, rate in COMMISSION_RATE.items():
        assert f"## {platform}-commission\n{platform.title()} charges commission at {rate:.0%}" in document()


def test_without_a_knowledge_base_the_local_clause_is_used():
    cited = cite(object(), "dept:finance", "swiggy", KINDS)
    assert [c["clause"] for c in cited] == ["swiggy-commission", "platform-fault-refunds", "cancel-after-prep",
                                            "settlement-completeness"]
    assert {c["found_by"] for c in cited} == {"local"}


def test_meko_knowledge_base_is_uploaded_once_and_picks_the_clause():
    stub = StubMeko()
    hm = _meko(stub)
    first = cite(hm, "dept:finance", "zomato", ["platform_fault_refund_charged"])
    cite(hm, "dept:finance", "zomato", ["uncompensated_cancel_after_prep"])
    assert first[0]["found_by"] == "meko" and "late delivery" in first[0]["text"]
    assert len(stub.documents) == 1
    assert sum(path.endswith("/upload-url") for _, path in stub.calls) == 1


def test_a_wrong_top_hit_or_an_outage_falls_back_to_the_local_clause():
    class Wrong:
        def search_knowledge(self, *a, **k):
            return ["Section: doc > cancel-after-prep\nsomething else"]

    class Down:
        def search_knowledge(self, *a, **k):
            raise RuntimeError("meko is down")

    for hm in (Wrong(), Down()):
        [c] = cite(hm, "dept:finance", "swiggy", ["wrong_commission_rate"])
        assert (c["clause"], c["found_by"]) == ("swiggy-commission", "local")


def test_the_dispute_draft_carries_its_clauses(tmp_path):
    with TestClient(create_app(tmp_path / "k.db")) as c:
        c.post("/api/demo/seed-week", json={})
        recs = c.post("/api/tasks", json={"kind": "payout.reconcile_week"}).json()
        dispute = next(r for r in recs if r["decision_type"] == "payout.dispute")
        cited = dispute["proposed_action"]["params"]["cited_clauses"]
        assert cited and all(f"[{x['clause']}]" in dispute["proposed_action"]["draft"] for x in cited)
