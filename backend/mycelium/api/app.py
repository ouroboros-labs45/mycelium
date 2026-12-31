"""Glass-box HTTP API (FastAPI). Binds 127.0.0.1 only (see run.py).

The owner sees everything the organism did: org graph + dials, decision ledger -> evidence trace,
pending approvals, cost meter, event timeline. Residency still applies: evidence is read with the
decision's own partition, so a UAE decision's evidence never flows through an India requester.
"""

from __future__ import annotations

import asyncio
import gzip
import json
import logging
import os
import time
from contextlib import asynccontextmanager, contextmanager, nullcontext
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, PlainTextResponse, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ..contracts import Autonomy, Task
from ..contracts.common import new_id, repeatable_ids, use_id_generator
from ..contracts.decision import ApprovalStatus
from ..contracts.hivemind import ResidencyViolation
from ..runtime import Organism, UnknownTask, bootstrap
from ..seed import load_company

DEFAULT_DB = Path(__file__).resolve().parents[2] / "var" / "mycelium.db"
UI_DIST = Path(os.environ.get("MYCELIUM_UI_DIST") or Path(__file__).resolve().parents[3] / "ui" / "dist")


def dump(m) -> dict:
    return m.model_dump(mode="json")


def memory_card(m) -> dict:
    d = dump(m)
    if len(d.get("content") or "") > 600:
        d["content_preview"] = d["content"][:600]
        d["content"] = None
        d["content_truncated"] = True
    return d


class TaskIn(BaseModel):
    kind: str
    payload: dict = {}


class DialIn(BaseModel):
    capability: str
    level: Autonomy | str
    reason: str = Field("", max_length=500)


class RejectIn(BaseModel):
    reason: str = Field("", max_length=500)  # stored and quoted back later, so keep it short


class SeedIn(BaseModel):
    seed: int = 7
    week_start: date = date(2026, 12, 14)


