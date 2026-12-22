"""Parity and isolation tests for MekoHivemind + InMemoryMekoClient against SqliteHivemind."""

from __future__ import annotations

import os
import uuid
from datetime import timedelta
from pathlib import Path

import pytest

from mycelium.contracts.common import Partition, PartitionKind, Residency
from mycelium.contracts.events import EventType
from mycelium.contracts.hivemind import Hivemind, Modality, ResidencyViolation
from mycelium.store import Database, SqliteEventBus, SqliteHivemind
from mycelium.store.meko import MekoClient, MekoHivemind, MekoRecord, namespace_for_residency
from mycelium.store.meko_fake import InMemoryMekoClient
from mycelium.store.meko_local import MekoLocalClient
from tests.meko_stub import StubMeko
from tests.test_store import CO, PARTS, T0, mem


ALL_PARTS = [
    *PARTS,
    Partition(id="branch:jed", kind=PartitionKind.BRANCH, residency=Residency.SA, parent_id="global"),
]


LIVE = bool(os.environ.get("MEKO_TOKEN"))  # set MEKO_URL + MEKO_TOKEN to also run against a real Meko Local
BACKENDS = [
    "sqlite",
    "meko",
    "meko-local",
    pytest.param("meko-live", marks=pytest.mark.skipif(not LIVE, reason="needs MEKO_TOKEN (and MEKO_URL) for a running Meko")),
]


def _new_local_client(backend: str) -> MekoLocalClient:
    # Live runs get a unique namespace prefix so repeated runs never see each other's datapacks.
    if backend == "meko-live":
        cli = MekoLocalClient()
    else:
        cli = MekoLocalClient(request=StubMeko())
    cli.test_prefix = f"t{uuid.uuid4().hex[:8]}" if backend == "meko-live" else "mycelium"
    return cli


def _make_store(backend: str, *, path: str | Path = ":memory:", partitions=PARTS, client: InMemoryMekoClient | None = None):
    db = Database(path)
    bus = SqliteEventBus(db)
    emit = bus.emitter(lambda: T0)
    if backend == "sqlite":
        return db, bus, SqliteHivemind(db, partitions, emit), None
    if backend == "meko":
        cli = client if client is not None else InMemoryMekoClient()
        return db, bus, MekoHivemind(cli, partitions, emit), cli
    if backend in ("meko-local", "meko-live"):
        cli = client if client is not None else _new_local_client(backend)
        return db, bus, MekoHivemind(cli, partitions, emit, namespace_prefix=cli.test_prefix), cli
    raise ValueError(backend)


@pytest.mark.parametrize("backend", BACKENDS)
def test_protocol_and_residency_rules(backend):
    _, bus, hm, _ = _make_store(backend)
    assert isinstance(hm, Hivemind)

    hyd = hm.write(mem("branch:hyd", Residency.IN, "onion supplier Ravi raised price"), "cell_a")
    dxb = hm.write(mem("branch:dxb", Residency.UAE, "Karama customer list"), "cell_b")
    agg_json = '{"outlet_id": "Karama", "revenue": 18250.5, "order_count": 212, "currency": "AED"}'
    agg = hm.write(mem("branch:dxb", Residency.GLOBAL, agg_json, kind="aggregate", modality=Modality.TABLE), "cell_b")

    with pytest.raises(ResidencyViolation):
        hm.write(mem("branch:hyd", Residency.UAE, "uae data in india"), "cell_a")
    with pytest.raises(ResidencyViolation):  # free text can't leave UAE as GLOBAL
        hm.write(mem("branch:dxb", Residency.GLOBAL, "Karama customer Fatima's order"), "cell_b")
    with pytest.raises(ResidencyViolation):  # non-allowlisted field
        hm.write(
            mem("branch:dxb", Residency.GLOBAL, '{"revenue": 1, "customer_phone": "050"}',
                kind="aggregate", modality=Modality.TABLE),
            "cell_b",
        )

    assert hm.read(hyd, "branch:hyd").id == hyd
    assert hm.read(hyd, "branch:hyd").author_cell_id == "cell_a"
    assert hm.read(agg, "branch:hyd").id == agg  # GLOBAL visible everywhere
    assert hm.read(agg, "global").id == agg
    with pytest.raises(ResidencyViolation):
        hm.read(dxb, "branch:hyd")
    with pytest.raises(ResidencyViolation):
        hm.read(hyd, "global")

    got = {i.id for i in hm.query("Karama", "branch:hyd")}
    assert got == {agg}

    types = [e.type for e in bus.replay(CO)]
    assert types.count(EventType.POLICY_VIOLATION) == 5
    assert types.count(EventType.MEMORY_WRITTEN) == 3


