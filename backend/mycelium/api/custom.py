"""Runtime custom-company sessions for "Bring your company" onboarding (temporary /tmp sandboxes).

Multi-instance safe on Vercel (zero external DB, zero secrets):
  - Every custom company uses deterministic IDs (seeded by company id + sequential counter), so any instance
    materializing the same blueprint + ordered action log produces identical decision & evolution IDs.
  - Clients attach a compact ``X-Mycelium-Spec`` header (``gz:<b64url>`` or ``raw:<b64url>``) carrying
    ``{blueprint, actions[]}`` on every ``/api/c/{cid}/*`` and ``/api/custom/{cid}/*`` request.
  - On a cache miss (cold instance), the server materializes the company and replays ``actions`` inline under
    a per-company lock instead of returning 410 — spending zero mutating rate-limit quota on reads.
  - On a cache hit where another instance applied newer actions, this instance replays only the missing tail
    of ``actions`` before handling the request, keeping all instances consistent.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import os
import re
import secrets
import shutil
import tempfile
import time
import zlib
from contextlib import nullcontext
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ValidationError

from ..contracts import Autonomy
from ..contracts.common import use_id_generator
from ..evolution import OrgEvolution
from ..business import Brief, Understanding, understand
from ..causes import CaseLog
from ..flow import Report, check
from ..onboard import (
    add_initial_requests,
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
SPEC_HEADER = "x-mycelium-spec"
MAX_SPEC_HEADER_BYTES = 16_384
MAX_SPEC_UNCOMPRESSED_BYTES = 65_536

# Regexes to recognise successful direct HTTP mutations on /api/c/{cid}/... so this instance tracks applied_sigs
_RE_APPROVE = re.compile(r"^/api/decisions/([^/]+)/approve$")
_RE_REJECT = re.compile(r"^/api/decisions/([^/]+)/reject$")
_RE_DIAL = re.compile(r"^/api/cells/([^/]+)/dial$")
_RE_PAUSE = re.compile(r"^/api/cells/([^/]+)/pause$")
_RE_RESUME = re.compile(r"^/api/cells/([^/]+)/resume$")
_RE_REVERT = re.compile(r"^/api/evolution/([^/]+)/revert$")
_RE_EVO_APPROVE = re.compile(r"^/api/evolution/([^/]+)/approve$")
_RE_EVO_REJECT = re.compile(r"^/api/evolution/([^/]+)/reject$")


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


class RestoreIn(BaseModel):
    blueprint: OnboardBlueprint
    actions: list[RecordedAction] = Field(default_factory=list, max_length=100)


class UpdateIn(BaseModel):
    blueprint: OnboardBlueprint
    extra_document_text: str = Field(default="", max_length=32_000)


def _bp_hash(bp: OnboardBlueprint, extra_doc: str = "") -> str:
    payload = json.dumps({"bp": bp.model_dump(mode="json"), "extra": extra_doc.strip()}, sort_keys=True)
    return hashlib.sha1(payload.encode()).hexdigest()[:12]


def action_sig(act: RecordedAction) -> str:
    if act.kind == "dial":
        return f"dial:{act.target_id or act.cell_id}:{act.capability}:{act.level.upper()}"
    if act.kind == "update" and act.blueprint is not None:
        return f"update:{_bp_hash(act.blueprint, act.extra_document_text)}"
    if act.kind == "simulate_week":
        return "simulate_week"
    return f"{act.kind}:{act.target_id or act.cell_id}"


def parse_spec_header(raw: str | None) -> RestoreIn | None:
    """Decode and strictly validate ``X-Mycelium-Spec`` (``gz:<b64url>`` or ``raw:<b64url>``). Raises ValueError on bad input."""
    if not raw or not raw.strip():
        return None
    s = raw.strip()
    if len(s) > MAX_SPEC_HEADER_BYTES:
        raise ValueError(f"X-Mycelium-Spec header exceeds {MAX_SPEC_HEADER_BYTES} bytes")
    if s.startswith("gz:"):
        mode, b64 = "gz", s[3:]
    elif s.startswith("raw:"):
        mode, b64 = "raw", s[4:]
    else:
        mode, b64 = "raw", s
    pad = "=" * ((4 - len(b64) % 4) % 4)
    try:
        raw_bytes = base64.urlsafe_b64decode(b64 + pad)
    except Exception as e:
        raise ValueError("Invalid base64 in X-Mycelium-Spec") from e
    if mode == "gz":
        try:
            decomp = zlib.decompressobj(16 + zlib.MAX_WBITS)
            data = decomp.decompress(raw_bytes, MAX_SPEC_UNCOMPRESSED_BYTES + 1)
            if len(data) > MAX_SPEC_UNCOMPRESSED_BYTES or decomp.unconsumed_tail:
                raise ValueError("Decompressed X-Mycelium-Spec exceeds 64 KB limit")
        except ValueError:
            raise
        except Exception as e:
            raise ValueError("Invalid gzip payload in X-Mycelium-Spec") from e
    else:
        if len(raw_bytes) > MAX_SPEC_UNCOMPRESSED_BYTES:
            raise ValueError("X-Mycelium-Spec exceeds 64 KB limit")
        data = raw_bytes
    try:
        return RestoreIn.model_validate_json(data)
    except ValidationError as e:
        raise ValueError(f"Invalid X-Mycelium-Spec payload: {e.errors()[0].get('msg', 'validation failed')}") from e


class _DeterministicIdCounter:
    """Per-company deterministic ID generator so every serverless instance creates identical decision & evolution IDs."""

    def __init__(self, cid: str):
        self.cid = cid
        self.seq = 0

    def __call__(self, prefix: str) -> str:
        self.seq += 1
        digest = hashlib.sha1(f"{self.cid}:{prefix}:{self.seq}".encode()).hexdigest()[:20]
        return f"{prefix}_{digest}"


@dataclass
class CustomSession:
    id: str
    client: str
    path: Path
    org: Organism
    app: FastAPI
    profile: Profile
    initial_blueprint: OnboardBlueprint
    blueprint: OnboardBlueprint
    fitted: dict
    id_gen: _DeterministicIdCounter
    created: float
    touched: float
    applied_sigs: list[str] = field(default_factory=list)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


class CustomCompanyManager:
    def __init__(
        self,
        *,
        max_sessions: int | None = None,
        ttl_s: float | None = None,
        max_age_s: float | None = None,
        max_per_client: int = 4,
        base_dir: str | Path | None = None,
        limiter: public.RateLimiter | None = None,
        clock=time.monotonic,
    ):
        env = os.environ.get
        self.max_sessions = max_sessions if max_sessions is not None else int(env("MYCELIUM_CUSTOM_MAX", "12"))
        self.ttl_s = ttl_s if ttl_s is not None else float(env("MYCELIUM_CUSTOM_TTL_S", "900"))
        self.max_age_s = max_age_s if max_age_s is not None else float(env("MYCELIUM_CUSTOM_MAX_AGE_S", "3600"))
        self.max_per_client = max_per_client
        self.limiter = limiter or public.RateLimiter()
        self.clock = clock
        default_dir = Path(os.environ.get("MYCELIUM_DB", "")).parent / "custom" if os.environ.get("MYCELIUM_DB") else None
        self.dir = Path(base_dir) if base_dir else (default_dir or Path(tempfile.mkdtemp(prefix="mycelium-custom-")))
        self.dir.mkdir(parents=True, exist_ok=True)
        self.sessions: dict[str, CustomSession] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    def _lock_for(self, cid: str) -> asyncio.Lock:
        lk = self._locks.get(cid)
        if lk is None:
            lk = asyncio.Lock()
            self._locks[cid] = lk
        return lk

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

    async def _build_session(
        self, client: str, bp: OnboardBlueprint, *, cid: str | None = None, actions: list[RecordedAction] | None = None,
    ) -> CustomSession:
        if os.environ.get("MYCELIUM_LLM", "stub") not in public.SAFE_LLM_MODES and public.public_mode():
            raise RuntimeError("Custom onboarding runs only in cached or stub LLM mode.")
        if cid and cid in self.sessions:
            self._drop(cid)
        self._evict_if_full(client)

        sid = cid if (cid and SAFE_CID.fullmatch(cid)) else secrets.token_urlsafe(9).replace("-", "_").replace("~", "_")
        path = self.dir / f"c-{sid}.db"
        for suffix in ("", "-wal", "-shm"):
            Path(str(path) + suffix).unlink(missing_ok=True)

        id_gen = _DeterministicIdCounter(sid)
        with use_id_generator(id_gen):
            parsed = parse_document(bp.document_text)
            add_initial_requests(bp, parsed)
            active_keys, dormant_keys, regions = resolve_helpers_and_regions(bp, parsed)
            config, specs, profile = build_company_config(sid, bp, active_keys, dormant_keys, regions)
            org = bootstrap(config, path, grow=True, specs=specs)
            fitted = await populate_custom_company(org, bp, parsed, active_keys, dormant_keys, profile)

            cur_bp = bp
            applied_sigs: list[str] = []
            if actions:
                cur_bp, profile, fitted, applied_sigs = await self._replay_actions(
                    org, sid, cur_bp, profile, fitted, actions, applied_sigs,
                )
                fitted["growth"] = growth_story(org, profile)

        sub_app = create_app(path, organism=org, limiter=self.limiter)
        now = self.clock()
        sess = CustomSession(
            id=sid, client=client, path=path, org=org, app=sub_app,
            profile=profile, initial_blueprint=bp, blueprint=cur_bp, fitted=fitted,
            id_gen=id_gen, created=now, touched=now, applied_sigs=applied_sigs,
        )
        self.sessions[sid] = sess
        return sess

    async def create(
        self, client: str, bp: OnboardBlueprint, *, cid: str | None = None, actions: list[RecordedAction] | None = None,
    ) -> CustomSession:
        if cid:
            async with self._lock_for(cid):
                return await self._build_session(client, bp, cid=cid, actions=actions)
        return await self._build_session(client, bp, cid=None, actions=actions)

    async def ensure_synced(self, cid: str, client: str, spec: RestoreIn | None) -> CustomSession | None:
        """Guarantee that ``cid`` is materialized on this instance and caught up to ``spec.actions``."""
        if not SAFE_CID.fullmatch(cid):
            return None
        async with self._lock_for(cid):
            sess = self.get(cid)
            if spec is None:
                return sess
            spec_sigs = [action_sig(a) for a in spec.actions]
            if sess is None:
                return await self._build_session(client, spec.blueprint, cid=cid, actions=spec.actions)
            if sess.initial_blueprint != spec.blueprint:
                raise HTTPException(409, "Company details conflict. Open the latest local copy before continuing.")
            cur_n = len(sess.applied_sigs)
            if spec_sigs == sess.applied_sigs:
                return sess
            if len(spec_sigs) > cur_n and spec_sigs[:cur_n] == sess.applied_sigs:
                # Fast catch-up: replay only the missing actions applied on other instances
                tail = spec.actions[cur_n:]
                async with sess.lock:
                    with use_id_generator(sess.id_gen):
                        sess.blueprint, sess.profile, sess.fitted, sess.applied_sigs = await self._replay_actions(
                            sess.org, sess.id, sess.blueprint, sess.profile, sess.fitted, tail, sess.applied_sigs,
                        )
                        sess.fitted["growth"] = growth_story(sess.org, sess.profile)
                sess.touched = self.clock()
                return sess
            # An older browser tab must not roll back a confirmed decision.
            raise HTTPException(409, "Demo history has changed. Reload the latest copy before continuing.")

    async def update(self, s: CustomSession, new_bp: OnboardBlueprint, extra_document_text: str = "") -> dict:
        async with s.lock:
            with use_id_generator(s.id_gen):
                if new_bp.initial_requests != s.blueprint.initial_requests:
                    raise HTTPException(422, "Initial requests are historical. Add new work as paperwork.")
                combined_doc = "\n".join(x for x in (new_bp.document_text.strip(), extra_document_text.strip()) if x)
                if len(combined_doc) > 32_000:
                    raise HTTPException(422, "Combined documents exceed 32,000 characters. No changes saved.")
                errors = parse_document(public.scrub_names(extra_document_text)).errors
                if errors:
                    raise HTTPException(422, errors[0])
                stored_bp = new_bp.model_copy(update={"document_text": combined_doc})
                new_profile, updated_fitted, refit = await refit_custom_company(
                    s.org, s.id, s.blueprint, stored_bp, extra_document_text, s.fitted,
                )
                s.profile = new_profile
                s.fitted = updated_fitted
                s.blueprint = stored_bp
                s.applied_sigs.append(f"update:{_bp_hash(stored_bp, extra_document_text)}")
                s.touched = self.clock()
                out = self.summary_payload(s)
                out["refit"] = refit
                return out

    async def _replay_actions(
        self,
        org: Organism,
        sid: str,
        bp: OnboardBlueprint,
        profile: Profile,
        fitted: dict,
        actions: list[RecordedAction],
        applied_sigs: list[str],
    ) -> tuple[OnboardBlueprint, Profile, dict, list[str]]:
        evo = OrgEvolution(org)

        def find_pending(act: RecordedAction) -> str:
            for rec in org.pending():
                if (rec.id == act.target_id and (not act.cell_id or rec.cell_id == act.cell_id)
                        and (not act.decision_type or rec.decision_type == act.decision_type)
                        and (not act.capability or rec.capability == act.capability)):
                    return rec.id
            raise HTTPException(409, "Could not match the original pending decision. No substitute was approved.")

        def find_evo(act: RecordedAction, *, want_status: str) -> str:
            for rec in evo.records():
                if rec.id == act.target_id and rec.status.value == want_status:
                    return rec.id
            raise HTTPException(409, "Could not match the original team change. Replay stopped.")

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
                    cid_cell = act.target_id or act.cell_id
                    if cid_cell in org.cells and org.cells[cid_cell].status.value == "active":
                        evo.pause_cell(cid_cell, by="owner", reason=act.reason)
                elif act.kind == "resume":
                    cid_cell = act.target_id or act.cell_id
                    if cid_cell in org.cells and org.cells[cid_cell].status.value == "hibernating":
                        evo.wake(cid_cell, "owner.resume")
                elif act.kind == "update" and act.blueprint is not None:
                    if act.blueprint.initial_requests != bp.initial_requests:
                        raise HTTPException(409, "Cannot change initial requests during replay.")
                    profile, fitted, _ = await refit_custom_company(org, sid, bp, act.blueprint, act.extra_document_text, fitted)
                    bp = act.blueprint
                elif act.kind == "simulate_week":
                    await simulate_split_week(org)
                elif act.kind == "revert":
                    rid = find_evo(act, want_status="applied")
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
                else:
                    raise HTTPException(409, "Unsupported history entry. Replay stopped.")
            except (KeyError, ValueError) as exc:
                raise HTTPException(409, "History entry could not be replayed safely.") from exc
            applied_sigs.append(action_sig(act))
        return bp, profile, fitted, applied_sigs

    def _sig_for_http(self, method: str, inner_path: str, body_bytes: bytes) -> str | None:
        if method != "POST":
            return None
        if m := _RE_APPROVE.match(inner_path):
            return f"approve:{m.group(1)}"
        if m := _RE_REJECT.match(inner_path):
            return f"reject:{m.group(1)}"
        if m := _RE_PAUSE.match(inner_path):
            return f"pause:{m.group(1)}"
        if m := _RE_RESUME.match(inner_path):
            return f"resume:{m.group(1)}"
        if m := _RE_REVERT.match(inner_path):
            return f"revert:{m.group(1)}"
        if m := _RE_EVO_APPROVE.match(inner_path):
            return f"approve_evo:{m.group(1)}"
        if m := _RE_EVO_REJECT.match(inner_path):
            return f"reject_evo:{m.group(1)}"
        if m := _RE_DIAL.match(inner_path):
            try:
                j = json.loads(body_bytes.decode("utf-8"))
                return f"dial:{m.group(1)}:{j.get('capability', '')}:{str(j.get('level', '')).upper()}"
            except Exception:
                return None
        return None

    async def handle_custom_api(self, cid: str, rest: str, scope, receive, send) -> None:
        """ASGI handler for ``/api/c/{cid}/...``: syncs from ``X-Mycelium-Spec`` before forwarding to ``sess.app``."""
        req = Request(scope)
        try:
            spec = parse_spec_header(req.headers.get(SPEC_HEADER))
        except ValueError as e:
            body = JSONResponse({"error": "invalid_spec", "detail": str(e), "path": scope["path"]}, 400)
            await body(scope, receive, send)
            return

        try:
            sess = await self.ensure_synced(cid, public.client_ip(req), spec)
        except HTTPException as exc:
            await JSONResponse({"detail": exc.detail}, exc.status_code)(scope, receive, send)
            return
        if sess is None:
            body = JSONResponse(
                {"error": "expired_or_unknown", "detail": "This temporary demo company expired or ran on another instance.", "path": scope["path"]},
                410,
            )
            await body(scope, receive, send)
            return

        inner = "/api" + rest if rest != "/" else "/api"
        method = scope.get("method", "GET").upper()
        inner_scope = {**scope, "path": inner, "raw_path": inner.encode()}

        # Buffer small mutating body so we can inspect dial params if needed without consuming the stream
        body_bytes = b""
        replay_receive = receive
        if method == "POST" and _RE_DIAL.match(inner):
            chunks: list[bytes] = []
            more = True
            while more:
                msg = await receive()
                if msg["type"] == "http.request":
                    chunks.append(msg.get("body", b""))
                    more = bool(msg.get("more_body"))
                    if sum(len(c) for c in chunks) > public.MAX_BODY_BYTES:
                        break
                else:
                    more = False
            body_bytes = b"".join(chunks)
            sent_once = False

            async def _replay():
                nonlocal sent_once
                if not sent_once:
                    sent_once = True
                    return {"type": "http.request", "body": body_bytes, "more_body": False}
                return {"type": "http.request", "body": b"", "more_body": False}

            replay_receive = _replay

        status_code = 500

        async def _capture_send(message):
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
            await send(message)

        async with sess.lock:
            with use_id_generator(sess.id_gen):
                await sess.app(inner_scope, replay_receive, _capture_send)
                if 200 <= status_code < 300:
                    sig = self._sig_for_http(method, inner, body_bytes)
                    if sig is not None:
                        sess.applied_sigs.append(sig)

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
    shared_limiter = limiter or public.RateLimiter()
    mgr = manager or CustomCompanyManager(limiter=shared_limiter)
    public_mode = public.public_mode()
    docs_kw = dict(docs_url=None, redoc_url=None, openapi_url=None) if public_mode else {}
    app = FastAPI(title="Mycelium custom companies", version="0.1", **docs_kw)
    app.state.manager = mgr

    def gone(cid: str) -> JSONResponse:
        return JSONResponse(
            {"error": "expired_or_unknown", "detail": "This temporary demo company expired or ran on another instance. Restore it from your browser or start a fresh one."},
            status_code=410,
        )

    async def synced_or_error(cid: str, request: Request):
        try:
            spec = parse_spec_header(request.headers.get(SPEC_HEADER))
        except ValueError as e:
            return None, JSONResponse({"error": "invalid_spec", "detail": str(e)}, status_code=400)
        s = await mgr.ensure_synced(cid, public.client_ip(request), spec)
        if s is None:
            return None, gone(cid)
        return s, None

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

    @app.post("/api/custom/understand")
    def analyze(body: Brief) -> Understanding:
        return understand(body)

    @app.post("/api/custom/trace")
    def trace_cases(body: CaseLog) -> Report:
        return check(body)

    @app.post("/api/custom/preview")
    def preview(body: dict[str, str]):
        text = body.get("document_text", "")
        if len(text) > 32_000:
            raise HTTPException(422, "Import at most 32,000 characters.")
        parsed = parse_document(public.scrub_names(text.strip()))
        return {"errors": parsed.errors, "invoices": parsed.invoices, "regions": parsed.detected_regions,
                "work": parsed.work,
                "counts": {k: len(getattr(parsed, k)) for k in ("quotes", "reviews", "visas", "hotel_quotes", "notes")}}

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
        sess = await mgr.ensure_synced(cid, public.client_ip(request), body)
        if sess is None:
            return gone(cid)
        return mgr.summary_payload(sess)

    @app.get("/api/custom/{cid}/summary")
    async def summary(cid: str, request: Request):
        s, err = await synced_or_error(cid, request)
        if err is not None:
            return err
        s.fitted["growth"] = growth_story(s.org, s.profile)
        return mgr.summary_payload(s)

    @app.patch("/api/custom/{cid}")
    @app.post("/api/custom/{cid}/update")
    async def update(cid: str, body: UpdateIn, request: Request):
        s, err = await synced_or_error(cid, request)
        if err is not None:
            return err
        return await mgr.update(s, body.blueprint, extra_document_text=body.extra_document_text)

    @app.post("/api/custom/{cid}/simulate-week")
    async def sim_week(cid: str, request: Request):
        s, err = await synced_or_error(cid, request)
        if err is not None:
            return err
        async with s.lock:
            with use_id_generator(s.id_gen):
                res = await simulate_split_week(s.org)
                s.applied_sigs.append("simulate_week")
                return {**res, "session_id": cid}

    @app.delete("/api/custom/{cid}")
    def close(cid: str):
        mgr._drop(cid)
        return {"closed": True}

    if public_mode:
        app.add_middleware(public.ScrubNames)
        wrapped = public.PublicRateLimits(app, limiter=shared_limiter, request_scope=lambda mutating: nullcontext())
        wrapped.state = app.state  # type: ignore[attr-defined]
        return wrapped
    return app
