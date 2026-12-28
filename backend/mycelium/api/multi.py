"""Several businesses in one process, each a complete, separate glass-box app.

``create_multi_app(["biryani", "umrah"])`` builds one ``create_app`` per business and puts a thin router in front:

- ``/api/b/<id>/...``        -> that business's own app, path rewritten to ``/api/...`` (everything the single-seed API has)
- ``/api/businesses``        -> the list (plain names, helpers, headline numbers) for the business switcher
- ``/api/businesses/<id>/shape-story`` and ``/front``  -> the plain-language team history and the front-page bundle
- anything else              -> the default business, so every existing single-seed URL keeps working

Isolation is structural, not a filter: each business has its own SQLite file, Organism, hivemind (and so its own
residency partitions), decision ledger, event log, kv, referee and cost meter. The routes of one app never see the
other's objects. Only two things are process-wide, and neither holds business data: the LLM backend chain and its
disk cache (keyed by a hash of the prompt), and the read-only plan/runtime registries.
"""

from __future__ import annotations

import asyncio
import os
import re
from contextlib import AsyncExitStack
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse

from .. import shape
from ..seed import DEFAULT_SEED, seed_names
from . import public as public_api
from .app import DEFAULT_DB, create_app
from .custom import CUSTOM_API_PATH, create_custom_app

BUSINESS_FOR_SANDBOX = "umrah"
BUSINESS_PATH = re.compile(r"^/api/b/([A-Za-z0-9_-]+)(/.*)?$")


def db_paths(business_ids: list[str], default: str, base: str | Path | None = None) -> dict[str, Path]:
    """The default business keeps the single-seed database path; every other one gets ``<stem>-<id>.db`` beside it."""
    base = Path(base or os.environ.get("MYCELIUM_DB", DEFAULT_DB))
    return {b: base if b == default else base.with_name(f"{base.stem}-{b}{base.suffix or '.db'}") for b in business_ids}


