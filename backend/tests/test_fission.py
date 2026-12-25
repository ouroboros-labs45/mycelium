"""Memory fission v0.2 (docs/fission.md): every item accounted for exactly once per side, PRIVATE leaves a
tombstone, REDACT masks, residency holds, preview writes nothing, owner approval is required, flag off = no routes."""

import asyncio
import json
import sqlite3
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mycelium.api.app import create_app
from mycelium.contracts.common import Residency, utcnow
from mycelium.contracts.hivemind import MemoryItem, Modality
from mycelium.contracts.evolution import EvolutionKind, EvolutionStatus
from mycelium.evolution import OrgEvolution
from mycelium.fission import (FissionAction, FissionPlan, FissionRule, FissionSide, Selector, fission_enabled,
                              service)
from mycelium.fission.engine import execute, load_items, preview
from mycelium.fission.example import example_plan
from mycelium.runtime import bootstrap
from mycelium.seed import load_company
from mycelium.synth import dubai, suppliers
from mycelium.synth.catering import generate_catering
from mycelium.synth.catering import to_memory_items as catering_items
from mycelium.synth.memory import to_memory_items as week_items
from mycelium.synth import generate_week


@pytest.fixture
def flag(monkeypatch):
    monkeypatch.setenv("MYCELIUM_FISSION", "1")


def seeded(tmp_path, name="f.db"):
    org = bootstrap(load_company(), tmp_path / name)
    cid = org.config.id
    org.ingest(week_items(generate_week(7, date(2026, 12, 14)), cid))
    org.ingest(catering_items(generate_catering(7), cid))
    org.ingest([suppliers.quote_memory_item(q, cid) for q in suppliers.generate_quotes(7, date(2026, 12, 14), 1)])
    org.ingest(dubai.to_memory_items(dubai.generate_dubai_quarter(), cid))
    now = utcnow()
    org.ingest([MemoryItem(id=f"mem_note_{pid.replace(':', '_')}", company_id=cid, partition_id=pid,
                           residency=Residency.IN, modality=Modality.TEXT, kind="observation",
                           content="a note no rule mentions", source_ref="test", created_at=now)
                for pid in ("dept:kitchen", "dept:procurement")])  # procurement is held by both sides
    return org


def side_rows(path):
    c = sqlite3.connect(path)
    c.row_factory = sqlite3.Row
    mem = [json.loads(r["json"]) for r in c.execute("SELECT json FROM memory")]
    tomb = {r["original_id"]: dict(r) for r in c.execute("SELECT * FROM fission_tombstones")}
    c.close()
    return mem, tomb


def engine_execute(org, plan, out):
    return execute(plan, org.db, org.config, out, fission_id="fis_test", approved_by="owner")


def test_every_item_accounted_for_exactly_once_per_side(tmp_path):
    org = seeded(tmp_path)
    src = load_items(org.db, org.config.id)
    assert len(src) > 50
    rep = engine_execute(org, example_plan(org.config), tmp_path / "out")
    assert rep.ok and rep.total_items == len(src) and not rep.dry_run
    assert sum(rep.counts.values()) == len(src)
    for k in ("a", "b"):
        mem, tomb = side_rows(rep.side_dbs[k])
        originals = [m["metadata"]["fission_of"] for m in mem]
        assert len(originals) == len(set(originals))  # never silently duplicated within a side
        assert not set(originals) & set(tomb)  # present XOR tombstone
        assert set(originals) | set(tomb) == {i.id for i in src}  # and nothing is missing
        assert len(mem) + len(tomb) == len(src)
        assert {m["company_id"] for m in mem} == {"co_dum_pukht_hyderabad" if k == "a" else "co_dum_pukht_dubai"}
    # duplicates exist only where a rule said COPY_BOTH / REDACT
    ids_a = {m["metadata"]["fission_of"] for m in side_rows(rep.side_dbs["a"])[0]}
    ids_b = {m["metadata"]["fission_of"] for m in side_rows(rep.side_dbs["b"])[0]}
    both = ids_a & ids_b
    by_id = {p.item_id: p for p in rep.placements}
    assert both and all(by_id[i].action in (FissionAction.COPY_BOTH, FissionAction.REDACT) for i in both)
    assert set(rep.duplicated) == both
    # unmatched items default to PRIVATE for the owner (flagged), never duplicated
    assert rep.defaulted_private == 2 and rep.counts["PRIVATE"] >= 2
    for oid in ("mem_note_dept_kitchen", "mem_note_dept_procurement"):  # incl. the one in a partition both hold
        assert by_id[oid].owner == "a" and by_id[oid].a == "present" and by_id[oid].b == "tombstone"
    assert all(by_id[i].defaulted and by_id[i].action == FissionAction.PRIVATE for i in by_id if by_id[i].rule_id is None)


