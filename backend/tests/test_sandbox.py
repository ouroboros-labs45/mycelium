"""Judge sandbox (SYNTHETIC): the real split rule decides; nothing is scripted; visitors never touch each other or the main demo."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from mycelium.api import public
from mycelium.api.sandbox import create_sandbox_app
from mycelium.sandbox import SandboxManager


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


@pytest.fixture(scope="module")
def env(tmp_path_factory):
    clock = Clock()
    mgr = SandboxManager(max_sessions=3, ttl_s=60, max_age_s=600, max_per_client=3, base_dir=tmp_path_factory.mktemp("sb"), clock=clock)
    with TestClient(create_sandbox_app(mgr)) as c:
        yield c, mgr, clock
    mgr.close()


def start(c):
    r = c.post("/api/sandbox/umrah/start")
    assert r.status_code == 200 and r.json()["status"] == "ok", r.text
    return r.json()


def answer(c, sid, pick):
    o = c.get(f"/api/sandbox/{sid}/offer").json()["offer"]
    r = c.post(f"/api/sandbox/{sid}/answer", json={"offer_id": o["offer_id"], "decision": pick(o)})
    assert r.status_code == 200, r.text
    return o, r.json()


def drain(c, sid, pick, limit=40):
    out = []
    for _ in range(limit):
        o = c.get(f"/api/sandbox/{sid}/offer").json()
        if o["offer"] is None:
            return out
        r = c.post(f"/api/sandbox/{sid}/answer", json={"offer_id": o["offer"]["offer_id"], "decision": pick(o["offer"])})
        out.append((o["offer"], r.json()))
    return out


def test_start_state_is_real_and_below_the_limit(env):
    c, mgr, _ = env
    j = start(c)
    r = j["rule"]
    assert r["state"] == "below_limit" and r["main"]["limit"] == 1.5 and r["main"]["value"] < 1.5  # nothing lowered or scripted
    assert r["city_counted"] == "Madinah" and r["rejections_needed"] == 7 and r["rejections_counted"] == 5
    assert "19 earlier" not in str(r["history_note"]) and "earlier rejections are on record" in r["history_note"]
    assert any(a["assumed"] for a in r["details"]["assumptions"])
    assert [h["name"] for h in j["team"]].count("Hotel booking") == 1 and j["session"]["simulated"] is True
    c.delete(f"/api/sandbox/{j['session']['id']}")


def test_rejecting_weak_offers_leads_to_a_split_and_the_next_madinah_offer_comes_from_the_specialist(env):
    c, mgr, _ = env
    sid = start(c)["session"]["id"]
    seen = []
    for _ in range(12):
        o, a = answer(c, sid, lambda o: "reject" if o["share_of_ask_pct"] < 80 else "approve")
        seen.append(a["rule"]["main"]["value"])
        if a["rule"]["state"] == "can_split":
            break
    assert a["rule"]["state"] == "can_split" and seen == sorted(seen)  # the meter only rises with rejections
    assert a["rule"]["main"]["value"] >= a["rule"]["main"]["limit"]
    ended = c.post(f"/api/sandbox/{sid}/end-week").json()
    assert ended["changed"] is True and sorted(ended["new_helpers"]) == ["Hotels Desk · madinah", "Hotels Desk · makkah"]
    ba = ended["before_after"]
    assert ba["before"]["city"] == ba["after"]["city"] == "Madinah"
    assert ba["before"]["from_helper"] == "Hotel booking" and ba["after"]["from_helper"] == "Hotel booking · Madinah"
    assert ba["before"]["currency"] == ba["after"]["currency"] == "SAR"
    assert ba["after"]["share_of_ask_pct"] > ba["before"]["share_of_ask_pct"]
    names = [h["name"] for h in ended["team"]]
    assert "Hotel booking · Madinah" in names and "Hotel booking · Makkah" in names
    c.delete(f"/api/sandbox/{sid}")


def test_approving_everything_does_not_split_and_says_why(env):
    c, mgr, _ = env
    sid = start(c)["session"]["id"]
    drain(c, sid, lambda o: "approve")
    ended = c.post(f"/api/sandbox/{sid}/end-week").json()
    assert ended["changed"] is False and ended["headline"].startswith("Nothing changed")
    assert "limit" in ended["why"] and "still the cheaper way" in ended["why"]
    assert all("Hotel booking" == h["name"] or "Hotel booking ·" not in h["name"] for h in ended["team"])
    # the judge can carry on: no error, the same sandbox still answers
    assert c.get(f"/api/sandbox/{sid}/state").status_code == 200
    assert c.post(f"/api/sandbox/{sid}/advance", json={"weeks": 1}).status_code == 409  # time cannot pass until the team changed
    c.delete(f"/api/sandbox/{sid}")


def test_meter_is_not_one_answer_late_and_approval_never_raises_it(env):
    c, mgr, _ = env
    sid = start(c)["session"]["id"]
    start_value = c.get(f"/api/sandbox/{sid}/state").json()["rule"]["main"]["value"]
    last = start_value
    for _ in range(10):
        o, a = answer(c, sid, lambda o: "reject" if o["city"] == "Madinah" and o["band"] == "A" else "approve")
        now = a["rule"]["main"]["value"]
        if o["city"] == "Madinah" and o["band"] == "A":
            assert now > last or a["rule"]["state"] == "can_split"  # a Madinah rejection shows at once
        else:
            assert now <= last + 1e-9  # an approval never pushes the meter up
        last = now
    c.delete(f"/api/sandbox/{sid}")


def test_two_sandboxes_are_separate_and_leave_the_template_alone(env):
    c, mgr, _ = env
    a, b = start(c)["session"]["id"], start(c)["session"]["id"]
    drain(c, a, lambda o: "reject" if o["share_of_ask_pct"] < 80 else "approve")
    ended = c.post(f"/api/sandbox/{a}/end-week").json()
    other = c.get(f"/api/sandbox/{b}/state").json()
    assert ended["changed"] is True
    assert other["rule"]["state"] == "below_limit" and other["rule"]["rejections_counted"] == 5 and other["offers_left"] == 28
    assert a != b and mgr.sessions[a].path != mgr.sessions[b].path
    fresh = start(c)
    assert fresh["rule"]["rejections_counted"] == 5 and fresh["offers_left"] == 28  # a new visitor starts from the recorded state
    for s in (a, b, fresh["session"]["id"]):
        c.delete(f"/api/sandbox/{s}")


def test_time_passes_sales_sleeps_and_wakes_through_the_engine(env):
    c, mgr, _ = env
    sid = start(c)["session"]["id"]
    drain(c, sid, lambda o: "reject" if o["share_of_ask_pct"] < 80 else "approve")
    assert c.post(f"/api/sandbox/{sid}/end-week").json()["changed"]
    assert c.post(f"/api/sandbox/{sid}/enquiry").status_code == 409  # not asleep yet
    moved = c.post(f"/api/sandbox/{sid}/advance", json={"weeks": 7}).json()
    assert moved["sales"]["status"] == "hibernating" and moved["session"]["simulated"] is True
    woke = c.post(f"/api/sandbox/{sid}/enquiry").json()
    assert woke["woke"] is True and woke["headline"] == "A new enquiry arrived and Sales woke up."
    assert woke["sales"]["status"] == "active"
    c.delete(f"/api/sandbox/{sid}")


def test_expiry_and_places(env):
    c, mgr, clock = env
    a = start(c)["session"]["id"]
    clock.t += 30
    assert c.get(f"/api/sandbox/{a}/state").status_code == 200  # touching it keeps it alive
    clock.t += 59
    assert c.get(f"/api/sandbox/{a}/state").status_code == 200
    clock.t += 61
    gone = c.get(f"/api/sandbox/{a}/state")
    assert gone.status_code == 410 and gone.json()["fallback"]["recorded_story"].endswith("/umrah/shape-story")
    assert a not in mgr.sessions and not mgr.sessions.get(a)
    ids = [start(c)["session"]["id"] for _ in range(3)]  # all places taken: a plain "busy" answer, not an error
    busy = c.post("/api/sandbox/umrah/start")
    assert busy.status_code == 200 and busy.json()["status"] == "busy"
    assert busy.json()["fallback"]["recorded_story"] and busy.json()["places"] == {"in_use": 3, "total": 3}
    clock.t += 700  # past the maximum age
    assert c.post("/api/sandbox/umrah/start").json()["status"] == "ok"
    for s in list(mgr.sessions):
        c.delete(f"/api/sandbox/{s}")
    assert ids


def test_an_answer_to_an_unknown_offer_is_refused(env):
    c, mgr, _ = env
    sid = start(c)["session"]["id"]
    assert c.post(f"/api/sandbox/{sid}/answer", json={"offer_id": "nope", "decision": "reject"}).status_code == 409
    assert c.post(f"/api/sandbox/{sid}/answer", json={"offer_id": "x", "decision": "maybe"}).status_code == 422
    c.delete(f"/api/sandbox/{sid}")


def test_it_refuses_to_run_with_a_live_llm(tmp_path, monkeypatch):
    monkeypatch.setenv("MYCELIUM_LLM", "agy")
    mgr = SandboxManager(base_dir=tmp_path)
    with TestClient(create_sandbox_app(mgr)) as c:
        j = c.post("/api/sandbox/umrah/start").json()
    assert j["status"] == "unavailable" and j["fallback"]["recorded_story"]
    mgr.close()


def test_public_rate_limits_hold(tmp_path, monkeypatch):
    monkeypatch.setenv("MYCELIUM_PUBLIC", "1")
    monkeypatch.setenv("MYCELIUM_LLM", "stub")
    mgr = SandboxManager(base_dir=tmp_path, max_sessions=100, max_per_client=100)
    limiter = public.RateLimiter(per_client=6, window_s=60)
    app = create_sandbox_app(mgr, limiter=limiter)
    with TestClient(app) as c:
        assert c.get("/docs").status_code == 404 and c.get("/openapi.json").status_code == 404
        codes = [c.post("/api/sandbox/umrah/start").status_code for _ in range(9)]
        assert codes[:6] == [200] * 6 and codes[6:] == [429] * 3
        assert c.post("/api/sandbox/umrah/start", headers={"cf-connecting-ip": "203.0.113.9"}).status_code == 200  # another visitor
        assert c.post("/api/sandbox/x/answer", content=b"x" * 70000, headers={"cf-connecting-ip": "203.0.113.10"}).status_code == 413
    mgr.close()


def test_mounted_in_the_multi_app_without_touching_the_main_demo(tmp_path):
    from mycelium.api.multi import create_multi_app

    with TestClient(create_multi_app(["biryani", "umrah"], base_db=tmp_path / "m.db")) as c:
        c.post("/api/b/umrah/demo/story")
        before = c.get("/api/b/umrah/decisions?limit=1000").json()
        sid = c.post("/api/sandbox/umrah/start").json()["session"]["id"]
        drain(c, sid, lambda o: "reject")
        c.post(f"/api/sandbox/{sid}/end-week")
        after = c.get("/api/b/umrah/decisions?limit=1000").json()
        assert before == after  # the main Umrah demo data did not move
        assert c.get("/api/businesses").status_code == 200