class MultiBusiness:
    """ASGI app: routes a request to the one business app that owns it."""

    def __init__(self, business_ids: list[str], default: str | None = None, base_db: str | Path | None = None):
        ids = list(dict.fromkeys(business_ids))
        for b in ids:
            if b not in seed_names():
                raise ValueError(f"unknown business {b!r}; choose from {sorted(seed_names())}")
        if not ids:
            raise ValueError("no businesses to serve")
        self.default = default or (DEFAULT_SEED if DEFAULT_SEED in ids else ids[0])
        if self.default not in ids:
            raise ValueError(f"default business {self.default!r} is not in {ids}")
        self.paths = db_paths(ids, self.default, base_db)
        self.apps: dict[str, FastAPI] = {b: create_app(self.paths[b], seed=b) for b in ids}
        self.front = self._front_app()
        self.sandbox = self._sandbox_app() if BUSINESS_FOR_SANDBOX in self.apps else None
        self.custom = create_custom_app()

    # -------------------------------------------------------------- the /api/businesses routes
    def _look(self, business_id: str):
        sub = self.apps.get(business_id)
        if sub is None:
            raise HTTPException(404, f"no business {business_id!r}; have {sorted(self.apps)}")
        return sub

    def _with_org(self, business_id: str, fn):
        sub = self._look(business_id)
        with sub.state.scope():  # in public mode this pins the database generation for the whole read
            org = sub.state.org()
            return fn(org, shape.load_profile(business_id, org.config))

    def _front_app(self) -> FastAPI:
        public = os.environ.get("MYCELIUM_PUBLIC", "").strip().lower() in {"1", "true", "yes", "on"}
        docs_kw = dict(docs_url=None, redoc_url=None, openapi_url=None) if public else {}
        app = FastAPI(title="Mycelium businesses", version="0.1", **docs_kw)
        if public:
            app.add_middleware(public_api.ScrubNames)

        @app.get("/api/businesses")
        def businesses():
            out = []
            for b in self.apps:
                try:
                    out.append({**self._with_org(b, shape.summary), "default": b == self.default})
                except HTTPException:
                    raise
                except Exception:  # one business still booting must not hide the other
                    out.append({"id": b, "name": b, "description": "", "synthetic": True, "ready": False, "helpers": [],
                                "numbers": [], "default": b == self.default})
            return {"businesses": out, "default": self.default, "synthetic": True}

        @app.get("/api/businesses/{business_id}/shape-story")
        async def shape_story(business_id: str):
            if public_api.flag("MYCELIUM_LAZY_STORY"):
                await self._look(business_id).state.ensure_seeded()
            return self._with_org(business_id, shape.shape_story)

        @app.get("/api/businesses/{business_id}/growth-story")
        async def growth_story(business_id: str):
            if public_api.flag("MYCELIUM_LAZY_STORY"):
                await self._look(business_id).state.ensure_seeded()
            return self._with_org(business_id, shape.growth_story)

        @app.get("/api/businesses/{business_id}/front")
        async def front(business_id: str):
            if public_api.flag("MYCELIUM_LAZY_STORY"):
                await self._look(business_id).state.ensure_seeded()
            return self._with_org(business_id, shape.front)

        return app

    def _sandbox_app(self):
        from .sandbox import create_sandbox_app
        return create_sandbox_app()

    # -------------------------------------------------------------- ASGI
    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            return await self._lifespan(receive, send)
        if scope["type"] not in ("http", "websocket"):
            return await self.apps[self.default](scope, receive, send)
        path = scope["path"]
        if self.sandbox is not None and (path == "/api/sandbox" or path.startswith("/api/sandbox/")):
            return await self.sandbox(scope, receive, send)
        if path == "/api/custom" or path.startswith("/api/custom/"):
            return await self.custom(scope, receive, send)
        cm = CUSTOM_API_PATH.match(path)
        if cm is not None:
            cid, rest = cm.group(1), cm.group(2) or "/"
            sess = self.custom.state.manager.get(cid)
            if sess is None:
                body = JSONResponse({"error": "expired_or_unknown", "detail": "This temporary demo company expired or ran on another instance.", "path": path}, 410)
                return await body(scope, receive, send)
            inner = "/api" + rest if rest != "/" else "/api"
            scope = {**scope, "path": inner, "raw_path": inner.encode()}
            return await sess.app(scope, receive, send)
        if path == "/api/businesses" or path.startswith("/api/businesses/"):
            return await self.front(scope, receive, send)
        m = BUSINESS_PATH.match(path)
        if m is None:
            return await self.apps[self.default](scope, receive, send)
        business_id, rest = m.group(1), m.group(2) or "/"
        if business_id not in self.apps:
            body = JSONResponse({"error": "not_found", "detail": f"no business {business_id!r}", "path": path}, 404)
            return await body(scope, receive, send)
        inner = "/api" + rest if rest != "/" else "/api"
        scope = {**scope, "path": inner, "raw_path": inner.encode()}
        return await self.apps[business_id](scope, receive, send)

    async def _lifespan(self, receive, send):
        stack = AsyncExitStack()
        while True:
            message = await receive()
            if message["type"] == "lifespan.startup":
                try:
                    for sub in self.apps.values():
                        await stack.enter_async_context(sub.router.lifespan_context(sub))
                    if self.sandbox is not None:
                        mgr = self.sandbox.state.manager
                        stack.callback(mgr.close)
                        if not public_api.flag("MYCELIUM_LAZY_STORY"):
                            warm = asyncio.create_task(mgr.ensure_template())  # build the recorded history once, off the first visitor's wait
                            stack.callback(warm.cancel)
                    if self.custom is not None:
                        stack.callback(self.custom.state.manager.close)
                except BaseException as e:
                    await stack.aclose()
                    await send({"type": "lifespan.startup.failed", "message": f"{type(e).__name__}: {e}"})
                    return
                await send({"type": "lifespan.startup.complete"})
            elif message["type"] == "lifespan.shutdown":
                try:
                    await stack.aclose()
                finally:
                    await send({"type": "lifespan.shutdown.complete"})
                return


def create_multi_app(business_ids: list[str] | None = None, *, default: str | None = None,
                     base_db: str | Path | None = None) -> MultiBusiness:
    ids = business_ids or [b.strip() for b in os.environ.get("MYCELIUM_BUSINESSES", "").split(",") if b.strip()]
    return MultiBusiness(ids, default=default, base_db=base_db)
