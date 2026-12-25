"""Public-demo mode: LLM spend guard, cache seeding, rate limits, reset, auto story."""

import asyncio
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import pytest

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


DIAL_PATH = "/api/cells/cell_prep_forecaster/dial"
DIAL_BODY = {"capability": "prep.set_quantities", "level": "AUTO"}


def _dial(data):
    cell = next(c for c in data["cells"] if c["id"] == "cell_prep_forecaster")
    return cell["autonomy"]["prep.set_quantities"]


async def _fast_story(org):
    return [{"id": "test", "ok": True}]


def _fake_idle(monkeypatch):
    """Drive the idle loop one iteration at a time without changing asyncio's clock."""
    import importlib
    from types import SimpleNamespace

    app_module = importlib.import_module("mycelium.api.app")
    now = [0.0]
    ready, ticks = asyncio.Queue(), asyncio.Queue()

    async def idle_sleep(delay):
        ready.put_nowait(delay)
        await ticks.get()

    class AsyncioProxy:
        def __getattr__(self, name):
            return getattr(asyncio, name)

        sleep = staticmethod(idle_sleep)

    monkeypatch.setattr(app_module, "asyncio", AsyncioProxy())
    monkeypatch.setattr(app_module, "time", SimpleNamespace(monotonic=lambda: now[0]))
    monkeypatch.setenv("MYCELIUM_IDLE_RESET_S", "10")

    async def advance(seconds):
        now[0] += seconds
        ticks.put_nowait(None)

    async def waiting():
        await asyncio.wait_for(ready.get(), timeout=10)

    return advance, waiting


def test_reset_selects_new_file_and_restart_ignores_pointer_outside_public(monkeypatch, tmp_path):
    _public_env(monkeypatch, tmp_path)
    from mycelium.demo import story
    from mycelium.contracts import Autonomy

    async def story_with_marker(org):
        org.set_dial("cell_prep_forecaster", "prep.set_quantities", Autonomy.AUTO)
        return await _fast_story(org)

    monkeypatch.setattr(story, "run_story", story_with_marker)
    main = tmp_path / "m.db"
    with TestClient(create_app()) as c:
        assert c.post("/api/demo/reset").status_code == 200
        selected = tmp_path / (tmp_path / "m.db.current").read_text().strip()
        assert selected != main and selected.is_file()
        assert _dial(c.get("/api/org").json()) == 2
    assert not main.exists()
    with TestClient(create_app()) as c:
        assert _dial(c.get("/api/org").json()) == 2
    monkeypatch.delenv("MYCELIUM_PUBLIC")
    with TestClient(create_app()) as c:
        assert _dial(c.get("/api/org").json()) == 0
    assert selected.is_file()


@pytest.mark.parametrize("name", ["missing.db", "../outside.db", "", "unreadable", "outside-link.db"])
def test_invalid_sidecar_falls_back(monkeypatch, tmp_path, name):
    _public_env(monkeypatch, tmp_path)
    dbdir = tmp_path / "db"
    dbdir.mkdir()
    monkeypatch.setenv("MYCELIUM_DB", str(dbdir / "m.db"))
    (tmp_path / "outside.db").write_text("unrelated")
    pointer = dbdir / "m.db.current"
    if name == "unreadable":
        pointer.mkdir()
    else:
        if name == "outside-link.db":
            (dbdir / name).symlink_to(tmp_path / "outside.db")
        pointer.write_text(name)
    with TestClient(create_app()) as c:
        assert c.get("/api/health").status_code == 200
        assert (dbdir / "m.db").is_file()
        assert (tmp_path / "outside.db").read_text() == "unrelated"


