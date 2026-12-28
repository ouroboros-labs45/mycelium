"""Runtime custom-company sessions for "Bring your company" onboarding (temporary /tmp sandboxes).

Endpoints (mounted by api/multi.py):
  GET    /api/custom/catalog          available helper catalog + defaults (for the form)
  POST   /api/custom/create           build a private SQLite Organism from a form blueprint + grow.v1
  POST   /api/custom/{cid}/restore    rehydrate a session in /tmp from browser-held blueprint + action log (Vercel cold start)
  POST   /api/custom/{cid}/simulate-week  run 2 simulated weeks on Buying/Hotels to demonstrate a live split + undo
  GET    /api/custom/{cid}/summary    current growth story & fitted-vs-starter summary
  DELETE /api/custom/{cid}            drop the sandbox and unlink its /tmp SQLite file
  ANY    /api/c/{cid}/...             full glass-box owner API (create_app) scoped to that custom company
"""

from __future__ import annotations

import asyncio
import os
import re
import secrets
import shutil
import tempfile
import time
from contextlib import nullcontext
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from ..contracts import Autonomy
from ..evolution import OrgEvolution
from ..onboard import (
    DEFAULT_HELPERS,
    HELPER_CATALOG,
    OnboardBlueprint,
    build_company_config,
    company_stats,
    parse_document,
    populate_custom_company,
    refit_custom_company,
    resolve_helpers_and_regions,
    simulate_split_week,
)
from ..runtime import Organism
from ..runtime.bootstrap import bootstrap
from ..shape import Profile, growth_story
from . import public
from .app import create_app

CUSTOM_API_PATH = re.compile(r"^/api/c/([A-Za-z0-9_-]+)(/.*)?$")
SAFE_CID = re.compile(r"^[A-Za-z0-9_-]{6,32}$")


class RecordedAction(BaseModel):
    kind: Literal["approve", "reject", "dial", "pause", "resume", "revert", "approve_evo", "reject_evo", "simulate_week", "update"]
    target_id: str = Field(default="", max_length=80)
    cell_id: str = Field(default="", max_length=80)
    decision_type: str = Field(default="", max_length=80)
    capability: str = Field(default="", max_length=80)
    level: str = Field(default="", max_length=20)
    reason: str = Field(default="", max_length=public.MAX_TEXT_CHARS)
    blueprint: OnboardBlueprint | None = None
    extra_document_text: str = Field(default="", max_length=32_000)


class UpdateIn(BaseModel):
    blueprint: OnboardBlueprint
    extra_document_text: str = Field(default="", max_length=32_000)


class RestoreIn(BaseModel):
    blueprint: OnboardBlueprint
    actions: list[RecordedAction] = Field(default_factory=list, max_length=100)


@dataclass
class CustomSession:
    id: str
    client: str
    path: Path
    org: Organism
    app: FastAPI
    profile: Profile
    blueprint: OnboardBlueprint
    fitted: dict
    created: float
    touched: float
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


