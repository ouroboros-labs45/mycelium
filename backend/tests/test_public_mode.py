"""Public-demo mode: LLM spend guard, cache seeding, rate limits, reset, auto story."""

import json

from fastapi.testclient import TestClient

from mycelium.api import public
from mycelium.api.app import create_app


def test_guard_downgrades_live_llm_only_in_public_mode():
    env = {"MYCELIUM_PUBLIC": "1", "MYCELIUM_LLM": "agy"}
    assert public.guard_llm_mode(env) == "agy" and env["MYCELIUM_LLM"] == "cached"
    env = {"MYCELIUM_PUBLIC": "1", "MYCELIUM_LLM": "stub"}
    assert public.guard_llm_mode(env) is None and env["MYCELIUM_LLM"] == "stub"
    env = {"MYCELIUM_LLM": "agy"}
    assert public.guard_llm_mode(env) is None and env["MYCELIUM_LLM"] == "agy"


def test_seed_cache_copies_once(tmp_path):
    seed = tmp_path / "seed.json"
    seed.write_text(json.dumps({"k": {"text": "hi"}}))
    target = tmp_path / "data" / "cache.json"
    assert public.seed_llm_cache(target, seed) is True
    target.write_text("{}")  # never clobber a cache that already exists
    assert public.seed_llm_cache(target, seed) is False and target.read_text() == "{}"


def test_shipped_seed_cache_is_valid_json():
    d = json.loads(public.SEED_CACHE.read_text())
    assert len(d) > 100 and all("text" in v for v in d.values())


def test_rate_limiter_per_client_and_heavy_cooldown():
    t = [0.0]
    rl = public.RateLimiter(per_client=3, window_s=60, heavy_cooldown_s=120, clock=lambda: t[0])
    assert all(rl.check("a", "/api/tasks")[0] for _ in range(3))
    assert rl.check("a", "/api/tasks")[0] is False
    assert rl.check("b", "/api/tasks")[0] is True  # other visitors unaffected
    t[0] = 61
    assert rl.check("a", "/api/tasks")[0] is True
    assert rl.check("c", "/api/demo/story")[0] is True
    ok, why, retry = rl.check("d", "/api/demo/reset")  # heavy actions share one global cooldown
    assert not ok and "try again" in why and retry > 0


def test_public_app_rate_limits_and_resets(tmp_path, monkeypatch):
    monkeypatch.setenv("MYCELIUM_PUBLIC", "1")
    monkeypatch.setenv("MYCELIUM_LLM", "stub")
    monkeypatch.setenv("MYCELIUM_LLM_CACHE", str(tmp_path / "cache.json"))
    monkeypatch.setenv("MYCELIUM_DB", str(tmp_path / "m.db"))
    with TestClient(create_app()) as c:
        r = c.post("/api/demo/reset", headers={"cf-connecting-ip": "1.1.1.1"})
        assert r.status_code == 200 and r.json()["reset"] is True
        assert len(c.get("/api/decisions").json()) > 0
        r = c.post("/api/demo/story", headers={"cf-connecting-ip": "2.2.2.2"})
        assert r.status_code == 429 and r.json()["error"] == "rate_limited" and "Retry-After" in r.headers
        assert c.get("/api/health").json()["ok"] is True  # reads are never limited


def test_reset_is_404_outside_public_mode(tmp_path, monkeypatch):
    monkeypatch.delenv("MYCELIUM_PUBLIC", raising=False)
    monkeypatch.setenv("MYCELIUM_LLM", "stub")
    monkeypatch.setenv("MYCELIUM_LLM_CACHE", str(tmp_path / "cache.json"))
    monkeypatch.setenv("MYCELIUM_DB", str(tmp_path / "m.db"))
    with TestClient(create_app()) as c:
        assert c.post("/api/demo/reset").status_code == 404


def test_public_mode_hides_api_docs(monkeypatch, tmp_path):
    monkeypatch.setenv("MYCELIUM_PUBLIC", "1")
    monkeypatch.setenv("MYCELIUM_LLM", "stub")
    monkeypatch.setenv("MYCELIUM_DB", str(tmp_path / "d.db"))
    from fastapi.testclient import TestClient
    from mycelium.api.app import create_app
    with TestClient(create_app()) as c:
        for p in ("/docs", "/redoc", "/openapi.json"):
            assert c.get(p).status_code == 404


def _public_env(monkeypatch, tmp_path):
    monkeypatch.setenv("MYCELIUM_PUBLIC", "1")
    monkeypatch.setenv("MYCELIUM_LLM", "stub")
    monkeypatch.setenv("MYCELIUM_LLM_CACHE", str(tmp_path / "cache.json"))
    monkeypatch.setenv("MYCELIUM_DB", str(tmp_path / "m.db"))
    monkeypatch.delenv("MYCELIUM_AUTO_STORY", raising=False)


def test_public_body_and_text_limits(monkeypatch, tmp_path):
    _public_env(monkeypatch, tmp_path)
    with TestClient(create_app()) as c:
        big = "x" * (public.MAX_BODY_BYTES + 10)
        r = c.post("/api/decisions/nope/reject", content=json.dumps({"reason": big}), headers={"content-type": "application/json"})
        assert r.status_code == 413
        r = c.post("/api/decisions/nope/reject", json={"reason": "x" * (public.MAX_TEXT_CHARS + 1)})
        assert r.status_code == 422


def test_reset_swaps_in_a_fresh_story_and_keeps_reads_working(monkeypatch, tmp_path):
    _public_env(monkeypatch, tmp_path)
    with TestClient(create_app()) as c:
        r = c.post("/api/demo/reset")
        assert r.status_code == 200 and r.json()["reset"] is True
        n = len(c.get("/api/decisions?limit=500").json())
        assert n > 20
        assert not (tmp_path / "m.db.next").exists()
        assert c.get("/api/world/calibration").json()["calibrated"] is True  # restore() ran on the swapped-in org
    with TestClient(create_app()) as c:  # survives a restart from the swapped-in file
        assert len(c.get("/api/decisions?limit=500").json()) == n


def test_rate_limiter_forgets_stale_visitors(monkeypatch):
    monkeypatch.setattr(public, "MAX_TRACKED_CLIENTS", 3)
    t = [0.0]
    rl = public.RateLimiter(per_client=5, window_s=60, clock=lambda: t[0])
    for i in range(5):
        rl.check(f"ip{i}", "/api/tasks")
    t[0] = 200
    rl.check("new", "/api/tasks")
    assert set(rl.hits) == {"new"}
