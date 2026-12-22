"""MekoLocalClient behaviour that the shared parity suite (test_meko.py) doesn't cover."""

from __future__ import annotations

import pytest

from mycelium.store.meko import MekoClient
from mycelium.store.meko_local import MekoError, MekoLocalClient
from tests.meko_stub import StubMeko

NS = "mycelium:in"


def _client(stub: StubMeko | None = None, **kw) -> tuple[MekoLocalClient, StubMeko]:
    stub = stub or StubMeko()
    return MekoLocalClient(request=stub, backoff=0, **kw), stub


def _put(c: MekoLocalClient, item_id: str, text: str, **meta):
    meta.setdefault("created_at", "2026-01-01T00:00:00")
    return c.put(NS, item_id, text, meta)


def test_satisfies_protocol():
    c, _ = _client()
    assert isinstance(c, MekoClient)


def test_one_datapack_per_namespace_created_once():
    c, stub = _client()
    _put(c, "a", "rice price")
    c.put("mycelium:uae", "b", "karama customers", {})
    _put(c, "c", "onion price")
    assert sorted(stub.datapacks.values()) == ["mycelium:in", "mycelium:uae"]
    assert sum(1 for m, p in stub.calls if (m, p) == ("POST", "/datapacks")) == 2


def test_existing_datapack_is_reused_not_recreated():
    stub = StubMeko()
    stub("POST", "/datapacks", {"name": NS})
    c, _ = _client(stub)
    _put(c, "a", "rice price")
    assert list(stub.datapacks.values()) == [NS]


def test_put_replaces_and_old_memory_is_deleted_in_meko():
    c, stub = _client()
    _put(c, "a", "rice 62 per kg")
    (dp,) = stub.memories
    old_ids = set(stub.memories[dp])
    _put(c, "a", "rice 70 per kg")
    assert len(stub.memories[dp]) == 1 and not (old_ids & set(stub.memories[dp]))
    assert c.get(NS, "a").text == "rice 70 per kg"
    assert [r.id for r in c.search(NS, "rice")] == ["a"]
    assert c.count(NS) == 1


def test_listing_filters_and_order_come_from_the_sidecar():
    c, stub = _client()
    _put(c, "old", "x", kind="payout", company_id="co", created_at="2026-01-01T00:00:00")
    _put(c, "mid", "y", kind="invoice", company_id="co", created_at="2026-01-02T00:00:00")
    _put(c, "new", "z", kind="payout", company_id="other", created_at="2026-01-03T00:00:00")
    stub.calls.clear()
    assert [r.id for r in c.search(NS, "", k=10)] == ["new", "mid", "old"]
    assert [r.id for r in c.search(NS, "", filters={"kind": "payout"})] == ["new", "old"]
    assert [r.id for r in c.search(NS, "", filters={"kind": ["payout", "invoice"], "company_id": "co"})] == ["mid", "old"]
    assert [r.id for r in c.search(NS, "", k=1)] == ["new"]
    assert c.search(NS, "", filters={"kind": []}) == []
    assert stub.calls == []  # generic queries never reach Meko (it would answer with nothing)


def test_boolean_filter():
    c, _ = _client()
    _put(c, "s", "x", synthetic=True)
    _put(c, "r", "y", synthetic=False)
    assert [r.id for r in c.search(NS, "", filters={"synthetic": True})] == ["s"]
    assert [r.id for r in c.search(NS, "", filters={"synthetic": False})] == ["r"]


def test_keyword_search_is_semantic_first_then_exact_term_fill():
    c, stub = _client()
    _put(c, "tbl", "order_batch ORD99 amount 540")
    _put(c, "pay", "swiggy payout short")
    # Pretend Meko's embeddings only know "payout" (stub matches whole words): the exact id still surfaces.
    hits = c.search(NS, "payout", k=5)
    assert [h.id for h in hits] == ["pay"]
    stub.honor_filters = True
    assert [h.id for h in c.search(NS, "ORD99")] == ["tbl"]


def test_min_score_floor_drops_weak_semantic_hits():
    class Weak(StubMeko):
        def _search(self, dp, body):
            status, payload = super()._search(dp, body)
            for h in payload["data"]["results"]["memory"]:
                h["score"] = 0.12
            return status, payload

    c = MekoLocalClient(request=Weak(), backoff=0)
    _put(c, "a", "rice price")
    _put(c, "b", "onion supplier")
    # Meko's 0.12 hit is below the floor, so it isn't used as a semantic score; the item only
    # appears because "rice" is an exact term (hybrid fill, scored far below any real semantic hit).
    (hit,) = c.search(NS, "rice")
    assert hit.id == "a" and hit.score < 0.05
    assert c.search(NS, "supplier onion rice", k=5)[0].id in {"a", "b"}
    c2 = MekoLocalClient(request=Weak(), backoff=0, min_score=0.1)
    _put(c2, "a", "rice price")
    (hit2,) = c2.search(NS, "rice")
    assert hit2.id == "a" and hit2.score == pytest.approx(0.12)  # now above the floor: Meko's score is used