def test_private_leaves_only_a_tombstone(tmp_path):
    org = seeded(tmp_path)
    plan = example_plan(org.config)
    rep = engine_execute(org, plan, tmp_path / "out")
    src = {i.id: i for i in load_items(org.db, org.config.id)}
    private = [p for p in rep.placements if p.action == FissionAction.PRIVATE and p.rule_id == "udhaar-family-private"]
    assert private, "seed has family-credit invoices"
    mem_b, tomb_b = side_rows(rep.side_dbs["b"])
    text_b = json.dumps(mem_b)
    for p in private:
        assert p.owner == "a" and p.a == "present" and p.b == "tombstone"
        assert p.item_id in tomb_b and tomb_b[p.item_id]["kind"] is None  # not even the kind leaks
        assert src[p.item_id].content not in text_b
    # Dubai's non-aggregate data is KEEP_B: A holds only tombstones for it (UAE never reaches an IN-only org)
    mem_a, tomb_a = side_rows(rep.side_dbs["a"])
    dubai_rest = [p for p in rep.placements if p.rule_id == "dubai-rest"]
    assert dubai_rest and all(p.item_id in tomb_a for p in dubai_rest)


def test_redact_masks_the_named_fields_and_records_them(tmp_path):
    org = seeded(tmp_path)
    rep = engine_execute(org, example_plan(org.config), tmp_path / "out")
    src = {i.id: i for i in load_items(org.db, org.config.id)}
    quotes = [p for p in rep.placements if p.rule_id == "supplier-quotes-redacted"]
    assert quotes and all(p.a == "present" and p.b == "redacted" for p in quotes)
    mem_a = {m["metadata"]["fission_of"]: m for m in side_rows(rep.side_dbs["a"])[0]}
    mem_b = {m["metadata"]["fission_of"]: m for m in side_rows(rep.side_dbs["b"])[0]}
    for p in quotes:
        real = json.loads(src[p.item_id].content)
        assert json.loads(mem_a[p.item_id]["content"])["price_per_kg"] == real["price_per_kg"]  # owner keeps the price
        masked = json.loads(mem_b[p.item_id]["content"])
        assert masked["price_per_kg"] == "[REDACTED]" and masked["supplier_id"] == real["supplier_id"]
        assert str(real["price_per_kg"]) not in json.dumps(mem_b[p.item_id]["metadata"])
        assert mem_b[p.item_id]["metadata"]["fission_redacted"] == ["price_per_kg"]
        assert p.redacted_fields == ["price_per_kg"]
    assert {r["item_id"] for r in rep.redactions} == {p.item_id for p in quotes}


def test_non_json_content_is_masked_whole_fail_closed(tmp_path):
    org = seeded(tmp_path)
    org.ingest([MemoryItem(id="mem_note1", company_id=org.config.id, partition_id="dept:procurement", residency=Residency.IN,
                           modality=Modality.TEXT, kind="supplier_quote", content="Gulmohar quoted 62 rupees per kg",
                           source_ref="note", created_at=utcnow())])
    rep = engine_execute(org, example_plan(org.config), tmp_path / "out")
    b = {m["metadata"]["fission_of"]: m for m in side_rows(rep.side_dbs["b"])[0]}
    assert "62" not in b["mem_note1"]["content"] and b["mem_note1"]["metadata"]["fission_redacted"] == ["content"]


def test_residency_is_never_violated(tmp_path):
    org = seeded(tmp_path)
    rep = engine_execute(org, example_plan(org.config), tmp_path / "out")
    mem_a, _ = side_rows(rep.side_dbs["a"])
    assert mem_a and not [m for m in mem_a if m["residency"] == "UAE"]  # nothing UAE in the IN-only org
    assert all(m["partition_id"] != "branch:dubai-karama" for m in mem_a)
    # Dubai aggregates (GLOBAL, no PII) were COPY_BOTH: A holds them re-homed to its global partition
    agg = [p for p in rep.placements if p.rule_id == "dubai-aggregates"]
    assert agg and all(p.a == "present" and p.b == "present" for p in agg)
    rehomed = {m["metadata"]["fission_of"]: m for m in mem_a if m["metadata"].get("fission_rehomed_from")}
    assert set(rep.rehomed) == set(rehomed) == {p.item_id for p in agg}
    assert all(m["partition_id"] == "global" and m["residency"] == "GLOBAL" for m in rehomed.values())
    # a plan that asks for a UAE item to land on the IN-only side is blocked, never executed
    bad = example_plan(org.config).model_copy(update={"rules": [
        FissionRule(id="all-to-a", selector=Selector(partition="branch:dubai-*"), action=FissionAction.KEEP_A),
        FissionRule(id="rest-to-a", selector=Selector(partition="*"), action=FissionAction.KEEP_A)]})
    pv = preview(bad, org.db, org.config)
    assert not pv.ok and pv.blocked and all(b["side"] == "a" for b in pv.blocked)
    assert any("residency UAE" in b["reason"] for b in pv.blocked)
    with pytest.raises(ValueError):
        engine_execute(org, bad, tmp_path / "out2")
    assert not (tmp_path / "out2").exists()


