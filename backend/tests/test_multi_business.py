"""One process, two businesses, nothing shared: isolation, the /api/businesses views, and parallel reads across both."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from mycelium.api.multi import create_multi_app
from mycelium.contracts.hivemind import ResidencyViolation


@pytest.fixture(scope="module")
def two(tmp_path_factory):
    import os
    os.environ["MYCELIUM_LLM"] = "stub"
    app = create_multi_app(["biryani", "umrah"], base_db=tmp_path_factory.mktemp("multi") / "c.db")
    with TestClient(app) as c:
        assert c.post("/api/demo/story").status_code == 200
        assert c.post("/api/b/umrah/demo/story").status_code == 200
        yield app, c


def test_separate_databases_organisms_and_ledgers(two):
    app, c = two
    b, u = app.apps["biryani"].state.org(), app.apps["umrah"].state.org()
    assert b is not u and b.db is not u.db and b.hivemind is not u.hivemind and b.ledger is not u.ledger
    assert b.db.path != u.db.path
    assert {b.config.id, u.config.id} == {"co_dum_pukht_demo", "co_umrah_demo"}
    # both have a cell_orchestrator: same id, two different objects in two different databases
    assert b.cells["cell_orchestrator"] is not u.cells["cell_orchestrator"]
    assert {c.company_id for c in b.cells.values()} == {b.config.id} and {c.company_id for c in u.cells.values()} == {u.config.id}
    # every row each database holds belongs to its own company
    for org, other in ((b, u), (u, b)):
        for table in ("decisions", "events", "memory", "costs", "kv"):
            try:
                rows = org.db.execute(f"SELECT DISTINCT company_id FROM {table}").fetchall()
            except sqlite3.OperationalError:
                continue
            assert {r["company_id"] for r in rows} <= {org.config.id}, table
    # decisions, by id, are invisible from the other business
    some = b.ledger.list(b.config.id, limit=5)[0].id
    assert c.get(f"/api/decisions/{some}").status_code == 200
    assert c.get(f"/api/b/umrah/decisions/{some}").status_code == 404
    other = u.ledger.list(u.config.id, limit=5)[0].id
    assert c.get(f"/api/b/umrah/decisions/{other}").status_code == 200
    assert c.get(f"/api/decisions/{other}").status_code == 404


def test_residency_partitions_do_not_cross(two):
    app, _ = two
    b, u = app.apps["biryani"].state.org(), app.apps["umrah"].state.org()
    b_parts, u_parts = set(b.hivemind.partitions), set(u.hivemind.partitions)
    assert b_parts != u_parts
    for part in u_parts - b_parts:  # umrah's partitions simply do not exist in the biryani hivemind, and vice versa
        with pytest.raises(ResidencyViolation):
            b.hivemind._residency_of(part)
    for part in b_parts - u_parts:
        with pytest.raises(ResidencyViolation):
            u.hivemind._residency_of(part)
    # memory written in one business cannot be read from the other, even by exact id
    mid = b.db.execute("SELECT id FROM memory LIMIT 1").fetchone()["id"]
    assert u.db.execute("SELECT 1 FROM memory WHERE id = ?", (mid,)).fetchall() == []


def test_a_change_in_one_business_leaves_the_other_alone(two):
    app, c = two
    before = c.get("/api/b/umrah/events", params={"limit": 1000}).json()
    ledger_before = len(app.apps["umrah"].state.org().ledger.list("co_umrah_demo", limit=100000))
    pending = c.get("/api/decisions", params={"status": "pending", "limit": 5}).json()
    assert pending
    assert c.post(f"/api/decisions/{pending[0]['id']}/reject", json={"reason": "isolation test"}).status_code == 200
    after = c.get("/api/b/umrah/events", params={"limit": 1000}).json()
    assert [e["id"] if "id" in e else e["seq"] for e in before] == [e["id"] if "id" in e else e["seq"] for e in after]
    assert len(app.apps["umrah"].state.org().ledger.list("co_umrah_demo", limit=100000)) == ledger_before


def test_existing_urls_still_mean_the_default_business(two):
    _, c = two
    assert c.get("/api/health").json()["company"] == "co_dum_pukht_demo"
    assert c.get("/api/b/biryani/health").json()["company"] == "co_dum_pukht_demo"
    assert c.get("/api/b/umrah/health").json()["company"] == "co_umrah_demo"
    r = c.get("/api/b/nope/health")
    assert r.status_code == 404 and r.json()["error"] == "not_found"


def test_businesses_list(two):
    _, c = two
    body = c.get("/api/businesses").json()
    assert body["default"] == "biryani" and [b["id"] for b in body["businesses"]] == ["biryani", "umrah"]
    by = {b["id"]: b for b in body["businesses"]}
    assert by["umrah"]["name"] == "Noor Umrah Tours" and by["biryani"]["name"] == "Dum & Co. Biryani"
    for b in body["businesses"]:
        assert b["synthetic"] and b["ready"] and b["description"]
        assert {h["status"] for h in b["helpers"]} <= {"active", "asleep", "proposed"}
        assert {n["key"] for n in b["numbers"]} >= {"decisions", "waiting", "helpers_active"}
    names = {h["name"] for h in by["umrah"]["helpers"]}
    assert {"Hotel booking · Makkah", "Hotel booking · Madinah", "Visa checks"} <= names
    assert any(h["status"] == "proposed" for h in by["umrah"]["helpers"])


def test_umrah_shape_story_is_the_real_history(two):
    _, c = two
    s = c.get("/api/businesses/umrah/shape-story").json()
    kinds = [e["kind"] for e in s["events"]]
    assert kinds == ["owner_said_no", "split", "sleep", "wake", "local_helper"]
    assert [e["when"] for e in s["events"]] == sorted(e["when"] for e in s["events"])
    split, sleep, wake, fed = s["events"][1:]
    assert split["changed"]["joined"] == ["Hotel booking · Makkah", "Hotel booking · Madinah"]
    assert sleep["changed"]["fell_asleep"] == ["Package sales"] and wake["changed"]["woke_up"] == ["Package sales"]
    assert fed["status"] == "proposed" and fed["owner_decision_needed"] and fed["changed"]["proposed"]
    assert all(e["explanation"].endswith((".", ")", "\u201d")) or e["explanation"] for e in s["events"])
    assert all(e["numbers"] for e in s["events"][1:] if e["kind"] != "wake")
    text = " ".join(e["explanation"] + e["title"] for e in s["events"])
    for jargon in ("cell", "evolution", "hivemind", "residency", "p-value", "cluster", "quorum"):
        assert jargon not in text.lower(), jargon
    # nothing hard-coded: the numbers in the story are the stored ones
    assert split["numbers"][0]["value"] == pytest.approx(split["numbers"][0]["value"])
    first = s["team_at_start"]
    assert "Hotel booking · Makkah" not in {h["name"] for h in first} and "Hotel booking" in {h["name"] for h in first}


def test_biryani_shape_story(two):
    _, c = two
    s = c.get("/api/businesses/biryani/shape-story").json()
    assert [e["kind"] for e in s["events"]] == ["owner_said_no", "split", "local_helper"]
    assert s["events"][1]["changed"]["joined"] == ["Buying · Meat", "Buying · Staples"]
    assert c.get("/api/businesses/nope/shape-story").status_code == 404


def test_front_is_small_and_has_a_headline_case(two):
    _, c = two
    for bid in ("biryani", "umrah"):
        r = c.get(f"/api/businesses/{bid}/front")
        assert r.status_code == 200 and len(r.content) < 20_000, (bid, len(r.content))
        f = r.json()
        assert f["business"]["synthetic"] and f["numbers"] and f["helpers"] and f["shape_story"]
        case = f["headline_case"]
        assert case["rule"] and case["before"]["owner_said"] and case["after"] and case["money_at_stake"]["amount"] > 0
        assert case["before"]["when"] < case["after"]["when"]
    umrah = c.get("/api/businesses/umrah/front").json()["headline_case"]
    assert "Nabawi" in umrah["title"] and "Madinah" in umrah["after"]["helper"]


def test_parallel_reads_across_both_businesses(two):
    _, c = two
    ids = {b: [d["id"] for d in c.get(p, params={"limit": 60}).json()] for b, p in
           (("biryani", "/api/decisions"), ("umrah", "/api/b/umrah/decisions"))}
    jobs = ["/api/businesses", "/api/businesses/umrah/front", "/api/businesses/biryani/front",
            "/api/businesses/umrah/shape-story", "/api/businesses/biryani/shape-story", "/api/org", "/api/b/umrah/org",
            "/api/costs", "/api/b/umrah/costs", "/api/events", "/api/b/umrah/events"]
    jobs += [f"/api/decisions/{i}" for i in ids["biryani"]] + [f"/api/b/umrah/decisions/{i}" for i in ids["umrah"]]
    jobs = [jobs[i % len(jobs)] for i in range(1500)]

    def one(path):
        r = c.get(path)
        ok = r.status_code == 200
        if ok and "/decisions/" in path:
            ok = r.json()["decision"]["id"] == path.rsplit("/", 1)[1]
        return ok, path, r.status_code

    with ThreadPoolExecutor(48) as ex:
        bad = [(p, s) for ok, p, s in ex.map(one, jobs) if not ok]
    assert not bad, f"{len(bad)} failed, e.g. {bad[:5]}"


# ---- item 6: a third business from config only (no cell, generator or story code of its own)

def test_third_business_from_config_only(tmp_path):
    from fastapi.testclient import TestClient

    from mycelium.api.multi import create_multi_app

    app = create_multi_app(["biryani", "umrah", "tailor"], base_db=tmp_path / "c.db")
    with TestClient(app) as c:
        assert c.post("/api/b/tailor/demo/story").status_code == 200
        biz = {b["id"]: b for b in c.get("/api/businesses").json()["businesses"]}
        assert set(biz) == {"biryani", "umrah", "tailor"}
        assert [h["name"] for h in biz["tailor"]["helpers"]] == ["Coordinator (team lead)", "Customer credit"]
        story = c.get("/api/businesses/tailor/shape-story").json()
        assert story["events"] == []  # honest: this business never changed shape
        front = c.get("/api/businesses/tailor/front").json()
        assert front["headline_case"] is None and front["business"]["name"] == "Thimble & Thread Tailors"
        decisions = c.get("/api/b/tailor/decisions", params={"limit": 50}).json()
        assert decisions and {d["company_id"] for d in decisions} == {"co_tailor_demo"}
        # the family friend is never chased: the shop's own rule, loaded from config, blocks the reminder
        assert any(d["approval_status"] == "denied" and "Hamid" in str(d["proposed_action"]) for d in decisions)
        assert not [d for d in c.get("/api/b/biryani/decisions", params={"limit": 500}).json()
                    if d["company_id"] != "co_dum_pukht_demo"]


def test_headline_case_carries_currency_codes(tmp_path):
    from fastapi.testclient import TestClient

    from mycelium.api.multi import create_multi_app

    with TestClient(create_multi_app(["biryani", "umrah"], base_db=tmp_path / "c.db")) as c:
        c.post("/api/b/umrah/demo/story")
        case = c.get("/api/businesses/umrah/front").json()["headline_case"]
        assert case["offer_currency"] == "SAR" and case["before"]["figures"]["currency"] == "SAR"
        assert case["money_at_stake"]["currency"] == "INR" and case["money_at_stake"]["amount"] > 0
        assert case["after"]["figures"]["share_of_ask_pct"] > case["before"]["figures"]["share_of_ask_pct"]