def test_startup_removes_only_orphan_rebuild_files(monkeypatch, tmp_path):
    _public_env(monkeypatch, tmp_path)
    selected = tmp_path / ("m.db.rebuild-" + "c" * 32)
    with TestClient(create_app(selected)) as c:
        assert c.get("/api/health").status_code == 200
    (tmp_path / "m.db.current").write_text(selected.name)
    orphan = tmp_path / ("m.db.rebuild-" + "a" * 32)
    wal_only = tmp_path / ("m.db.rebuild-" + "b" * 32 + "-wal")
    orphans = [orphan, Path(str(orphan) + "-wal"), Path(str(orphan) + "-shm"), wal_only]
    unrelated = [tmp_path / "other.db", tmp_path / "m.db.rebuild-short",
                 tmp_path / ("m.db.rebuild-" + "A" * 32), tmp_path / (orphan.name + ".backup")]
    for path in orphans + unrelated:
        path.write_text("keep?" if path in orphans else "keep")
    with TestClient(create_app()) as c:
        assert c.get("/api/health").status_code == 200
        assert selected.is_file()
        assert all(not path.exists() for path in orphans)
        assert all(path.read_text() == "keep" for path in unrelated)


@pytest.mark.parametrize("failure", ["step", "pointer", "restore"])
def test_failed_reset_keeps_live_database(monkeypatch, tmp_path, failure):
    _public_env(monkeypatch, tmp_path)
    from mycelium.demo import story

    if failure == "step":
        async def broken_step(org, step):
            raise RuntimeError("story step failed")
        monkeypatch.setattr(story, "_run_step", broken_step)
    else:
        monkeypatch.setattr(story, "run_story", _fast_story)
        if failure == "pointer":
            def broken_replace(*args):
                raise OSError("sidecar rename failed")
            monkeypatch.setattr(public.os, "replace", broken_replace)
        else:
            from mycelium.demo import calibration
            original_restore = calibration.restore
            calls = 0

            def broken_restore(org):
                nonlocal calls
                calls += 1
                if calls > 1:
                    raise RuntimeError("calibration restore failed")
                return original_restore(org)
            monkeypatch.setattr(calibration, "restore", broken_restore)

    with TestClient(create_app(), raise_server_exceptions=False) as c:
        assert c.post(DIAL_PATH, json=DIAL_BODY).status_code == 200
        r = c.post("/api/demo/reset")
        assert r.status_code == 500
        assert set(r.json()) == {"error", "detail", "path"}
        assert _dial(c.get("/api/org").json()) == 2
        assert c.get("/api/events").status_code == 200
        assert (tmp_path / "m.db").is_file()
        assert not list(tmp_path.glob("m.db.rebuild-*"))
        assert not (tmp_path / "m.db.current").exists()


def test_read_pins_old_generation_past_retirement_delay(monkeypatch, tmp_path):
    _public_env(monkeypatch, tmp_path)
    from mycelium.demo import story
    from mycelium.store.sqlite import SqliteDecisionLedger

    monkeypatch.setattr(story, "run_story", _fast_story)
    monkeypatch.setattr(public, "RETIRE_DELAY_S", 0, raising=False)
    started, release, closed = threading.Event(), threading.Event(), threading.Event()
    original_list = SqliteDecisionLedger.list
    from mycelium.runtime import Organism
    original_close = Organism.close
    main = tmp_path / "m.db"

    def paused_list(self, *args, **kwargs):
        if Path(self.db.path) == main:
            started.set()
            assert release.wait(10)
        return original_list(self, *args, **kwargs)

    def tracked_close(self):
        original_close(self)
        if Path(self.db.path) == main:
            closed.set()

    monkeypatch.setattr(SqliteDecisionLedger, "list", paused_list)
    monkeypatch.setattr(Organism, "close", tracked_close)
    with TestClient(create_app(), raise_server_exceptions=False) as c:
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(c.get, "/api/decisions")
            try:
                assert started.wait(10)
                assert c.post("/api/demo/reset").status_code == 200
                assert c.get("/api/health").status_code == 200
                assert not closed.is_set() and main.exists()
            finally:
                release.set()
            assert pending.result(timeout=10).status_code == 200
            assert closed.wait(10)
    assert not main.exists()


