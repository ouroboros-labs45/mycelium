import json
import subprocess
import urllib.error

import pytest

from mycelium.llm import LLMResult, complete
from mycelium.llm.chain import (AgyBackend, BackendError, ChainLLM, DiskCache, GeminiBackend, build_from_env,
                                cache_key)

KEY = "AIza-SECRET-KEY-123"


class Proc:
    def __init__(self, out="", code=0):
        self.stdout, self.returncode = out, code


def fake_run(out="Salaam, biryani boss!", code=0, exc=None, calls=None):
    def run(cmd, **kw):
        if calls is not None:
            calls.append((cmd, kw))
        if exc:
            raise exc
        return Proc(out, code)
    return run


class Resp:
    def __init__(self, text):
        self._b = json.dumps({"candidates": [{"content": {"parts": [{"text": text}]}}]}).encode()

    def read(self):
        return self._b

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def http_err(code):
    return urllib.error.HTTPError("u", code, "x", {}, None)


def gem(seq, sleeps=None, **kw):
    it = iter(seq)

    def urlopen(req, timeout=None):
        v = next(it)
        if isinstance(v, Exception):
            raise v
        return Resp(v)
    return GeminiBackend(api_key=KEY, urlopen=urlopen, sleep=(sleeps.append if sleeps is not None else lambda s: None), **kw)


class Ctx:
    class cell:
        model = "claude-haiku-5-5"

    def __init__(self):
        self.costs = []

    def record_cost(self, **kw):
        self.costs.append(kw)


def test_agy_ok_command_and_cwd():
    calls = []
    b = AgyBackend(model=None, run=fake_run(" hi there \n", calls=calls))
    assert b.complete("p") == "hi there"
    cmd, kw = calls[0]
    assert cmd[:2] == ["agy", "-p"] and "--mode" in cmd and "plan" in cmd and "--model" not in cmd
    assert kw["timeout"] == 60 and kw["cwd"] != "." and "backend" not in kw["cwd"]


def test_agy_model_env(monkeypatch):
    monkeypatch.setenv("MYCELIUM_AGY_MODEL", "m1")
    calls = []
    b = AgyBackend(run=fake_run(calls=calls))
    b.complete("p")
    assert b.label == "agy:m1" and calls[0][0][-2:] == ["--model", "m1"]


@pytest.mark.parametrize("kw", [dict(out=""), dict(out="Error: not logged in"), dict(out="x", code=1),
                                dict(exc=subprocess.TimeoutExpired("agy", 60))])
def test_agy_rejects_bad(kw):
    with pytest.raises(BackendError):
        AgyBackend(run=fake_run(**kw)).complete("p")


def test_gemini_ok_and_backoff_without_real_sleep():
    sleeps = []
    b = gem([http_err(429), http_err(503), "gemini says hi"], sleeps)
    assert b.complete("p") == "gemini says hi"
    assert sleeps == [1, 2]


def test_gemini_gives_up_after_3():
    sleeps = []
    with pytest.raises(BackendError) as e:
        gem([http_err(500)] * 3, sleeps).complete("p")
    assert KEY not in str(e.value) and len(sleeps) == 2


def test_gemini_400_no_retry():
    sleeps = []
    with pytest.raises(BackendError):
        gem([http_err(400), "never"], sleeps).complete("p")
    assert sleeps == []


def test_gemini_client_side_rate_limit():
    sleeps, now = [], [0.0]
    b = gem(["a"] * 3, sleeps, max_per_min=2, clock=lambda: now[0])
    for _ in range(3):
        b.complete("p")
    assert sleeps and sleeps[0] == 60  # third call had to wait out the window


def test_gemini_unavailable_without_key():
    assert not GeminiBackend(api_key="").available()


class Fail:
    name, label = "fail", "fail:x"

    def available(self):
        return True

    def complete(self, prompt, **kw):
        raise BackendError("nope")


class Ok:
    name, label = "ok", "ok:m"

    def available(self):
        return True

    def __init__(self):
        self.n = 0

    def complete(self, prompt, **kw):
        self.n += 1
        return "real text"


def test_chain_fallthrough_order_and_cache(tmp_path):
    ok = Ok()
    c = ChainLLM([Fail(), ok], cache=DiskCache(tmp_path / "c.json"))
    r = c.complete(purpose="p", prompt="hello", fallback="fb")
    assert (r.text, r.model, r.stub, r.cost_usd) == ("real text", "ok:m", False, 0.0)
    r2 = c.complete(purpose="p", prompt="hello", fallback="fb")
    assert r2.model == "cache:ok:m" and r2.cost_usd == 0.0 and r2.tokens_in > 0 and ok.n == 1
    # survives a restart
    c2 = ChainLLM([Fail()], cache=DiskCache(tmp_path / "c.json"))
    assert c2.complete(purpose="p", prompt="hello").model == "cache:ok:m"
    assert c.status()["cache_size"] == 1 and c.status()["last_backend"] == "cache:ok:m"