@pytest.mark.parametrize("backend", BACKENDS)
def test_contradiction_and_supersede(backend):
    _, bus, hm, _ = _make_store(backend)
    a = hm.write(mem("branch:hyd", Residency.IN, "rice 62/kg", metadata={"fact_key": "price:rice:ravi"}), "c")
    b = mem("branch:hyd", Residency.IN, "rice 70/kg", metadata={"fact_key": "price:rice:ravi"})
    assert [c.existing_id for c in hm.check_contradictions(b)] == [a]

    # Writing a conflicting item emits MEMORY_CONFLICT
    hm.write(b, "c")
    assert [e.type for e in bus.replay(CO)].count(EventType.MEMORY_CONFLICT) == 1

    # Explicit supersession of a still conflicts only with b (live), not a
    c = mem("branch:hyd", Residency.IN, "rice 72/kg", metadata={"fact_key": "price:rice:ravi"}, supersedes_id=a)
    assert [cf.existing_id for cf in hm.check_contradictions(c)] == [b.id]

    # Fresh key: supersede cleanly, then verify old item is no longer live for later checks
    x = hm.write(mem("branch:hyd", Residency.IN, "onion 30/kg", metadata={"fact_key": "price:onion:ravi"}), "c")
    y_item = mem("branch:hyd", Residency.IN, "onion 38/kg", metadata={"fact_key": "price:onion:ravi"}, supersedes_id=x)
    assert hm.check_contradictions(y_item) == []
    y = hm.write(y_item, "c")
    z = mem("branch:hyd", Residency.IN, "onion 42/kg", metadata={"fact_key": "price:onion:ravi"})
    assert [cf.existing_id for cf in hm.check_contradictions(z)] == [y]


@pytest.mark.parametrize("backend", BACKENDS)
def test_trace_and_persistence(backend, tmp_path):
    path = tmp_path / f"{backend}.db"
    db, _, hm, client = _make_store(backend, path=path)
    m1 = hm.write(mem("branch:hyd", Residency.IN, "payout short by 412"), "c")
    m2 = hm.write(mem("branch:dxb", Residency.UAE, "uae evidence"), "c")
    m3 = hm.write(
        mem("branch:dxb", Residency.GLOBAL, '{"outlet_id": "Karama", "revenue": 100}',
            kind="aggregate", modality=Modality.TABLE),
        "c",
    )
    hm.link("dec_1", [m1, m2, m1])  # duplicate ignored, order preserved
    hm.link("dec_1", [m3])  # second link appends in order
    db.close()

    # Restart adapter against the same durable backend (SQLite file or MekoClient)
    db2, bus2, hm2, _ = _make_store(backend, path=path, client=client)
    assert [i.id for i in hm2.trace("dec_1", "branch:hyd")] == [m1, m3]
    assert [i.id for i in hm2.trace("dec_1", "branch:dxb")] == [m2, m3]
    assert [i.id for i in hm2.trace("dec_1", "global")] == [m3]
    seqs = [e.seq for e in bus2.replay(CO)]
    assert seqs == sorted(seqs) and len(seqs) == 3
    db2.close()


@pytest.mark.parametrize("backend", BACKENDS)
def test_query_filters_table_and_edge_cases(backend):
    _, _, hm, _ = _make_store(backend, partitions=ALL_PARTS)
    t1 = T0 + timedelta(hours=1)
    t2 = T0 + timedelta(hours=2)

    m_old = hm.write(mem("branch:hyd", Residency.IN, "swiggy payout batch", kind="payout"), "c")
    m_tbl = hm.write(
        mem(
            "branch:hyd",
            Residency.IN,
            '[{"order_id": "ORD-99", "amount": 540}]',
            kind="order_batch",
            modality=Modality.TABLE,
        ).model_copy(update={"created_at": t1}),
        "c",
    )
    m_pdf = hm.write(
        mem(
            "branch:hyd",
            Residency.IN,
            "/blobs/unindexedblobpath.pdf",
            kind="invoice_pdf",
            modality=Modality.PDF,
        ).model_copy(update={"created_at": t2}),
        "c",
    )
    m_sa = hm.write(
        mem("branch:jed", Residency.SA, "Jeddah umrah hotel allocation").model_copy(update={"created_at": t2}),
        "c",
    )

    # Empty query orders newest-first and honors filters + k
    recent = hm.query("", "branch:hyd", k=2)
    assert [m.id for m in recent] == [m_pdf, m_tbl]
    assert [m.id for m in hm.query("", "branch:hyd", kinds=["payout"])] == [m_old]
    assert [m.id for m in hm.query("", "branch:hyd", modalities=[Modality.TABLE])] == [m_tbl]
    assert [m.id for m in hm.query("", "branch:hyd", company_id="other_co")] == []

    # TABLE content is searchable and round-trips losslessly; PDF blob path is not indexed as text
    table_hits = hm.query("ORD", "branch:hyd")
    assert [m.id for m in table_hits] == [m_tbl]
    assert table_hits[0].content == '[{"order_id": "ORD-99", "amount": 540}]'
    assert hm.query("unindexedblobpath", "branch:hyd") == []

    # SA residency isolation
    assert hm.read(m_sa, "branch:jed").id == m_sa
    with pytest.raises(ResidencyViolation):
        hm.read(m_sa, "branch:hyd")
    with pytest.raises(ResidencyViolation):
        hm.read(m_old, "branch:jed")
    assert hm.query("Jeddah", "branch:hyd") == []

    # Missing id and unknown partition errors
    with pytest.raises(KeyError):
        hm.read("mem_does_not_exist", "branch:hyd")
    with pytest.raises(ResidencyViolation):
        hm.read(m_old, "branch:unknown")
    with pytest.raises(ResidencyViolation):
        hm.query("swiggy", "branch:unknown")