def test_plan_must_respect_residency_of_its_partitions(tmp_path):
    org = seeded(tmp_path)
    p = example_plan(org.config)
    bad = p.model_copy(update={"side_a": p.side_a.model_copy(update={"partitions": p.side_a.partitions + ["branch:dubai-karama"]})})
    assert not preview(bad, org.db, org.config).ok  # UAE partition on an IN-only side


def test_preview_writes_nothing(tmp_path, flag):
    org = seeded(tmp_path)
    plan = example_plan(org.config)
    before = (org.db.execute("SELECT COUNT(*) c FROM memory").fetchone()["c"],
              org.db.execute("SELECT COUNT(*) c FROM events").fetchone()["c"],
              org.db.execute("SELECT COUNT(*) c FROM kv").fetchone()["c"],
              len(OrgEvolution(org).records()))
    rep = service.preview(org, plan)
    assert rep.dry_run and rep.ok and rep.side_dbs is None and rep.total_items > 0
    after = (org.db.execute("SELECT COUNT(*) c FROM memory").fetchone()["c"],
             org.db.execute("SELECT COUNT(*) c FROM events").fetchone()["c"],
             org.db.execute("SELECT COUNT(*) c FROM kv").fetchone()["c"],
             len(OrgEvolution(org).records()))
    assert before == after
    assert not list(tmp_path.glob("fission*")) and not (tmp_path / "fission").exists()
    # and over HTTP
    org.close()
    with TestClient(create_app(tmp_path / "f.db")) as c:
        files = sorted(p.name for p in tmp_path.rglob("*"))
        r = c.post("/api/fission/preview")
        assert r.status_code == 200 and r.json()["dry_run"] and r.json()["placements"] == []
        assert sorted(p.name for p in tmp_path.rglob("*") if not p.name.endswith(("-wal", "-shm"))) == [f for f in files if not f.endswith(("-wal", "-shm"))]
        assert c.get("/api/evolution").json() == [] or all(e["kind"] != "org.fission" for e in c.get("/api/evolution").json())


def test_execute_without_owner_approval_is_refused(tmp_path):
    org = seeded(tmp_path)
    plan = example_plan(org.config)
    for who in (None, "rule", "system"):
        with pytest.raises(PermissionError):
            execute(plan, org.db, org.config, tmp_path / "out", fission_id="fis_x", approved_by=who)
    assert not (tmp_path / "out").exists()


def test_propose_then_owner_approval_creates_the_two_orgs(tmp_path, flag, monkeypatch):
    monkeypatch.setenv("MYCELIUM_FISSION_DIR", str(tmp_path / "orgs"))
    org = seeded(tmp_path)
    rec = service.propose(org, example_plan(org.config))
    assert rec.kind == EvolutionKind.ORG_FISSION and rec.status == EvolutionStatus.PROPOSED and rec.requires_owner
    assert rec.evidence_memory_ids and rec.reason and all(c.passed for c in rec.checks)
    assert not (tmp_path / "orgs").exists()  # proposing writes no org
    # an approval that isn't the owner's cannot apply it
    with pytest.raises(ValueError):
        asyncio.run(OrgEvolution(org).approve(rec.id, by="rule"))
    assert OrgEvolution(org).get(rec.id).status == EvolutionStatus.PROPOSED and not (tmp_path / "orgs").exists()
    done = asyncio.run(OrgEvolution(org).approve(rec.id))
    assert done.status == EvolutionStatus.APPLIED and done.approved_by == "owner"
    assert {p.name for p in (tmp_path / "orgs" / rec.id).glob("*.db")} == {"co_dum_pukht_hyderabad.db", "co_dum_pukht_dubai.db"}
    _, rep = service.load(org, rec.id)
    assert not rep.dry_run and set(rep.side_dbs) == {"a", "b"}
    # a second approval is refused (already applied) and nothing is rewritten
    with pytest.raises(ValueError):
        asyncio.run(OrgEvolution(org).approve(rec.id))