class CustomCompanyManager:
    def __init__(
        self,
        *,
        max_sessions: int | None = None,
        ttl_s: float | None = None,
        max_age_s: float | None = None,
        max_per_client: int = 3,
        base_dir: str | Path | None = None,
        clock=time.monotonic,
    ):
        env = os.environ.get
        self.max_sessions = max_sessions if max_sessions is not None else int(env("MYCELIUM_CUSTOM_MAX", "12"))
        self.ttl_s = ttl_s if ttl_s is not None else float(env("MYCELIUM_CUSTOM_TTL_S", "900"))
        self.max_age_s = max_age_s if max_age_s is not None else float(env("MYCELIUM_CUSTOM_MAX_AGE_S", "3600"))
        self.max_per_client = max_per_client
        self.clock = clock
        default_dir = Path(os.environ.get("MYCELIUM_DB", "")).parent / "custom" if os.environ.get("MYCELIUM_DB") else None
        self.dir = Path(base_dir) if base_dir else (default_dir or Path(tempfile.mkdtemp(prefix="mycelium-custom-")))
        self.dir.mkdir(parents=True, exist_ok=True)
        self.sessions: dict[str, CustomSession] = {}

    def sweep(self) -> int:
        now, gone = self.clock(), 0
        for cid, s in list(self.sessions.items()):
            if now - s.touched > self.ttl_s or now - s.created > self.max_age_s:
                self._drop(cid)
                gone += 1
        return gone

    def _drop(self, cid: str) -> None:
        s = self.sessions.pop(cid, None)
        if s is None:
            return
        try:
            s.org.close()
        finally:
            for suffix in ("", "-wal", "-shm"):
                Path(str(s.path) + suffix).unlink(missing_ok=True)

    def close(self) -> None:
        for cid in list(self.sessions):
            self._drop(cid)
        shutil.rmtree(self.dir, ignore_errors=True)

    def get(self, cid: str) -> CustomSession | None:
        self.sweep()
        s = self.sessions.get(cid)
        if s is not None:
            s.touched = self.clock()
        return s

    def _evict_if_full(self, client: str) -> None:
        self.sweep()
        mine = sorted((s for s in self.sessions.values() if s.client == client), key=lambda s: s.touched)
        while len(mine) >= self.max_per_client:
            self._drop(mine.pop(0).id)
        while len(self.sessions) >= self.max_sessions:
            oldest = min(self.sessions.values(), key=lambda s: s.touched)
            self._drop(oldest.id)

    async def create(self, client: str, bp: OnboardBlueprint, *, cid: str | None = None, actions: list[RecordedAction] | None = None) -> CustomSession:
        if os.environ.get("MYCELIUM_LLM", "stub") not in public.SAFE_LLM_MODES and public.public_mode():
            raise RuntimeError("Custom onboarding runs only in cached or stub LLM mode.")
        if cid and cid in self.sessions:
            self._drop(cid)
        self._evict_if_full(client)

        sid = cid if (cid and SAFE_CID.fullmatch(cid)) else secrets.token_urlsafe(9).replace("-", "_").replace("~", "_")
        path = self.dir / f"c-{sid}.db"
        for suffix in ("", "-wal", "-shm"):
            Path(str(path) + suffix).unlink(missing_ok=True)

        parsed = parse_document(bp.document_text)
        active_keys, dormant_keys, regions = resolve_helpers_and_regions(bp, parsed)
        config, specs, profile = build_company_config(sid, bp, active_keys, dormant_keys, regions)
        org = bootstrap(config, path, grow=True, specs=specs)
        fitted = await populate_custom_company(org, bp, parsed, active_keys, dormant_keys, profile)

        # Optional deterministic replay of owner actions on cold-start restore
        if actions:
            bp, profile, fitted = await self._replay_actions(org, sid, bp, profile, fitted, actions)
            fitted["growth"] = growth_story(org, profile)

        sub_app = create_app(path, organism=org)
        now = self.clock()
        sess = CustomSession(
            id=sid, client=client, path=path, org=org, app=sub_app,
            profile=profile, blueprint=bp, fitted=fitted, created=now, touched=now,
        )
        self.sessions[sid] = sess
        return sess

    async def update(self, s: CustomSession, new_bp: OnboardBlueprint, extra_document_text: str = "") -> dict:
        async with s.lock:
            combined_doc = "\n".join(x for x in (new_bp.document_text.strip(), extra_document_text.strip()) if x)[:32_000]
            stored_bp = new_bp.model_copy(update={"document_text": combined_doc})
            new_profile, updated_fitted, refit = await refit_custom_company(
                s.org, s.id, s.blueprint, stored_bp, extra_document_text, s.fitted,
            )
            s.profile = new_profile
            s.fitted = updated_fitted
            s.blueprint = stored_bp
            s.touched = self.clock()
            out = self.summary_payload(s)
            out["refit"] = refit
            return out

    async def _replay_actions(
        self, org: Organism, sid: str, bp: OnboardBlueprint, profile: Profile, fitted: dict, actions: list[RecordedAction],
    ) -> tuple[OnboardBlueprint, Profile, dict]:
        evo = OrgEvolution(org)

        def find_pending(act: RecordedAction) -> str | None:
            if act.target_id:
                try:
                    rec = org.ledger.get(act.target_id)
                    if rec.approval_status.value == "pending":
                        return rec.id
                except KeyError:
                    pass
            # Fallback after cold-start rebuild (new decision UUIDs): match by cell_id + decision_type/capability
            for rec in reversed(org.pending()):
                if act.cell_id and rec.cell_id != act.cell_id:
                    continue
                if act.decision_type and rec.decision_type != act.decision_type:
                    continue
                if act.capability and rec.capability != act.capability:
                    continue
                return rec.id
            return None

        def find_evo(act: RecordedAction, *, want_kinds: tuple[str, ...] | None = None, want_status: str = "applied") -> str | None:
            recs = evo.records()
            if act.target_id and any(r.id == act.target_id for r in recs):
                return act.target_id
            for r in reversed(recs):
                if r.status.value != want_status:
                    continue
                if want_kinds and r.kind.value not in want_kinds:
                    continue
                return r.id
            return None

        for act in actions:
            try:
                if act.kind == "approve":
                    did = find_pending(act)
                    if did:
                        await org.approve(did, by="owner")
                elif act.kind == "reject":
                    did = find_pending(act)
                    if did:
                        await org.reject(did, by="owner", reason=act.reason)
                elif act.kind == "dial" and act.level.upper() in Autonomy.__members__:
                    org.set_dial(act.target_id or act.cell_id, act.capability, Autonomy[act.level.upper()], reason=act.reason)
                elif act.kind == "pause":
                    evo.pause_cell(act.target_id or act.cell_id, by="owner", reason=act.reason)
                elif act.kind == "resume":
                    cid_cell = act.target_id or act.cell_id
                    if cid_cell in org.cells and org.cells[cid_cell].status.value == "hibernating":
                        evo.wake(cid_cell, "owner.resume")
                elif act.kind == "update" and act.blueprint is not None:
                    profile, fitted, _ = await refit_custom_company(org, sid, bp, act.blueprint, act.extra_document_text, fitted)
                    bp = act.blueprint
                elif act.kind == "simulate_week":
                    await simulate_split_week(org)
                elif act.kind == "revert":
                    rid = find_evo(act, want_kinds=("cell.split", "cell.hibernated"), want_status="applied")
                    if rid:
                        await evo.revert(rid, act.reason or "owner reverted")
                elif act.kind == "approve_evo":
                    rid = find_evo(act, want_status="proposed")
                    if rid:
                        await evo.approve(rid, by="owner")
                elif act.kind == "reject_evo":
                    rid = find_evo(act, want_status="proposed")
                    if rid:
                        evo.reject(rid, by="owner", reason=act.reason or "owner rejected")
            except (KeyError, ValueError):
                continue
        return bp, profile, fitted

    def summary_payload(self, s: CustomSession) -> dict:
        return {
            "id": s.id,
            "company": {
                "id": s.org.config.id,
                "name": s.blueprint.company_name,
                "business_kind": s.blueprint.business_kind,
                "cities": s.blueprint.cities,
                "synthetic": True,
                "temporary": True,
            },
            "session": {
                "id": s.id,
                "expires_in_s": max(0, int(self.ttl_s - (self.clock() - s.touched))),
                "note": "Temporary demo sandbox in server memory/tmp; browser local copy lets you refresh.",
            },
            "stats": company_stats(s.org),
            "fitted": s.fitted,
            "blueprint": s.blueprint.model_dump(mode="json"),
        }


