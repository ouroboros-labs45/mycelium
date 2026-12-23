"""Public-demo hardening (judge link). Off unless MYCELIUM_PUBLIC=1; MYCELIUM_AUTO_STORY=1 seeds an empty DB on boot.

- LLM spend guard: in public mode the LLM runs only from the shipped cache (or the stub), never a live backend.
- Rate limits: per-client budget on every mutating request, plus a global cooldown on the heavy demo actions.
- Reset: POST /api/demo/reset rebuilds a fresh organism and re-runs the story, so a visitor's clicks never stick.
"""

from __future__ import annotations

import os
import shutil
import time
from collections import defaultdict, deque
from pathlib import Path

from fastapi import Request
from fastapi.responses import JSONResponse

SEED_CACHE = Path(__file__).resolve().parents[2] / "data" / "llm_cache.seed.json"
SAFE_LLM_MODES = {"cached", "stub"}
HEAVY_PATHS = {"/api/demo/story", "/api/demo/reset", "/api/demo/seed-week", "/api/demo/calibrate"}
COSTLY_GETS = {"/api/referee/backtest"}  # reads that burn CPU: counted against the per-visitor budget
MAX_BODY_BYTES = 64 * 1024
MAX_TEXT_CHARS = 500  # free-text fields (reasons) are stored and quoted back to later visitors
MAX_TRACKED_CLIENTS = 5000


def flag(name: str, env=None) -> bool:
    return (env if env is not None else os.environ).get(name, "").strip().lower() in {"1", "true", "yes", "on"}


def public_mode(env=None) -> bool:
    return flag("MYCELIUM_PUBLIC", env)


def guard_llm_mode(env=None) -> str | None:
    """In public mode, downgrade any live LLM mode to 'cached'. Returns the overridden mode, if any."""
    env = env if env is not None else os.environ
    if public_mode(env) and env.get("MYCELIUM_LLM", "stub") not in SAFE_LLM_MODES:
        old = env.get("MYCELIUM_LLM")
        env["MYCELIUM_LLM"] = "cached"
        return old
    return None


def seed_llm_cache(cache_path: str | Path | None = None, seed: Path = SEED_CACHE) -> bool:
    """Copy the shipped cache of real LLM outputs to the writable cache path on first boot. True if copied."""
    from ..llm.chain import DEFAULT_CACHE
    target = Path(cache_path or os.environ.get("MYCELIUM_LLM_CACHE") or DEFAULT_CACHE)
    if target.exists() or not seed.is_file():
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(seed, target)
    return True


def client_ip(request: Request) -> str:
    for h in ("cf-connecting-ip", "fly-client-ip"):  # set by Cloudflare Tunnel / Fly's proxy
        if request.headers.get(h):
            return request.headers[h].strip()
    xff = request.headers.get("x-forwarded-for")
    if xff:
        return xff.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


class RateLimiter:
    """Sliding-window limits. Clock is injectable for tests."""

    def __init__(self, per_client: int = 30, window_s: float = 60.0, heavy_cooldown_s: float = 120.0, clock=time.monotonic):
        self.per_client, self.window_s, self.heavy_cooldown_s, self.clock = per_client, window_s, heavy_cooldown_s, clock
        self.hits: dict[str, deque] = defaultdict(deque)
        self.last_heavy: float | None = None

    def check(self, ip: str, path: str) -> tuple[bool, str, float]:
        now = self.clock()
        if len(self.hits) > MAX_TRACKED_CLIENTS:  # forget visitors whose window has passed
            for k in [k for k, v in self.hits.items() if not v or now - v[-1] > self.window_s]:
                del self.hits[k]
        q = self.hits[ip]
        while q and now - q[0] > self.window_s:
            q.popleft()
        if len(q) >= self.per_client:
            return False, f"rate limit: {self.per_client} changes per {self.window_s:.0f}s per visitor", self.window_s - (now - q[0])
        if path in HEAVY_PATHS and self.last_heavy is not None and now - self.last_heavy < self.heavy_cooldown_s:
            wait = self.heavy_cooldown_s - (now - self.last_heavy)
            return False, f"demo actions are shared by all visitors; try again in {wait:.0f}s", wait
        q.append(now)
        if path in HEAVY_PATHS:
            self.last_heavy = now
        return True, "", 0.0


def install_rate_limits(app, limiter: RateLimiter, on_change=None) -> None:
    """on_change(path) is called after a visitor's mutating request succeeds (used by the idle auto-reset)."""
    @app.middleware("http")
    async def _limit(request: Request, call_next):
        path = request.url.path
        mutating = request.method in {"POST", "PUT", "PATCH", "DELETE"} and path.startswith("/api/")
        if mutating:
            if request.headers.get("transfer-encoding", "").lower() == "chunked":
                return JSONResponse({"error": "length_required", "detail": "send a Content-Length", "path": path}, status_code=411)
            try:
                size = int(request.headers.get("content-length") or 0)
            except ValueError:
                size = MAX_BODY_BYTES + 1
            if size > MAX_BODY_BYTES:
                return JSONResponse({"error": "too_large", "detail": f"request body over {MAX_BODY_BYTES} bytes", "path": path}, status_code=413)
        if mutating or path in COSTLY_GETS:
            ok, why, retry = limiter.check(client_ip(request), path)
            if not ok:
                return JSONResponse({"error": "rate_limited", "detail": why, "path": request.url.path},
                                    status_code=429, headers={"Retry-After": str(max(1, int(retry)))})
        response = await call_next(request)
        if mutating and on_change is not None and response.status_code < 400:
            on_change(path)
        return response


def wipe_db(path: Path) -> None:
    for suffix in ("", "-wal", "-shm"):
        p = Path(str(path) + suffix)
        if p.exists():
            p.unlink()
