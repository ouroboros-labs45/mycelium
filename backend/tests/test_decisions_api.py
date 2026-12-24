"""GET /api/decisions must not silently cap at the ledger's default of 100; the seed LLM cache path is configurable."""

from __future__ import annotations

import importlib

from fastapi.testclient import TestClient

from mycelium.api import public
from mycelium.api.app import create_app


def test_decisions_returns_more_than_100_and_filters_rejected(tmp_path, monkeypatch):
    monkeypatch.setenv("MYCELIUM_LLM", "stub")
    with TestClient(create_app(str(tmp_path / "d.db"))) as c:
        assert c.post("/api/demo/story").status_code == 200
        everything = c.get("/api/decisions", params={"limit": 1000}).json()
        assert len(everything) > 100
        created = [r["created_at"] for r in everything]
        assert created == sorted(created, reverse=True)
        rejected = c.get("/api/decisions", params={"status": "rejected"}).json()
        assert rejected and all(r["approval_status"] == "rejected" for r in rejected)
        assert len(rejected) == sum(r["approval_status"] == "rejected" for r in everything)
        assert len(c.get("/api/decisions", params={"limit": 5}).json()) == 5
        assert c.get("/api/decisions", params={"status": "nope"}).status_code == 422


def test_seed_cache_path_from_env(tmp_path, monkeypatch):
    seed = tmp_path / "seed.json"
    seed.write_text('{"k": "v"}')
    monkeypatch.setenv("MYCELIUM_LLM_SEED", str(seed))
    try:
        assert importlib.reload(public).SEED_CACHE == seed
    finally:
        monkeypatch.delenv("MYCELIUM_LLM_SEED")
        importlib.reload(public)
    assert public.SEED_CACHE.name == "llm_cache.seed.json" and public.SEED_CACHE.exists()