def test_meko_client_protocol_and_namespace_isolation():
    class SpyMekoClient:
        """Wraps InMemoryMekoClient to verify disallowed namespaces are never queried."""

        def __init__(self) -> None:
            self.inner = InMemoryMekoClient()
            self.calls: list[tuple[str, str]] = []

        def put(self, namespace: str, item_id: str, text: str, metadata: dict) -> str:
            self.calls.append(("put", namespace))
            return self.inner.put(namespace, item_id, text, metadata)

        def get(self, namespace: str, item_id: str) -> MekoRecord | None:
            self.calls.append(("get", namespace))
            return self.inner.get(namespace, item_id)

        def search(self, namespace: str, query: str, *, filters=None, k: int = 10) -> list[MekoRecord]:
            self.calls.append(("search", namespace))
            return self.inner.search(namespace, query, filters=filters, k=k)

        def link(self, namespace: str, source_id: str, target_id: str, relation: str = "evidence") -> None:
            self.calls.append(("link", namespace))
            self.inner.link(namespace, source_id, target_id, relation=relation)

        def neighbors(self, namespace: str, source_id: str, *, relation: str | None = None) -> list[str]:
            self.calls.append(("neighbors", namespace))
            return self.inner.neighbors(namespace, source_id, relation=relation)

    spy = SpyMekoClient()
    assert isinstance(spy.inner, MekoClient)
    assert isinstance(spy, MekoClient)

    hm = MekoHivemind(spy, PARTS)
    in_ns = namespace_for_residency(Residency.IN)
    uae_ns = namespace_for_residency(Residency.UAE)
    global_ns = namespace_for_residency(Residency.GLOBAL)

    m_in = hm.write(mem("branch:hyd", Residency.IN, "Hyderabad biryani prep"), "c1")
    m_uae = hm.write(mem("branch:dxb", Residency.UAE, "Karama VIP customer phone"), "c2")
    m_agg = hm.write(
        mem("branch:dxb", Residency.GLOBAL, '{"outlet_id": "Karama", "revenue": 9000, "currency": "AED"}',
            kind="aggregate", modality=Modality.TABLE),
        "c2",
    )
    hm.link("dec_iso", [m_in, m_uae, m_agg])

    # Physical storage placement: each residency resides strictly in its own namespace
    assert spy.inner.get(in_ns, m_in) is not None
    assert spy.inner.get(uae_ns, m_in) is None
    assert spy.inner.get(uae_ns, m_uae) is not None
    assert spy.inner.get(in_ns, m_uae) is None
    assert spy.inner.get(global_ns, m_agg) is not None
    assert spy.inner.get(uae_ns, m_agg) is None

    # Queries and traces from India NEVER touch the UAE namespace
    spy.calls.clear()
    assert {m.id for m in hm.query("Karama", "branch:hyd")} == {m_agg}
    assert [m.id for m in hm.trace("dec_iso", "branch:hyd")] == [m_in, m_agg]
    assert all(ns != uae_ns for _, ns in spy.calls)

    # Queries and traces from global NEVER touch IN or UAE namespaces
    spy.calls.clear()
    assert {m.id for m in hm.query("Karama", "global")} == {m_agg}
    assert [m.id for m in hm.trace("dec_iso", "global")] == [m_agg]
    assert all(ns == global_ns for _, ns in spy.calls)