def create_custom_app(manager: CustomCompanyManager | None = None, *, limiter: public.RateLimiter | None = None):
    mgr = manager or CustomCompanyManager()
    public_mode = public.public_mode()
    docs_kw = dict(docs_url=None, redoc_url=None, openapi_url=None) if public_mode else {}
    app = FastAPI(title="Mycelium custom companies", version="0.1", **docs_kw)
    app.state.manager = mgr

    def gone(cid: str) -> JSONResponse:
        return JSONResponse(
            {"error": "expired_or_unknown", "detail": "This temporary demo company expired or ran on another instance. Restore it from your browser or start a fresh one."},
            status_code=410,
        )

    @app.get("/api/custom/catalog")
    def catalog():
        return {
            "helpers": [
                {
                    "key": k,
                    "label": v["label"],
                    "description": v["description"],
                    "tracks": list(v["tracks"]),
                    "requires_region": v.get("requires_region"),
                    "splittable": bool(v.get("splittable")),
                    "seasonal": bool(v.get("seasonal")),
                }
                for k, v in HELPER_CATALOG.items()
            ],
            "defaults": DEFAULT_HELPERS,
            "demo_notice": "Demo only · Rs 0 · No account, email, or payment. Nothing is saved on our servers or sent to real people.",
        }

    @app.post("/api/custom/create")
    async def create(body: OnboardBlueprint, request: Request):
        t0 = time.perf_counter()
        sess = await mgr.create(public.client_ip(request), body)
        out = mgr.summary_payload(sess)
        out["started_in_ms"] = round((time.perf_counter() - t0) * 1000)
        return out

    @app.post("/api/custom/{cid}/restore")
    async def restore(cid: str, body: RestoreIn, request: Request):
        if not SAFE_CID.fullmatch(cid):
            return JSONResponse({"error": "invalid_id", "detail": "Invalid company sandbox id."}, status_code=422)
        existing = mgr.get(cid)
        if existing is not None:
            return mgr.summary_payload(existing)
        sess = await mgr.create(public.client_ip(request), body.blueprint, cid=cid, actions=body.actions)
        return mgr.summary_payload(sess)

    @app.get("/api/custom/{cid}/summary")
    def summary(cid: str):
        s = mgr.get(cid)
        if s is None:
            return gone(cid)
        s.fitted["growth"] = growth_story(s.org, s.profile)
        return mgr.summary_payload(s)

    @app.patch("/api/custom/{cid}")
    @app.post("/api/custom/{cid}/update")
    async def update(cid: str, body: UpdateIn):
        s = mgr.get(cid)
        if s is None:
            return gone(cid)
        return await mgr.update(s, body.blueprint, extra_document_text=body.extra_document_text)

    @app.post("/api/custom/{cid}/simulate-week")
    async def sim_week(cid: str):
        s = mgr.get(cid)
        if s is None:
            return gone(cid)
        async with s.lock:
            res = await simulate_split_week(s.org)
            return {**res, "session_id": cid}

    @app.delete("/api/custom/{cid}")
    def close(cid: str):
        mgr._drop(cid)
        return {"closed": True}

    if public_mode:
        app.add_middleware(public.ScrubNames)
        wrapped = public.PublicRateLimits(app, limiter=limiter or public.RateLimiter(), request_scope=lambda mutating: nullcontext())
        wrapped.state = app.state  # type: ignore[attr-defined]
        return wrapped
    return app
