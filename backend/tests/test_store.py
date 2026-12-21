from datetime import datetime, timezone

import pytest

from mycelium.contracts.common import Partition, PartitionKind, Residency, new_id
from mycelium.contracts.events import Event, EventType
from mycelium.contracts.hivemind import Hivemind, MemoryItem, Modality, ResidencyViolation
from mycelium.store import Database, SqliteEventBus, SqliteHivemind

T0 = datetime(2026, 12, 14, tzinfo=timezone.utc)
CO = "co_test"
PARTS = [
    Partition(id="global", kind=PartitionKind.GLOBAL, residency=Residency.GLOBAL),
    Partition(id="branch:hyd", kind=PartitionKind.BRANCH, residency=Residency.IN, parent_id="global"),
    Partition(id="branch:dxb", kind=PartitionKind.BRANCH, residency=Residency.UAE, parent_id="global"),
]


def mem(partition, residency, content, **kw):
    return MemoryItem(id=new_id("mem"), company_id=CO, partition_id=partition, residency=residency,
                      modality=kw.pop("modality", Modality.TEXT), kind=kw.pop("kind", "observation"), content=content,
                      source_ref="test", created_at=T0, **kw)


def make(path=":memory:"):
    db = Database(path)
    bus = SqliteEventBus(db)
    return db, bus, SqliteHivemind(db, PARTS, bus.emitter(lambda: T0))


def test_protocol_and_residency_rules():
    _, bus, hm = make()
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
        hm.write(mem("branch:dxb", Residency.GLOBAL, '{"revenue": 1, "customer_phone": "050"}',
                     kind="aggregate", modality=Modality.TABLE), "cell_b")
    assert hm.read(hyd, "branch:hyd").id == hyd
    assert hm.read(agg, "branch:hyd").id == agg  # GLOBAL visible everywhere
    with pytest.raises(ResidencyViolation):
        hm.read(dxb, "branch:hyd")
    with pytest.raises(ResidencyViolation):
        hm.read(hyd, "global")
    got = {i.id for i in hm.query("Karama", "branch:hyd")}
    assert got == {agg}
    types = [e.type for e in bus.replay(CO)]
    assert types.count(EventType.POLICY_VIOLATION) == 5
    assert types.count(EventType.MEMORY_WRITTEN) == 3


def test_contradiction_and_supersede():
    _, bus, hm = make()
    a = hm.write(mem("branch:hyd", Residency.IN, "rice 62/kg", metadata={"fact_key": "price:rice:ravi"}), "c")
    b = mem("branch:hyd", Residency.IN, "rice 70/kg", metadata={"fact_key": "price:rice:ravi"})
    assert [c.existing_id for c in hm.check_contradictions(b)] == [a]
    c = mem("branch:hyd", Residency.IN, "rice 70/kg", metadata={"fact_key": "price:rice:ravi"}, supersedes_id=a)
    assert hm.check_contradictions(c) == []


def test_trace_and_persistence(tmp_path):
    path = tmp_path / "m.db"
    db, bus, hm = make(path)
    m1 = hm.write(mem("branch:hyd", Residency.IN, "payout short by 412"), "c")
    m2 = hm.write(mem("branch:dxb", Residency.UAE, "uae evidence"), "c")
    hm.link("dec_1", [m1, m2])
    db.close()
    db2, bus2, hm2 = make(path)  # restart
    assert [i.id for i in hm2.trace("dec_1", "branch:hyd")] == [m1]
    assert [i.id for i in hm2.trace("dec_1", "branch:dxb")] == [m2]
    seqs = [e.seq for e in bus2.replay(CO)]
    assert seqs == sorted(seqs) and len(seqs) == 2


def test_bus_fanout():
    import asyncio

    _, bus, _ = make()
    seen = []

    async def h(e):
        seen.append(e.seq)

    bus.subscribe("*", h)
    e = asyncio.run(bus.publish(Event(id=new_id("evt"), company_id=CO, type=EventType.TASK_RECEIVED,
                                      source_cell_id=None, sim_time=T0)))
    assert seen == [e.seq] and e.seq == 1
