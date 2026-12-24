"""Judge sandbox endpoints (SYNTHETIC). One small ASGI app, mounted by api/multi.py under ``/api/sandbox``.

  POST /api/sandbox/umrah/start        a private sandbox just before the split (or a "busy" answer with the recorded story)
  GET  /api/sandbox/{id}/state         team + the real rule's meter (value against limit)
  GET  /api/sandbox/{id}/offer         the next hotel offer (the same one until it is answered)
  POST /api/sandbox/{id}/answer        {"offer_id", "decision": "approve"|"reject", "reason"?}
  POST /api/sandbox/{id}/end-week      the engine's real weekly check; splits only if the real rule says so
  POST /api/sandbox/{id}/advance       {"weeks": 1..7} simulated weeks, after the split (Sales goes quiet, then sleeps)
  POST /api/sandbox/{id}/enquiry       the first booking of the next season: Sales wakes
  DELETE /api/sandbox/{id}             give the place back

Public mode puts the same per-visitor rate limits in front as the rest of the API.
"""

from __future__ import annotations

import os
from contextlib import nullcontext
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from ..sandbox import BUSINESS, SandboxManager
from . import public


class AnswerIn(BaseModel):
    offer_id: str = Field(max_length=80)
    decision: Literal["approve", "reject"]
    reason: str = Field(default="", max_length=public.MAX_TEXT_CHARS)


class AdvanceIn(BaseModel):
    weeks: int = Field(default=1, ge=1, le=7)


def create_sandbox_app(manager: SandboxManager | None = None, *, limiter: public.RateLimiter | None = None) -> FastAPI:
    mgr = manager or SandboxManager()
    public_mode = public.public_mode()
    docs_kw = dict(docs_url=None, redoc_url=None, openapi_url=None) if public_mode else {}
    app = FastAPI(title="Mycelium judge sandbox", version="0.1", **docs_kw)
    app.state.manager = mgr

    def gone(sid: str) -> JSONResponse:
        return JSONResponse({"error": "expired_or_unknown", "detail": "This sandbox has expired or never existed. Start a new one.",
                             "fallback": mgr.fallback()}, status_code=410)

    @app.post("/api/sandbox/{business}/start")
    async def start(business: str, request: Request):
        if business != BUSINESS:
            return JSONResponse({"error": "not_found", "detail": f"the sandbox is only built for {BUSINESS!r}"}, status_code=404)
        return await mgr.start(public.client_ip(request))

    def session(sid: str):
        return mgr.get(sid)

    @app.get("/api/sandbox/{sid}/state")
    async def state(sid: str):
        s = session(sid)
        return gone(sid) if s is None else mgr.view(s)

    @app.get("/api/sandbox/{sid}/offer")
    async def offer(sid: str):
        s = session(sid)
        return gone(sid) if s is None else await mgr.next_offer(s)

    @app.post("/api/sandbox/{sid}/answer")
    async def answer(sid: str, body: AnswerIn):
        s = session(sid)
        if s is None:
            return gone(sid)
        out = await mgr.answer(s, body.offer_id, body.decision, body.reason)
        return JSONResponse(out, status_code=409) if "error" in out else out

    @app.post("/api/sandbox/{sid}/end-week")
    async def end_week(sid: str):
        s = session(sid)
        return gone(sid) if s is None else await mgr.end_week(s)

    @app.post("/api/sandbox/{sid}/advance")
    async def advance(sid: str, body: AdvanceIn | None = None):
        s = session(sid)
        if s is None:
            return gone(sid)
        out = await mgr.advance(s, (body or AdvanceIn()).weeks)
        return JSONResponse(out, status_code=409) if "error" in out else out

    @app.post("/api/sandbox/{sid}/enquiry")
    async def enquiry(sid: str):
        s = session(sid)
        if s is None:
            return gone(sid)
        out = await mgr.enquiry(s)
        return JSONResponse(out, status_code=409) if "error" in out else out

    @app.delete("/api/sandbox/{sid}")
    async def close(sid: str):
        mgr._drop(sid)
        return {"closed": True}

    if public_mode:
        return _limited(app, limiter)
    return app


def _limited(app: FastAPI, limiter: public.RateLimiter | None):
    wrapped = public.PublicRateLimits(app, limiter=limiter or public.RateLimiter(), request_scope=lambda mutating: nullcontext())
    wrapped.state = app.state  # type: ignore[attr-defined]
    return wrapped