def create_app(db_path: str | Path | None = None, *, organism: Organism | None = None,
               seed: str | None = None, limiter: "public.RateLimiter | None" = None) -> FastAPI:
    """``seed`` picks the business (default: MYCELIUM_SEED, else biryani). One app = one business = one database;
    api/multi.py runs several of these side by side in one process, so nothing is shared by accident.
    ``limiter`` lets those apps share one public-mode rate limiter (one visitor budget, one heavy-action cooldown)."""
    from . import public
    state: dict = {"org": organism} if organism is not None else {}
    story_lock = asyncio.Lock()
    log = logging.getLogger("mycelium.api")

    def db_file() -> Path:
        return Path(db_path or os.environ.get("MYCELIUM_DB", DEFAULT_DB))

    async def run_story_locked() -> list:
        from ..demo.story import run_story
        async with story_lock:
            return await run_story(state["org"])

    databases = public.DemoDatabases(db_file(), state) if public.public_mode() and organism is None else None
    mutation_generation = 0
    active_mutations = 0
    seeded = False

    async def ensure_seeded() -> None:
        nonlocal seeded
        if seeded:
            return
        async with story_lock:
            if seeded:
                return
            if not state["org"].ledger.list(state["org"].config.id, limit=1):
                from ..demo.story import run_story
                log.info("MYCELIUM_LAZY_STORY: empty ledger for %s, seeding story", state["org"].config.id)
                # Every serverless instance replays the same story. Matching ids let one open what another listed.
                with use_id_generator(repeatable_ids(f"story:{state['org'].config.id}")):
                    await run_story(state["org"])
            seeded = True

    @contextmanager
    def request_scope(mutating: bool):
        nonlocal mutation_generation, active_mutations
        with databases.request() if databases else nullcontext(state["org"]) as pinned:
            if mutating:
                mutation_generation += 1
                active_mutations += 1
                state["dirty_at"] = time.monotonic()
            try:
                yield
            finally:
                if mutating:
                    active_mutations -= 1
                    if pinned is state["org"]:
                        state["dirty_at"] = time.monotonic()

    async def rebuild_fresh(*, idle: bool = False) -> list | None:
        from ..demo.story import run_story
        from ..demo.calibration import restore
        started = mutation_generation

        def build(path: Path) -> list:
            o = bootstrap(load_company(seed), path)
            try:
                steps = asyncio.run(run_story(o))
                if not all(step["ok"] for step in steps):
                    raise RuntimeError("demo story step failed")
                return steps
            finally:
                o.close()

        def open_candidate(path: Path) -> Organism:
            o = bootstrap(load_company(seed), path)
            try:
                restore(o)
            except BaseException:
                o.close()
                raise
            return o

        steps = await databases.rebuild(build, open_candidate,
                                        lambda: not idle or (started == mutation_generation and not active_mutations))
        if steps is not None:
            state["dirty_at"] = None
        return steps

    async def idle_reset_loop(idle_s: float) -> None:
        """Public demo: after idle_s with no visitor changes, quietly reset so the next judge sees a clean run."""
        while True:
            await asyncio.sleep(min(60.0, idle_s))
            t = state.get("dirty_at")
            if t is None or time.monotonic() - t < idle_s or story_lock.locked() or active_mutations:
                continue
            try:
                async with story_lock:
                    log.info("MYCELIUM_PUBLIC: idle for %.0fs after visitor changes, resetting", idle_s)
                    await rebuild_fresh(idle=True)
            except Exception:
                state["dirty_at"] = time.monotonic()
                log.exception("idle reset failed")

    async def auto_story() -> None:
        try:
            if not state["org"].ledger.list(state["org"].config.id):
                log.info("MYCELIUM_AUTO_STORY: empty ledger, running the demo story")
                await run_story_locked()
        except Exception:  # never take the server down for the demo seed
            log.exception("auto story failed")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if organism is not None:
            state["org"] = organism
        else:
            path = db_file()
            path.parent.mkdir(parents=True, exist_ok=True)
            if databases:
                databases.start(lambda selected: bootstrap(load_company(seed), selected))
            else:
                state["org"] = bootstrap(load_company(seed), path)
        if (old := public.guard_llm_mode()) is not None:
            log.warning("MYCELIUM_PUBLIC: LLM mode %r downgraded to 'cached' (no live model spend)", old)
        if public.seed_llm_cache():
            log.info("seeded the LLM cache from %s", public.SEED_CACHE)
        from ..llm.chain import install_from_env
        install_from_env()  # MYCELIUM_LLM=auto|agy|gemini|stub|cached; never raises, falls back to the stub
        from ..demo.calibration import restore
        restore(state["org"])  # re-install a fitted World Engine calibration after restart
        bgs = []
        if public.flag("MYCELIUM_AUTO_STORY") and not public.flag("MYCELIUM_LAZY_STORY"):
            bgs.append(asyncio.create_task(auto_story()))
        idle_s = float(os.environ.get("MYCELIUM_IDLE_RESET_S", "900"))
        if public.public_mode() and organism is None and idle_s > 0:
            bgs.append(asyncio.create_task(idle_reset_loop(idle_s)))
        try:
            yield
        finally:
            for bg in bgs:
                bg.cancel()
            await asyncio.gather(*bgs, return_exceptions=True)
            if databases:
                async with story_lock:
                    await databases.close()
            elif organism is None:
                state["org"].close()

    # Public demo: no interactive API docs or schema on the judge link.
    docs_kw = dict(docs_url=None, redoc_url=None, openapi_url=None) if public.public_mode() else {}
    app = FastAPI(title="Mycelium glass box", version="0.1", lifespan=lifespan, **docs_kw)
    if public.flag("MYCELIUM_LAZY_STORY") and organism is None:
        class _LazySeed:
            def __init__(self, inner):
                self.inner = inner

            async def __call__(self, scope, receive, send):
                if scope["type"] == "http":
                    p = scope.get("path", "")
                    if p.startswith("/api/") and p not in ("/api/health", "/api/llm/status", "/api/demo/story", "/api/demo/reset"):
                        await ensure_seeded()
                await self.inner(scope, receive, send)

        app.add_middleware(_LazySeed)
    if public.public_mode():
        app.add_middleware(public.PublicRateLimits, limiter=limiter or public.RateLimiter(), request_scope=request_scope)

    # Hardening: every error leaves as JSON {error, detail, path}; nothing leaks a stack trace to the UI.
    def _err(status: int, kind: str, detail: str, request: Request) -> JSONResponse:
        return JSONResponse({"error": kind, "detail": detail, "path": request.url.path}, status_code=status)

    @app.exception_handler(ResidencyViolation)
    async def _residency(request: Request, exc: ResidencyViolation):
        return _err(403, "residency_violation", str(exc), request)

    @app.exception_handler(UnknownTask)
    async def _unknown_task(request: Request, exc: UnknownTask):
        return _err(400, "unknown_task", str(exc), request)

    @app.exception_handler(ValueError)
    async def _bad_value(request: Request, exc: ValueError):
        return _err(422, "invalid", str(exc), request)

    @app.exception_handler(OverflowError)
    async def _out_of_range(request: Request, exc: OverflowError):  # e.g. date arithmetic on day=9999-12-31
        return _err(422, "invalid", str(exc), request)

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, exc: Exception):
        ref = new_id("err")
        log.exception("unhandled error %s on %s %s", ref, request.method, request.url.path)
        return _err(500, "internal", f"unexpected error (ref {ref}); see the server log", request)

    if public.public_mode():
        app.add_middleware(public.ScrubNames)   # innermost: gzip below compresses the scrubbed text
    app.add_middleware(GZipMiddleware, minimum_size=1000)   # /api/decisions is ~400 KB of JSON; a phone should not wait on that
    app.add_middleware(CORSMiddleware, allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
                       allow_methods=["*"], allow_headers=["*"])

    def org() -> Organism:
        return databases.org() if databases else state["org"]

    def get_decision(decision_id: str):
        try:
            return org().ledger.get(decision_id)
        except KeyError:
            raise HTTPException(404, f"no decision {decision_id}")

    @app.get("/api/health")
    def health():
        o = org()
        return {"ok": True, "company": o.config.id, "sim_time": o.clock.now().isoformat()}

    @app.get("/api/org")
    def org_graph():
        o = org()
        cells = [{**dump(c), "kind": o.runtimes[c.id].kind} for c in o.cells.values()]
        return {"company": {"id": o.config.id, "name": o.config.name, "synthetic": True},
                "sim_time": o.clock.now().isoformat(), "cells": cells,
                "partitions": [dump(p) for p in o.config.partitions],
                "human_touch_lines": [dump(h) for h in o.config.human_touch_lines],
                "reward_weights": o.config.reward_weights}

    def slim(recs: list) -> list:
        """What the team page shows: every open item, plus the latest per (helper, kind) carrying how many there are
        (`_count`) and how many distinct groups they cover (`_groups`). Newest first, as the full list."""
        seen: dict = {}
        for r in recs:                                    # newest first
            g = seen.setdefault((r.cell_id, r.decision_type), {"n": 0, "groups": set(), "first": r})
            g["n"] += 1
            gid = (r.proposed_action.params or {}).get("group_id")
            if gid is not None:
                g["groups"].add(str(gid))
        out = []
        for r in recs:
            g = seen[(r.cell_id, r.decision_type)]
            if r.approval_status == ApprovalStatus.PENDING or g["first"] is r:
                d = dump(r)
                if g["first"] is r:
                    d["_count"], d["_groups"] = g["n"], len(g["groups"])
                out.append(d)
        return out

    @app.get("/api/decisions")
    def decisions(request: Request, status: str | None = None, cell_id: str | None = None, limit: int = 200, slim_list: int = Query(0, alias="slim")):
        try:
            st = ApprovalStatus(status) if status else None
        except ValueError:
            raise HTTPException(422, f"unknown status {status!r}")
        led = org().ledger
        key = (org().config.id, st, cell_id, max(1, min(limit, 1000)) if not slim_list else 0, bool(slim_list))
        cache = getattr(led, "answers", None)
        version = getattr(led, "version", None)
        hit = cache.get(key) if cache is not None else None
        if hit is None:
            # the ledger filters, orders (newest first) and limits in SQL; its default limit of 100 hid older rows
            recs = led.list(org().config.id, cell_id=cell_id, status=st, limit=1000000 if slim_list else key[3])
            data = slim(recs) if slim_list else [dump(r) for r in recs]
            raw = json.dumps(jsonable_encoder(data), ensure_ascii=False, separators=(",", ":"))
            if public.public_mode():
                raw = public.scrub_names(raw)             # the answer is scrubbed once, here, then kept
            raw = raw.encode("utf-8")
            hit = (raw, gzip.compress(raw, 6))
            if cache is not None and version == led.version:   # a decision changed while we built it: do not keep this one
                if len(cache) > 32:
                    cache.clear()
                cache[key] = hit
        raw, packed = hit
        if "gzip" in request.headers.get("accept-encoding", "").lower():
            return Response(packed, media_type="application/json", headers={"Content-Encoding": "gzip", "Vary": "Accept-Encoding"})
        return Response(raw, media_type="application/json", headers={"Vary": "Accept-Encoding"})

    @app.get("/api/payout/order-count")
    def payout_order_count():
        """Return only the aggregate. A batch can support several statements."""
        o = org()
        seen = set()
        count = 0
        for rec in o.ledger.list(o.config.id, limit=1000000):
            if rec.decision_type != "payout.reconcile":
                continue
            for item in o.hivemind.trace(rec.id, rec.partition_id):
                if item.kind != "order_batch" or item.id in seen:
                    continue
                seen.add(item.id)
                count += sum(1 for row in json.loads(item.content)["orders"]
                             if row.get("platform") in {"swiggy", "zomato"})
        return {"count": count if seen else None}

    @app.get("/api/decisions/{decision_id}")
    def decision(decision_id: str):
        rec = get_decision(decision_id)
        trace = org().hivemind.trace(decision_id, rec.partition_id)
        return {"decision": dump(rec), "evidence": [memory_card(m) for m in trace]}

    @app.get("/api/decisions/{decision_id}/why", response_class=PlainTextResponse)
    def decision_why(decision_id: str, download: bool = False):
        from .why import why_markdown
        rec = get_decision(decision_id)
        headers = {"Content-Disposition": f'attachment; filename="why-{decision_id}.md"'} if download else {}
        led = org().ledger
        cache = getattr(led, "whys", None); version = getattr(led, "version", None)
        text = cache.get(decision_id) if cache is not None else None
        if text is None:
            text = why_markdown(org(), rec)
            if cache is not None and version == led.version and len(cache) < 400:
                cache[decision_id] = text
        return PlainTextResponse(text, media_type="text/markdown; charset=utf-8", headers=headers)

    @app.post("/api/decisions/{decision_id}/approve")
    async def approve(decision_id: str):
        get_decision(decision_id)
        try:
            return dump(await org().approve(decision_id))
        except ValueError as e:
            raise HTTPException(409, str(e))

    @app.post("/api/decisions/{decision_id}/reject")
    async def reject(decision_id: str, body: RejectIn):
        get_decision(decision_id)
        try:
            return dump(await org().reject(decision_id, reason=body.reason))
        except ValueError as e:
            raise HTTPException(409, str(e))

    @app.post("/api/cells/{cell_id}/dial")
    def set_dial(cell_id: str, body: DialIn):
        level = body.level
        if not isinstance(level, Autonomy):
            if level.upper() not in Autonomy.__members__:
                raise HTTPException(400, f"level must be one of {', '.join(Autonomy.__members__)}, got {level!r}")
            level = Autonomy[level.upper()]
        cell = org().cells.get(cell_id)
        if cell is not None and body.capability not in {*cell.capabilities, *cell.autonomy}:
            raise HTTPException(400, f"{cell.name} has no capability {body.capability!r}")
        try:
            return dump(org().set_dial(cell_id, body.capability, level, reason=body.reason))
        except KeyError as e:
            raise HTTPException(404, str(e))
        except ValueError as e:
            raise HTTPException(400, str(e))

    @app.post("/api/cells/{cell_id}/pause")
    def pause_cell(cell_id: str, body: RejectIn = RejectIn()):
        from ..evolution import OrgEvolution
        try:
            rec = OrgEvolution(org()).pause_cell(cell_id, by="owner", reason=body.reason)
            return {"cell": dump(org().cells[cell_id]), "evolution": dump(rec)}
        except KeyError as e:
            raise HTTPException(404, str(e))
        except ValueError as e:
            raise HTTPException(409, str(e))

    @app.post("/api/cells/{cell_id}/resume")
    def resume_cell(cell_id: str):
        from ..contracts import CellStatus
        from ..evolution import OrgEvolution
        o = org()
        cell = o.cells.get(cell_id)
        if cell is None:
            raise HTTPException(404, f"no cell {cell_id}")
        if cell.status != CellStatus.HIBERNATING:
            raise HTTPException(409, f"{cell.name} is {cell.status.value}, not paused")
        rec = OrgEvolution(o).wake(cell_id, "owner.resume")
        return {"cell": dump(o.cells[cell_id]), "evolution": dump(rec)}

    @app.post("/api/tasks")
    async def submit(body: TaskIn):
        o = org()
        try:
            recs = await o.submit(Task(id=new_id("task"), company_id=o.config.id, kind=body.kind,
                                       payload=body.payload))
        except UnknownTask as e:
            raise HTTPException(400, str(e))
        return [dump(r) for r in recs]

    @app.get("/api/memory/{memory_id}")
    def memory(memory_id: str, as_partition: str = "dept:finance"):
        try:
            return dump(org().hivemind.read(memory_id, as_partition))
        except KeyError:
            raise HTTPException(404, f"no memory {memory_id}")
        except PermissionError as e:
            raise HTTPException(403, str(e))

    @app.get("/api/llm/status")
    def llm_status():
        from ..llm.chain import status
        return status()

    @app.get("/api/costs")
    def costs():
        """Every cell, with tokens/USD from the cost ledger and decisions counted from the decision ledger."""
        o = org()
        spent = o.costs.summary(o.config.id)
        counts = o.ledger.counts_by_cell(o.config.id) if hasattr(o.ledger, "counts_by_cell") else {}
        if not counts:
            for r in o.ledger.list(o.config.id, limit=100000):
                counts[r.cell_id] = counts.get(r.cell_id, 0) + 1
        return {cid: {"tokens": spent.get(cid, {}).get("tokens", 0), "cost_usd": spent.get(cid, {}).get("cost_usd", 0.0),
                      "decisions": counts.get(cid, 0)} for cid in o.cells}

    @app.get("/api/costs/backends")
    def costs_by_backend():
        """Which backend served the LLM calls (agy / gemini / cache / stub) and what they cost; free backends log $0."""
        return org().costs.by_backend(org().config.id)

    @app.get("/api/events")
    def events(since: int = 0, limit: int = 500):
        evs = org().bus.replay(org().config.id, since_seq=since)
        return [dump(e) for e in evs[:limit]]

    @app.get("/api/dashboard")
    def dashboard(since_seq: int = 0, limit: int = 200):
        """Combined dashboard payload (org, decisions, costs, evolution, memory_reads, events) in one request."""
        from ..evolution import OrgEvolution
        from .routes_memory_reads import compute_memory_reads

        o = org()
        cells = [{**dump(c), "kind": o.runtimes[c.id].kind} for c in o.cells.values()]
        org_payload = {
            "company": {"id": o.config.id, "name": o.config.name, "synthetic": True},
            "sim_time": o.clock.now().isoformat(),
            "cells": cells,
            "partitions": [dump(p) for p in o.config.partitions],
            "human_touch_lines": [dump(h) for h in o.config.human_touch_lines],
            "reward_weights": o.config.reward_weights,
        }
        decs = [dump(r) for r in o.ledger.list(o.config.id, limit=max(1, min(limit, 1000)))]
        spent = o.costs.summary(o.config.id)
        counts = o.ledger.counts_by_cell(o.config.id) if hasattr(o.ledger, "counts_by_cell") else {}
        if not counts:
            for r in o.ledger.list(o.config.id, limit=100000):
                counts[r.cell_id] = counts.get(r.cell_id, 0) + 1
        costs_payload = {
            cid: {"tokens": spent.get(cid, {}).get("tokens", 0), "cost_usd": spent.get(cid, {}).get("cost_usd", 0.0),
                  "decisions": counts.get(cid, 0)}
            for cid in o.cells
        }
        evo_payload = [x.model_dump(mode="json") for x in reversed(OrgEvolution(o).records())]
        mem_payload = compute_memory_reads(o, limit=50)
        evs_payload = [dump(e) for e in o.bus.replay(o.config.id, since_seq=since_seq)[:500]]
        return {
            "org": org_payload,
            "decisions": decs,
            "costs": costs_payload,
            "evolution": evo_payload,
            "memory_reads": mem_payload,
            "events": evs_payload,
        }

    @app.get("/api/forecast")
    def forecast(outlet_id: str | None = None):
        """Latest Prep Forecaster decision with its World Engine prediction and the drivers it stood on."""
        recs = [r for r in org().ledger.list(org().config.id, decision_type="prep.quantity", limit=1000)
                if r.world_prediction and (outlet_id is None or r.proposed_action.params.get("outlet_id") == outlet_id)]
        if not recs:
            raise HTTPException(404, "no forecast yet: POST /api/tasks {kind: prep.forecast}")
        # a blocked forecast (e.g. the India cell asking about Dubai) set no prep: show it only if it is all there is
        rec = max(recs, key=lambda r: (r.approval_status.value != "denied", r.created_at))
        drivers = []
        snap_id = rec.proposed_action.params.get("driver_snapshot_memory_id")
        if snap_id:
            import json
            used = set(rec.world_prediction.drivers_used)
            for d in json.loads(org().hivemind.read(snap_id, rec.partition_id).content):
                stem = ".".join(d["driver"].split(".")[:2])
                drivers.append({**d, "label": d["driver"], "used": d["driver"] in used or stem in used})
        return {"decision": dump(rec), "prediction": dump(rec.world_prediction), "drivers": drivers}

    @app.post("/api/demo/seed-week")
    def seed_week(body: SeedIn):
        """Load one SYNTHETIC week of orders + payout statements (idempotent)."""
        from ..synth import generate_week, to_memory_items
        ids = org().ingest(to_memory_items(generate_week(body.seed, body.week_start), org().config.id))
        return {"ingested": len(ids), "synthetic": True}

    @app.post("/api/demo/story")
    async def demo_story():
        """One click: run every step of the demo narrative in order (idempotent, SYNTHETIC data)."""
        if story_lock.locked():
            raise HTTPException(409, "the story is already running; wait for it to finish")
        return {"steps": await run_story_locked(), "synthetic": True}

    @app.post("/api/demo/reset")
    async def demo_reset(request: Request):
        """Public demo only: rebuild from day 0, deliberately discarding changes even during the rebuild."""
        if not public.public_mode() or organism is not None:
            raise HTTPException(404, "reset is only available in public demo mode (MYCELIUM_PUBLIC=1)")
        if story_lock.locked():
            raise HTTPException(409, "the story is running; wait for it to finish")
        try:
            async with story_lock:
                steps = await rebuild_fresh()
        except Exception:
            log.exception("manual demo reset failed")
            return _err(500, "internal", "demo reset failed; see the server log", request)
        return {"reset": True, "steps": steps, "synthetic": True}

    @app.get("/api/world/calibration")
    def world_calibration():
        from ..world.calibration import CalibratedWorld
        w = getattr(org(), "world", None)
        if not isinstance(w, CalibratedWorld):
            return {"calibrated": False}
        return {"calibrated": True, "summary": w.calibration.summary(), **w.calibration.to_dict()}

    @app.post("/api/demo/calibrate")
    def calibrate():
        """Fit the World Engine calibration on the (SYNTHETIC) sales ledger before 1 Dec; persisted across restarts."""
        from ..demo.calibration import fit_and_install
        cal = fit_and_install(org())
        return {"calibrated": True, "summary": cal.summary(), "synthetic_sales_ledger": True}

    from .routes_evolution import make_router as evolution_router
    from .routes_referee import make_router as referee_router
    from .routes_whatif import make_router as whatif_router
    from .routes_council import make_router as council_router
    from .routes_router import make_router as router_router
    from .routes_memory_reads import memory_reads_router
    from .routes_fission import make_router as fission_router  # v0.2: each route 404s unless MYCELIUM_FISSION=1
    for make in (evolution_router, referee_router, whatif_router, council_router, router_router,
                 memory_reads_router, fission_router):
        app.include_router(make(org))

    # for api/multi.py: read this business's current organism (pinned to a database generation in public mode)
    app.state.org = org
    app.state.scope = lambda: request_scope(False)
    app.state.story_lock = story_lock
    app.state.ensure_seeded = ensure_seeded
    if UI_DIST.is_dir():
        app.mount("/", StaticFiles(directory=UI_DIST, html=True), name="ui")
    return app


__all__ = ["create_app"]
