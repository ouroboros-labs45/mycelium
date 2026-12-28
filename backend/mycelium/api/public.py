"""Public-demo hardening (judge link). Off unless MYCELIUM_PUBLIC=1; MYCELIUM_AUTO_STORY=1 seeds an empty DB on boot.

- LLM spend guard: in public mode the LLM runs only from the shipped cache (or the stub), never a live backend.
- Rate limits: per-client budget on every mutating request, plus a global cooldown on the heavy demo actions.
- Reset: POST /api/demo/reset rebuilds a fresh organism and re-runs the story, so a visitor's clicks never stick.
"""

from __future__ import annotations

import asyncio
import logging
import os
import re
import shutil
import time
from collections import defaultdict, deque
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4

import anyio

from fastapi import Request
from fastapi.responses import JSONResponse

if TYPE_CHECKING:
    from ..runtime import Organism

# Source checkout: backend/data/. Installed package (Docker): set MYCELIUM_LLM_SEED (the Dockerfile does).
SEED_CACHE = Path(os.environ.get("MYCELIUM_LLM_SEED")
                  or Path(__file__).resolve().parents[2] / "data" / "llm_cache.seed.json")
SAFE_LLM_MODES = {"cached", "stub"}
HEAVY_PATHS = {"/api/demo/story", "/api/demo/reset", "/api/demo/seed-week", "/api/demo/calibrate"}
COSTLY_GETS = {"/api/router/side-by-side"}
RETIRE_DELAY_S = 30.0
MAX_BODY_BYTES = 64 * 1024
MAX_TEXT_CHARS = 500  # free-text fields (reasons) are stored and quoted back to later visitors
MAX_TRACKED_CLIENTS = 5000


_APP = re.compile(r"([-_]?)(zomato|swiggy)", re.I)


def _swap(m: re.Match) -> str:
    z = m.group(2).lower() == "zomato"
    return m.group(1) + (("appA" if z else "appB") if m.group(1) else ("Delivery app A" if z else "Delivery app B"))


def scrub_names(text: str) -> str:
    """No delivery-app brand names in anything a visitor can read or download (same wording the UI uses)."""
    low = text.lower()
    if "zomato" not in low and "swiggy" not in low:   # most answers have none: skip the regex
        return text
    return _APP.sub(_swap, text)


