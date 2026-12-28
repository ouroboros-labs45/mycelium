"""Tests for the Vercel serverless entrypoint and runtime adaptations (lazy seed, ephemeral SQLite, /tmp only)."""

from __future__ import annotations

import asyncio
import importlib
import os
import shutil
import stat
from pathlib import Path

from fastapi.testclient import TestClient


def _chmod_tree(root: Path, writable: bool) -> None:
    for p in sorted(root.rglob("*"), reverse=True):
        mode = p.stat().st_mode
        if writable:
            p.chmod(mode | stat.S_IWUSR)
        else:
            p.chmod(mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))
    mode = root.stat().st_mode
    root.chmod((mode | stat.S_IWUSR) if writable else (mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH)))


def test_vercel_entrypoint_readonly_and_walkthrough(tmp_path, monkeypatch):
    """Run api/index.py with code/data read-only and only a /tmp-like scratch dir writable."""
    repo_root = Path(__file__).resolve().parents[2]
    ro_data = tmp_path / "ro_data"
    shutil.copytree(repo_root / "backend" / "data", ro_data)
    _chmod_tree(ro_data, writable=False)

    scratch = tmp_path / "tmp_writable"
    monkeypatch.setenv("MYCELIUM_PUBLIC", "1")
    monkeypatch.setenv("MYCELIUM_LLM", "cached")
    monkeypatch.setenv("MYCELIUM_BUSINESSES", "biryani,umrah")
    monkeypatch.setenv("MYCELIUM_DB", str(scratch / "site3.db"))
    monkeypatch.setenv("MYCELIUM_LLM_CACHE", str(scratch / "llm_cache.json"))
    monkeypatch.setenv("MYCELIUM_LLM_SEED", str(ro_data / "llm_cache.seed.json"))
    monkeypatch.setenv("MYCELIUM_DRIVER_CACHE", str(ro_data / "drivers"))
    monkeypatch.setenv("MYCELIUM_EPHEMERAL_SQLITE", "1")
    monkeypatch.setenv("MYCELIUM_LAZY_STORY", "1")
    monkeypatch.setenv("MYCELIUM_AUTO_STORY", "0")
    monkeypatch.setenv("MYCELIUM_IDLE_RESET_S", "0")

    try:
        import mycelium.api.public as pub
        monkeypatch.setattr(pub, "SEED_CACHE", ro_data / "llm_cache.seed.json")
        import mycelium.llm.chain as chain
        monkeypatch.setattr(chain, "DEFAULT_CACHE", scratch / "llm_cache.json")

        import sys
        if str(repo_root) not in sys.path:
            sys.path.insert(0, str(repo_root))
        mod = importlib.import_module("api.index")
        mod = importlib.reload(mod)

        # Verify no detached background tasks are spawned by lifespan
        with TestClient(mod.app) as client:
            r = client.get("/api/llm/status")
            assert r.status_code == 200
            assert r.json()["mode"] == "cached"
            assert r.json()["backends"] == []

            # Businesses list returns immediately
            r = client.get("/api/businesses")
            assert r.status_code == 200
            ids = [b["id"] for b in r.json()["businesses"]]
            assert ids == ["biryani", "umrah"]

            # Biryani lazy seed on first hit
            r = client.get("/api/b/biryani/decisions?slim=1")
            assert r.status_code == 200
            decs = r.json()
            assert len(decs) > 5

            # Approve one pending decision and reject another with a reason
            pending = [d for d in decs if d["approval_status"] == "pending"]
            assert len(pending) >= 2
            r = client.post(f"/api/b/biryani/decisions/{pending[0]['id']}/approve")
            assert r.status_code == 200
            assert r.json()["approval_status"] in ("approved", "executed")

            r = client.post(f"/api/b/biryani/decisions/{pending[1]['id']}/reject", json={"reason": "Rate too high"})
            assert r.status_code == 200
            assert r.json()["approval_status"] == "rejected"

            # Details views: shared notes, forecast, council, evolution, scoreboard
            for path in ("/api/memory-reads", "/api/forecast", "/api/council", "/api/evolution", "/api/referee/scoreboard"):
                res = client.get(path)
                assert res.status_code == 200, f"{path} failed: {res.status_code} {res.text}"

            # Company switch to Umrah (lazy seed on first hit)
            r = client.get("/api/b/umrah/decisions?slim=1")
            assert r.status_code == 200
            assert len(r.json()) > 3

            # Sandbox: Run a week + Hotels split + Undo (DELETE)
            st = client.post("/api/sandbox/umrah/start").json()
            assert st["status"] == "ok"
            sid = st["session"]["id"]
            for _ in range(16):
                o = client.get(f"/api/sandbox/{sid}/offer").json()
                if not o.get("offer"):
                    break
                a = client.post(
                    f"/api/sandbox/{sid}/answer",
                    json={"offer_id": o["offer"]["offer_id"], "decision": "reject", "reason": "Too low"},
                ).json()
                if a.get("rule", {}).get("state") == "can_split":
                    break
            end = client.post(f"/api/sandbox/{sid}/end-week").json()
            assert end["changed"] is True
            assert len(end.get("new_helpers", [])) == 2
            assert client.delete(f"/api/sandbox/{sid}").status_code == 200

            # Bring-your-company onboarding works in read-only Vercel mode (/tmp only)
            ob = client.post("/api/custom/create", json={
                "company_name": "Vercel Test Bistro",
                "business_kind": "restaurant",
                "cities": ["Mumbai"],
                "regions": ["IN"],
                "helpers": ["credit", "buying"],
                "document_text": "invoice, Marine Traders, 35000, 2026-11-12",
            })
            assert ob.status_code == 200, ob.text
            cid = ob.json()["id"]
            assert client.get(f"/api/c/{cid}/org").status_code == 200
            assert client.get(f"/api/c/{cid}/decisions").status_code == 200
            assert client.delete(f"/api/custom/{cid}").status_code == 200

            # OpenAPI docs disabled in public mode
            assert client.get("/docs").status_code == 404
            assert client.get("/openapi.json").status_code == 404
    finally:
        _chmod_tree(ro_data, writable=True)


def test_vercel_app_works_without_lifespan(tmp_path, monkeypatch):
    """If the ASGI host skips lifespan.startup, _VercelASGI still initializes cleanly."""
    repo_root = Path(__file__).resolve().parents[2]
    scratch = tmp_path / "nolife"
    monkeypatch.setenv("MYCELIUM_PUBLIC", "1")
    monkeypatch.setenv("MYCELIUM_LLM", "cached")
    monkeypatch.setenv("MYCELIUM_BUSINESSES", "biryani,umrah")
    monkeypatch.setenv("MYCELIUM_DB", str(scratch / "site3.db"))
    monkeypatch.setenv("MYCELIUM_LLM_CACHE", str(scratch / "llm_cache.json"))
    monkeypatch.setenv("MYCELIUM_EPHEMERAL_SQLITE", "1")
    monkeypatch.setenv("MYCELIUM_LAZY_STORY", "1")
    monkeypatch.setenv("MYCELIUM_AUTO_STORY", "0")
    monkeypatch.setenv("MYCELIUM_IDLE_RESET_S", "0")

    import sys
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    import api.index as idx
    idx = importlib.reload(idx)

    # Call without TestClient context manager (so lifespan is NOT entered)
    client = TestClient(idx.app)
    r = client.get("/api/businesses")
    assert r.status_code == 200
    assert [b["id"] for b in r.json()["businesses"]] == ["biryani", "umrah"]
    asyncio.run(idx._multi.shutdown())