def test_chain_all_fail_uses_stub_fallback_and_does_not_cache(tmp_path):
    cache = DiskCache(tmp_path / "c.json")
    c = ChainLLM([Fail(), Fail()], cache=cache)
    r = c.complete(purpose="p", prompt="x", fallback="template text")
    assert r.text == "template text" and r.model.startswith("stub:") and r.stub and r.cost_usd > 0  # estimated, labelled
    assert len(cache) == 0


def test_chain_timeout_falls_back(tmp_path):
    agy = AgyBackend(run=fake_run(exc=subprocess.TimeoutExpired("agy", 60)))
    r = ChainLLM([agy], cache=None).complete(purpose="p", prompt="x", fallback="fb")
    assert r.text == "fb" and r.stub


def test_budget_exhausted_skips_to_stub():
    t = [0.0]

    def clock():
        t[0] += 50
        return t[0]
    ok = Ok()
    r = ChainLLM([Fail(), ok], clock=clock).complete(purpose="p", prompt="x", fallback="fb")
    assert r.stub and ok.n == 0


def test_prompt_capped():
    seen = []

    class Spy(Ok):
        def complete(self, prompt, **kw):
            seen.append(len(prompt))
            return "t"
    ChainLLM([Spy()]).complete(purpose="p", prompt="a" * 100000)
    assert seen == [6000]


def test_cache_key_is_backend_agnostic():
    assert cache_key("m", "p", "x") == cache_key("m", "p", "x") != cache_key("m2", "p", "x")


def test_complete_books_cost_with_backend_label(monkeypatch, tmp_path):
    from mycelium import llm
    old = llm.get_client()
    try:
        llm.set_client(ChainLLM([Ok()], cache=DiskCache(tmp_path / "c.json")))
        ctx = Ctx()
        complete(ctx, purpose="story", prompt="hi", fallback="fb")
        complete(ctx, purpose="story", prompt="hi", fallback="fb")
        assert [c["model"] for c in ctx.costs] == ["ok:m", "cache:ok:m"]
        assert all(c["cost_usd"] == 0.0 and c["tokens_in"] > 0 for c in ctx.costs)
    finally:
        llm.set_client(old)


def test_key_never_in_records_or_logs(caplog, tmp_path):
    caplog.set_level("DEBUG")
    cache = DiskCache(tmp_path / "c.json")
    c = ChainLLM([gem([http_err(500)] * 3), gem(["fine"])], cache=cache)
    r = c.complete(purpose="p", prompt="x", fallback="fb")
    assert KEY not in repr(r) and KEY not in caplog.text
    assert KEY not in (tmp_path / "c.json").read_text() and KEY not in json.dumps(c.status())


def test_build_from_env_selection(monkeypatch, tmp_path):
    import mycelium.llm.chain as ch
    monkeypatch.setattr(ch.shutil, "which", lambda b: "/bin/agy")
    names = lambda env: [b.name for b in build_from_env(env, cache_path=tmp_path / "c.json").backends]
    assert names({"MYCELIUM_LLM": "stub"}) == []
    assert names({}) == ["agy"]
    assert names({"GEMINI_API_KEY": "k"}) == ["agy", "gemini"]
    assert names({"MYCELIUM_LLM": "gemini"}) == ["gemini"]
    monkeypatch.setattr(ch.shutil, "which", lambda b: None)
    assert names({}) == []


def test_status_endpoint(tmp_path):
    from fastapi.testclient import TestClient
    from mycelium.api.app import create_app
    with TestClient(create_app(tmp_path / "m.db")) as c:
        s = c.get("/api/llm/status").json()
    assert s["mode"] == "stub" and s["backends"] == [] and s["last_backend"] is None


def test_agy_rejects_plan_chatter_and_prefixes_prompt():
    calls = []
    with pytest.raises(BackendError):
        AgyBackend(run=fake_run("I've written the plan in implementation_plan.md. Approve the plan?")).complete("p")
    AgyBackend(run=fake_run(calls=calls)).complete("write hi")
    assert calls[0][0][2].endswith("write hi") and "ONLY" in calls[0][0][2]


def test_cached_mode_replays_hits_and_never_calls_a_backend(tmp_path):
    from mycelium.llm.chain import cache_key, DEFAULT_MODEL
    path = tmp_path / "c.json"
    DiskCache(path).put(cache_key(DEFAULT_MODEL, "p", "hello"), {"text": "real agy text", "backend": "agy:default"})
    llm = build_from_env({"MYCELIUM_LLM": "cached"}, cache_path=path)
    assert llm.backends == [] and llm.mode == "cached"
    hit = llm.complete(purpose="p", prompt="hello")
    assert hit.text == "real agy text" and hit.model == "cache:agy:default"
    miss = llm.complete(purpose="p", prompt="other", fallback="fb")
    assert miss.stub