class ScrubNames:
    """Public-mode ASGI middleware: rewrites the brand names in JSON / text / markdown answers (exports included)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        held: list = []
        scrub = False

        async def out(message):
            nonlocal scrub
            if message["type"] == "http.response.start":
                ctype = next((v for k, v in message["headers"] if k.lower() == b"content-type"), b"").decode("latin-1").lower()
                packed = any(k.lower() == b"content-encoding" for k, _ in message["headers"])   # ready-made answers are scrubbed already
                scrub = (ctype.startswith("application/json") or ctype.startswith("text/")) and not packed
                if scrub:
                    held.append(message)
                    return
            elif scrub and message["type"] == "http.response.body":
                body = message.get("body", b"")
                if message.get("more_body"):
                    held.append(message)
                    return
                parts = [m.get("body", b"") for m in held[1:]] + [body]
                text = scrub_names(b"".join(parts).decode("utf-8", "replace")).encode("utf-8")
                start = dict(held[0])
                start["headers"] = [(k, v) for k, v in start["headers"] if k.lower() != b"content-length"] + [(b"content-length", str(len(text)).encode())]
                await send(start)
                await send({"type": "http.response.body", "body": text})
                return
            await send(message)

        await self.app(scope, receive, out)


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

    def __init__(self, per_client: int = 30, window_s: float = 60.0, heavy_cooldown_s: float = 120.0,
                 clock=time.monotonic, costly_per_client: int = 60):
        self.per_client, self.window_s, self.heavy_cooldown_s, self.clock = per_client, window_s, heavy_cooldown_s, clock
        self.costly_per_client = costly_per_client
        self.hits: dict[str, deque] = defaultdict(deque)
        self.costly_hits: dict[str, deque] = defaultdict(deque)
        self.last_heavy: float | None = None
        self.heavy_started: float | None = None

    def check(self, ip: str, path: str, *, costly: bool | None = None) -> tuple[bool, str, float]:
        now = self.clock()
        costly = path in COSTLY_GETS if costly is None else costly
        hits = self.costly_hits if costly else self.hits
        limit = self.costly_per_client if costly else self.per_client
        if len(hits) > MAX_TRACKED_CLIENTS:
            for k in [k for k, v in hits.items() if not v or now - v[-1] > self.window_s]:
                del hits[k]
        q = hits[ip]
        while q and now - q[0] > self.window_s:
            q.popleft()
        if len(q) >= limit:
            action = "router previews" if costly else "changes"
            return False, f"rate limit: {limit} {action} per {self.window_s:.0f}s per visitor", self.window_s - (now - q[0])
        if path in HEAVY_PATHS:
            wait = self.heavy_cooldown_s - (now - self.last_heavy) if self.last_heavy is not None else 0.0
            if self.heavy_started is not None or wait > 0:
                wait = max(1.0, wait)
                return False, f"demo actions are shared by all visitors; try again in {wait:.0f}s", wait
            self.heavy_started = now
        q.append(now)
        return True, "", 0.0

    def finish(self, path: str, status: int) -> None:
        if path in HEAVY_PATHS:
            if not 400 <= status < 500:
                self.last_heavy = self.heavy_started
            self.heavy_started = None


class PublicRateLimits:
    def __init__(self, app, limiter: RateLimiter, request_scope):
        self.app, self.limiter, self.request_scope = app, limiter, request_scope

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request = Request(scope)
        path = request.url.path
        is_restore = request.method == "POST" and path.startswith("/api/custom/") and path.endswith("/restore")
        mutating = request.method in {"POST", "PUT", "PATCH", "DELETE"} and path.startswith("/api/") and not is_restore
        costly = request.method == "GET" and path in COSTLY_GETS
        if mutating:
            if request.headers.get("transfer-encoding", "").lower() == "chunked":
                response = JSONResponse({"error": "length_required", "detail": "send a Content-Length", "path": path}, status_code=411)
                await response(scope, receive, send)
                return
            try:
                size = int(request.headers.get("content-length") or 0)
            except ValueError:
                size = MAX_BODY_BYTES + 1
            if size > MAX_BODY_BYTES:
                response = JSONResponse({"error": "too_large", "detail": f"request body over {MAX_BODY_BYTES} bytes", "path": path}, status_code=413)
                await response(scope, receive, send)
                return
        if mutating or costly:
            ok, why, retry = self.limiter.check(client_ip(request), path, costly=costly)
            if not ok:
                response = JSONResponse({"error": "rate_limited", "detail": why, "path": path},
                                        status_code=429, headers={"Retry-After": str(max(1, int(retry)))})
                await response(scope, receive, send)
                return
        status = 500

        async def track_status(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            with self.request_scope((mutating or costly) and path != "/api/demo/reset"):
                await self.app(scope, receive, track_status)
        finally:
            if mutating or costly:
                self.limiter.finish(path, status)


def wipe_db(path: Path) -> None:
    for suffix in ("", "-wal", "-shm"):
        Path(str(path) + suffix).unlink(missing_ok=True)


@dataclass
class Generation:
    path: Path
    org: Organism
    users: int = 0
    unused: asyncio.Event = field(default_factory=asyncio.Event)


class DemoDatabases:
    """A request pins its database generation until the response finishes."""

    def __init__(self, main: Path, state: dict):
        self.main = main.absolute()
        self.pointer = self.main.with_name(self.main.name + ".current")
        self.state = state
        self.pinned = ContextVar("demo_generation", default=None)
        self.retired: dict[Path, tuple[Generation, asyncio.Task]] = {}
        self.log = logging.getLogger("mycelium.api")

    def selected_path(self) -> Path:
        try:
            path = (self.main.parent / self.pointer.read_text().rstrip("\r\n")).resolve()
            if path.parent == self.main.parent.resolve() and path.is_file():
                return path
        except (OSError, ValueError, RuntimeError):
            pass
        return self.main

    def start(self, open_org) -> None:
        path = self.selected_path()
        self.current = Generation(path, open_org(path))
        self.state["org"] = self.current.org
        pattern = re.compile(re.escape(self.main.name) + r"\.rebuild-[0-9a-f]{32}(?:-wal|-shm)?")
        for file in self.main.parent.iterdir():
            if pattern.fullmatch(file.name):
                base = file.with_name(file.name.removesuffix("-wal").removesuffix("-shm"))
                self.remove(base)

    def remove(self, path: Path) -> None:
        try:
            protected = {self.current.path, self.selected_path()}
            protected_files = {Path(str(p) + suffix).resolve() for p in protected for suffix in ("", "-wal", "-shm")}
            if any(Path(str(path) + suffix).resolve() in protected_files for suffix in ("", "-wal", "-shm")):
                return
            wipe_db(path)
        except (OSError, RuntimeError):
            self.log.exception("could not remove retired demo database %s", path)

    def publish(self, path: Path) -> None:
        temp = self.pointer.with_name(self.pointer.name + "." + uuid4().hex)
        try:
            temp.write_text(path.name + "\n")
            os.replace(temp, self.pointer)
        except BaseException:
            temp.unlink(missing_ok=True)
            raise

    @contextmanager
    def request(self):
        generation = self.current
        generation.users += 1
        generation.unused.clear()
        token = self.pinned.set(generation)
        try:
            yield generation.org
        finally:
            self.pinned.reset(token)
            generation.users -= 1
            if not generation.users:
                generation.unused.set()

    def org(self):
        generation = self.pinned.get() or self.current
        return generation.org

    async def retire(self, generation: Generation) -> None:
        if not flag("MYCELIUM_LAZY_STORY"):
            await asyncio.sleep(RETIRE_DELAY_S)
        if generation.users:
            await generation.unused.wait()
        generation.org.close()
        self.remove(generation.path)
        self.retired.pop(generation.path, None)

    async def rebuild(self, build, open_org, should_swap) -> list | None:
        path = self.main.with_name(self.main.name + ".rebuild-" + uuid4().hex)
        candidate = None
        worker = asyncio.create_task(asyncio.to_thread(build, path))
        try:
            try:
                steps = await asyncio.shield(worker)
            except asyncio.CancelledError:
                # Cancelling the await cannot stop a running thread. Keep the story lock until it exits.
                with anyio.CancelScope(shield=True):
                    while not worker.done():
                        try:
                            await asyncio.shield(worker)
                        except asyncio.CancelledError:
                            continue
                        except Exception:
                            break
                if not worker.cancelled():
                    worker.exception()
                raise
            if not should_swap():
                return None
            candidate = open_org(path)
            replacement = Generation(path, candidate)
            old = self.current
            self.publish(path)
            self.current = replacement
            self.state["org"] = candidate
            candidate = None
            self.retired[old.path] = (old, asyncio.create_task(self.retire(old)))
            return steps
        finally:
            try:
                if candidate is not None:
                    candidate.close()
            finally:
                self.remove(path)

    async def close(self) -> None:
        tasks = [task for _, task in self.retired.values()]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        for generation, _ in self.retired.values():
            generation.org.close()
            self.remove(generation.path)
        self.retired.clear()
        self.current.org.close()