def test_idle_reset_discards_build_after_visitor_change_and_retries(monkeypatch, tmp_path):
    _public_env(monkeypatch, tmp_path)
    from mycelium.demo import story
    started, release = threading.Event(), threading.Event()
    builds = []

    async def paused_story(org):
        builds.append(org.db.path)
        if len(builds) == 1:
            started.set()
            assert release.wait(10)
        return await _fast_story(org)

    monkeypatch.setattr(story, "run_story", paused_story)

    async def scenario():
        advance, waiting = _fake_idle(monkeypatch)
        app = create_app()
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
                await waiting()
                assert (await c.post(DIAL_PATH, json=DIAL_BODY)).status_code == 200
                await advance(10)
                try:
                    assert await asyncio.to_thread(started.wait, 10)
                    # A conflict must release the reserved shared cooldown.
                    assert (await c.post("/api/demo/reset")).status_code == 409
                    assert (await c.post(DIAL_PATH, json={**DIAL_BODY, "level": "APPROVE"})).status_code == 200
                finally:
                    release.set()
                await waiting()
                assert _dial((await c.get("/api/org")).json()) == 1
                assert not Path(builds[0]).exists()
                await advance(9)
                await waiting()
                assert len(builds) == 1
                await advance(1)
                await waiting()
                assert len(builds) == 2 and builds[0] != builds[1]
                assert _dial((await c.get("/api/org")).json()) == 0
                assert (await c.post("/api/demo/reset")).status_code == 200

    asyncio.run(scenario())


def test_failed_idle_rebuild_waits_full_idle_period(monkeypatch, tmp_path):
    _public_env(monkeypatch, tmp_path)
    from mycelium.demo import story
    builds = []

    async def failing_story(org):
        builds.append(org.db.path)
        raise RuntimeError("build failed")

    monkeypatch.setattr(story, "run_story", failing_story)

    async def scenario():
        advance, waiting = _fake_idle(monkeypatch)
        app = create_app()
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
                await waiting()
                assert (await c.post(DIAL_PATH, json=DIAL_BODY)).status_code == 200
                await advance(10)
                await waiting()
                assert len(builds) == 1
                await advance(9)
                await waiting()
                assert len(builds) == 1
                await advance(1)
                await waiting()
                assert len(builds) == 2
                assert _dial((await c.get("/api/org")).json()) == 2

    asyncio.run(scenario())


def test_cancelled_reset_keeps_story_lock_and_cleans_candidate(monkeypatch, tmp_path):
    _public_env(monkeypatch, tmp_path)
    from mycelium.demo import story
    started, release = threading.Event(), threading.Event()
    builds = []

    async def paused_story(org):
        builds.append(org.db.path)
        started.set()
        assert release.wait(10)
        return await _fast_story(org)

    monkeypatch.setattr(story, "run_story", paused_story)

    async def scenario():
        advance, waiting = _fake_idle(monkeypatch)
        app = create_app()
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
                await waiting()
                assert (await c.post(DIAL_PATH, json=DIAL_BODY)).status_code == 200
                reset = asyncio.create_task(c.post("/api/demo/reset"))
                try:
                    assert await asyncio.to_thread(started.wait, 10)
                    reset.cancel()
                    await advance(10)
                    # Idle loop must skip the still-locked story, despite the cancellation.
                    await waiting()
                    assert len(builds) == 1
                    assert not reset.done()
                finally:
                    release.set()
                    with pytest.raises(asyncio.CancelledError):
                        await asyncio.wait_for(reset, 10)
                assert not Path(builds[0]).exists()
                assert _dial((await c.get("/api/org")).json()) == 2

    asyncio.run(scenario())