def test_filters_reapplied_locally_when_backend_ignores_them():
    """Meko Cloud's search takes no filters; results must still honour them."""
    c, _ = _client(StubMeko(honor_filters=False), send_filters=False)
    _put(c, "a", "rice price", kind="price")
    _put(c, "b", "rice shortage", kind="alert")
    assert [r.id for r in c.search(NS, "rice", filters={"kind": "alert"})] == ["b"]


def test_filters_are_sent_to_meko_local():
    c, stub = _client()
    seen: dict = {}
    orig = stub._search
    stub._search = lambda dp, body: (seen.update(body), orig(dp, body))[1]
    _put(c, "a", "rice price", kind="price")
    c.search(NS, "rice", filters={"kind": {"price", "alert"}, "company_id": "co"})
    assert seen["filters"] == {"kind": ["alert", "price"], "company_id": "co"}


def test_stale_duplicate_from_replaced_item_is_never_returned():
    c, stub = _client()
    _put(c, "a", "rice 62")
    (dp,) = stub.memories
    stale = next(iter(stub.memories[dp].values()))
    _put(c, "a", "rice 70")
    stub.memories[dp][stale["id"]] = stale  # Meko still returns the old copy (delete failed)
    assert [r.text for r in c.search(NS, "rice")] == ["rice 70"]


def test_edges_are_ordered_idempotent_and_namespaced():
    c, _ = _client()
    c.link(NS, "dec", "m1")
    c.link(NS, "dec", "m2")
    c.link(NS, "dec", "m1")
    c.link(NS, "dec", "m3", relation="superseded_by")
    c.link("mycelium:uae", "dec", "other")
    assert c.neighbors(NS, "dec", relation="evidence") == ["m1", "m2"]
    assert c.neighbors(NS, "dec") == ["m1", "m2", "m3"]
    assert c.neighbors(NS, "missing") == []


def test_sidecar_survives_restart(tmp_path):
    stub = StubMeko()
    path = str(tmp_path / "sidecar.db")
    c, _ = _client(stub, sidecar_path=path)
    _put(c, "a", "rice price", kind="price")
    c.link(NS, "dec", "a")
    c.close()
    c2, _ = _client(stub, sidecar_path=path)
    assert c2.get(NS, "a").metadata["kind"] == "price"
    assert c2.neighbors(NS, "dec") == ["a"]
    assert [r.id for r in c2.search(NS, "rice")] == ["a"]
    assert sum(1 for m, p in stub.calls if (m, p) == ("POST", "/datapacks")) == 1  # id remembered, not re-created


def test_large_metadata_roundtrips():
    c, _ = _client()
    big = "x" * 200_000
    _put(c, "a", "order batch", item_json=big)
    assert c.get(NS, "a").metadata["item_json"] == big
    assert c.search(NS, "order")[0].metadata["item_json"] == big


def test_retries_transient_errors_then_succeeds():
    stub = StubMeko(fail_first={"POST /datapacks/": 2})
    c, _ = _client(stub)
    assert _put(c, "a", "rice price") == "a"
    assert c.get(NS, "a") is not None


def test_gives_up_after_retries_and_raises():
    stub = StubMeko(fail_first={"POST /datapacks/": 99})
    c, _ = _client(stub, retries=2)
    with pytest.raises(MekoError) as e:
        _put(c, "a", "rice price")
    assert e.value.status == 503
    assert c.get(NS, "a") is None  # nothing recorded for a write Meko never accepted


def test_failed_write_does_not_clobber_existing_item():
    stub = StubMeko()
    c, _ = _client(stub, retries=0)
    _put(c, "a", "rice 62")
    stub._fail_first["POST /datapacks/"] = 5
    with pytest.raises(MekoError):
        _put(c, "a", "rice 70")
    assert c.get(NS, "a").text == "rice 62"


def test_missing_token_is_a_clear_error(monkeypatch):
    monkeypatch.delenv("MEKO_TOKEN", raising=False)
    with pytest.raises(MekoError, match="MEKO_TOKEN"):
        MekoLocalClient(base_url="http://127.0.0.1:1")


def test_unreachable_meko_raises_meko_error():
    c = MekoLocalClient(base_url="http://127.0.0.1:1", token="t", retries=0, timeout=1)
    with pytest.raises(MekoError) as e:
        _put(c, "a", "x")
    assert e.value.status == 0