def test_approval_refused_when_memory_changed_since_proposal(tmp_path, flag, monkeypatch):
    monkeypatch.setenv("MYCELIUM_FISSION_DIR", str(tmp_path / "orgs"))
    org = seeded(tmp_path)
    rec = service.propose(org, example_plan(org.config))
    org.ingest([MemoryItem(id="mem_late", company_id=org.config.id, partition_id="dept:kitchen", residency=Residency.IN,
                           modality=Modality.TEXT, kind="note", content="late", source_ref="t", created_at=utcnow())])
    with pytest.raises(ValueError, match="changed"):
        asyncio.run(OrgEvolution(org).approve(rec.id))
    assert not (tmp_path / "orgs").exists() and OrgEvolution(org).get(rec.id).status == EvolutionStatus.PROPOSED


def test_apply_is_refused_when_the_flag_is_off(tmp_path, monkeypatch):
    monkeypatch.setenv("MYCELIUM_FISSION", "1")
    org = seeded(tmp_path)
    rec = service.propose(org, example_plan(org.config))
    monkeypatch.delenv("MYCELIUM_FISSION")
    assert not fission_enabled()
    with pytest.raises(ValueError, match="disabled"):
        asyncio.run(OrgEvolution(org).approve(rec.id))


def test_api_flow_preview_propose_get_approve(tmp_path, flag, monkeypatch):
    monkeypatch.setenv("MYCELIUM_FISSION_DIR", str(tmp_path / "orgs"))
    seeded(tmp_path, "api.db").close()
    with TestClient(create_app(tmp_path / "api.db")) as c:
        assert c.get("/api/fission/status").json()["enabled"] is True
        pv = c.post("/api/fission/preview").json()
        assert pv["ok"] and pv["counts"]["REDACT"] > 0 and pv["sample"]
        r = c.post("/api/fission/propose")
        assert r.status_code == 200
        rid = r.json()["record"]["id"]
        assert r.json()["record"]["kind"] == "org.fission" and r.json()["record"]["status"] == "proposed"
        g = c.get(f"/api/fission/{rid}").json()
        assert g["plan"]["company_id"] == "co_dum_pukht_demo" and g["report"]["plan_digest"] == pv["plan_digest"]
        assert g["report"]["placements"] == [] and len(c.get(f"/api/fission/{rid}?full=1").json()["report"]["placements"]) == pv["total_items"]
        assert c.get("/api/fission/evo_nope").status_code == 404
        assert not (tmp_path / "orgs").exists()
        ok = c.post(f"/api/evolution/{rid}/approve")
        assert ok.status_code == 200 and ok.json()["status"] == "applied"
        assert (tmp_path / "orgs" / rid / "co_dum_pukht_dubai.db").exists()
        assert c.get(f"/api/fission/{rid}").json()["report"]["dry_run"] is False
        # unknown company plan -> 422, bad plan body -> 422
        assert c.post("/api/fission/preview", json={"plan": {"company_id": "x"}}).status_code == 422


def test_flag_off_means_no_routes_and_story_unchanged(tmp_path, monkeypatch):
    monkeypatch.delenv("MYCELIUM_FISSION", raising=False)
    with TestClient(create_app(tmp_path / "off.db")) as c:
        assert c.get("/api/fission/status").json() == {"enabled": False, "example_available": False}
        for method, path in (("post", "/api/fission/preview"),
                             ("post", "/api/fission/propose"), ("get", "/api/fission/evo_x")):
            assert getattr(c, method)(path).status_code == 404, path
        steps = c.post("/api/demo/story").json()["steps"]
        assert [s["ok"] for s in steps] == [True] * 11 and not any(s["skipped"] for s in steps)
        assert not [e for e in c.get("/api/events?limit=100000").json() if "fission" in json.dumps(e)]
        assert all(r["kind"] != "org.fission" for r in c.get("/api/evolution").json())
        assert not list(tmp_path.rglob("fission*"))


def test_rule_validation():
    with pytest.raises(ValueError):
        Selector()
    with pytest.raises(ValueError):
        FissionRule(id="r", selector=Selector(kind="x"), action=FissionAction.REDACT)  # REDACT needs fields
    with pytest.raises(ValueError):
        FissionRule(id="r", selector=Selector(kind="x"), action=FissionAction.KEEP_A, redact_fields=["p"])
    with pytest.raises(ValueError):
        FissionRule(id="r", selector=Selector(kind="x"), action=FissionAction.KEEP_A, owner="a")
    side = FissionSide(org_id="o1", name="n", residencies=[Residency.IN], partitions=[])
    with pytest.raises(ValueError):
        FissionPlan(company_id="c", side_a=side, side_b=side, rules=[])  # same org id on both sides