def test_heavy_validation_does_not_spend_cooldown_and_overlap_is_refused(monkeypatch, tmp_path):
    _public_env(monkeypatch, tmp_path)
    from mycelium.demo import story

    async def scenario():
        started, release = asyncio.Event(), asyncio.Event()

        async def paused_story(org):
            started.set()
            await release.wait()
            return await _fast_story(org)

        monkeypatch.setattr(story, "run_story", paused_story)
        app = create_app()
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
                assert (await c.post("/api/demo/seed-week", json={"week_start": "bad"})).status_code == 422
                first = asyncio.create_task(c.post("/api/demo/story"))
                ready = asyncio.create_task(started.wait())
                try:
                    await asyncio.wait({first, ready}, timeout=10, return_when=asyncio.FIRST_COMPLETED)
                    assert started.is_set()
                    assert (await c.post("/api/demo/reset", headers={"cf-connecting-ip": "other"})).status_code == 429
                finally:
                    ready.cancel()
                    await asyncio.gather(ready, return_exceptions=True)
                    release.set()
                    result = await first
                assert result.status_code == 200
                assert (await c.post("/api/demo/reset")).status_code == 429

    asyncio.run(scenario())


def test_router_preview_has_own_per_visitor_budget(monkeypatch, tmp_path):
    _public_env(monkeypatch, tmp_path)
    original = public.RateLimiter
    monkeypatch.setattr(public, "RateLimiter", lambda: original(clock=lambda: 0.0))
    with TestClient(create_app()) as c:
        assert c.get("/api/router/side-by-side").status_code == 200
        for _ in range(30):
            assert c.post(DIAL_PATH, json=DIAL_BODY).status_code == 200
        assert c.post(DIAL_PATH, json=DIAL_BODY).status_code == 429
        # Use an unknown outlet for the remaining requests to avoid running 59 simulations.
        for _ in range(59):
            assert c.get("/api/router/side-by-side?outlet_id=unknown").status_code == 404
        assert c.get("/api/router/side-by-side").status_code == 429
        assert c.get("/api/router/side-by-side", headers={"cf-connecting-ip": "other"}).status_code == 200


def test_failed_mutation_triggers_idle_reset(monkeypatch, tmp_path):
    _public_env(monkeypatch, tmp_path)
    from mycelium.demo import story

    monkeypatch.setattr(story, "run_story", _fast_story)

    async def scenario():
        advance, waiting = _fake_idle(monkeypatch)
        app = create_app()
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
                await waiting()
                before = (await c.get("/api/events")).json()
                r = await c.post("/api/tasks", json={"kind": "prep.forecast",
                                 "payload": {"outlet_id": "hyd-banjara", "day": "bad"}})
                assert r.status_code == 422
                assert len((await c.get("/api/events")).json()) > len(before)
                await advance(10)
                await waiting()
                assert len((await c.get("/api/events")).json()) == len(before)

    asyncio.run(scenario())


def test_shutdown_waits_for_idle_worker_and_cleans_files(monkeypatch, tmp_path):
    _public_env(monkeypatch, tmp_path)
    from mycelium.demo import story
    started, release = threading.Event(), threading.Event()
    builds = []

    async def paused_story(org):
        builds.append(org.db.path)
        started.set()
        assert release.wait(10)
        return await _fast_story(org)

    monkeypatch.setattr(story, "run_story", paused_story)

    async def scenario():
        advance, waiting = _fake_idle(monkeypatch)
        app = create_app()
        lifespan = app.router.lifespan_context(app)
        await lifespan.__aenter__()
        shutdown = None
        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
                await waiting()
                assert (await c.post(DIAL_PATH, json=DIAL_BODY)).status_code == 200
                await advance(10)
                assert await asyncio.to_thread(started.wait, 10)
            shutdown = asyncio.create_task(lifespan.__aexit__(None, None, None))
            await asyncio.sleep(0)
            await asyncio.sleep(0)
            assert not shutdown.done()
        finally:
            release.set()
            if shutdown is None:
                await lifespan.__aexit__(None, None, None)
            else:
                await asyncio.wait_for(shutdown, 10)
        assert not Path(builds[0]).exists()
        assert not list(tmp_path.glob("m.db.rebuild-*"))

    asyncio.run(scenario())
