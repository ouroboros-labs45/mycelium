"""/api/next/*: stateless routes. Each call carries the files, the owner's answers and the session history."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel

from . import closed_book
from . import grow as growmod
from . import model as modelmod
from . import work as workmod
from .ingest import Business, read_business
from .rewind import Catch, rewind

SAMPLES = Path(__file__).resolve().parent / "samples"
PREPARED = Path(__file__).resolve().parent / "prepared"
MAX_BODY_FILES = 8


class FileIn(BaseModel):
    name: str
    text: str


class Session(BaseModel):
    files: list[FileIn] = []
    sample: str = ""                      # or the id of a built-in sample
    answers: dict[str, str] = {}
    as_of: str | None = None
    corrections: list[workmod.Correction] = []
    splits: list[dict] = []
    refused: list[dict] = []
    promotions: list[dict] = []
    limit: int | None = None              # act-alone limit, minor units
    owner: str = "the owner"


class DraftIn(Session):
    job_id: str


def create_next_app() -> FastAPI:
    app = FastAPI(title="Mycelium next", docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/samples")
    def samples() -> list[dict]:
        return [meta for meta in _sample_list()]

    @app.get("/samples/{sid}")
    def sample(sid: str) -> dict:
        meta, files = _sample(sid)
        return {"meta": meta, "files": files}

    @app.post("/read")
    def read(s: Session) -> dict:
        biz, _meta = _business(s)
        return {"business": _files_view(biz), "questions": [q.model_dump() for q in biz.questions], "errors": biz.errors,
                "as_of": biz.as_of, "currency": biz.currency}

    @app.post("/rewind")
    def do_rewind(s: Session) -> dict:
        biz, meta = _business(s)
        rw = rewind(biz)
        return {"business": _files_view(biz), "questions": [q.model_dump() for q in biz.questions], "errors": biz.errors,
                "meta": meta, **rw.model_dump()}

    @app.post("/work")
    def do_work(s: Session) -> dict:
        biz, meta = _business(s)
        rw = rewind(biz)
        corrections = workmod.number(s.corrections)
        jobs = workmod.group_jobs(rw.catches, s.splits)
        by_id = {c.id: c for c in rw.catches}
        lad = workmod.ladders(corrections, s.promotions)
        judged = {c.job_id for c in corrections}
        queue = [j for j in jobs if j.id not in judged]
        drafts = [_draft(j, by_id, corrections, lad, s) for j in queue[:12]]
        return {"meta": meta, "jobs_total": len(jobs), "judged": len(judged), "drafts": [d.model_dump() for d in drafts],
                "ladders": [v.model_dump() for v in lad.values()],
                "lessons": {k: [x.model_dump() for x in workmod.lessons_for(k, corrections)] for k in sorted({j.kind for j in jobs})},
                "as_of": rw.as_of}

    @app.post("/draft")
    def one_draft(s: DraftIn) -> dict:
        biz, _meta = _business(s)
        rw = rewind(biz)
        corrections = workmod.number(s.corrections)
        jobs = {j.id: j for j in workmod.group_jobs(rw.catches, s.splits)}
        if s.job_id not in jobs:
            raise HTTPException(404, "That job is not in these files.")
        lad = workmod.ladders(corrections, s.promotions)
        return _draft(jobs[s.job_id], {c.id: c for c in rw.catches}, corrections, lad, s).model_dump()

    @app.post("/reword")
    def reword(s: DraftIn, request: Request) -> dict:
        """AI rewording of one rule-based draft. Only a few fields leave the server; the checker has the last word."""
        biz, _meta = _business(s)
        rw = rewind(biz)
        corrections = workmod.number(s.corrections)
        jobs = {j.id: j for j in workmod.group_jobs(rw.catches, s.splits)}
        if s.job_id not in jobs:
            raise HTTPException(404, "That job is not in these files.")
        job = jobs[s.job_id]
        lad = workmod.ladders(corrections, s.promotions)
        d = _draft(job, {c.id: c for c in rw.catches}, corrections, lad, s)
        if not d.text:
            return {"ok": False, "text": "", "writer": "template", "model": "", "dropped": [],
                    "reason": "This one is an action, not a message, so there is nothing to reword."}
        record = closed_book.Record(ids=set(job.catch_ids), names={job.who, s.owner}, refs=set(job.refs))
        record.add_text(d.text)
        fields = {"kind": job.work,
                  "who": job.who, "refs": job.refs[:3], "amount": workmod.fmt(job.money, job.currency),
                  "days": job.days, "owner": s.owner, "draft": d.text,
                  "owner_style": [f"{x.rule}: {x.value}" for x in d.changed_by]}
        ip = (request.headers.get("x-forwarded-for", "").split(",")[0].strip() or (request.client.host if request.client else ""))
        vid = modelmod.visitor_id(ip, request.headers.get("user-agent", ""))
        return modelmod.reword(fields, record, job.catch_ids, vid)

    @app.post("/grow")
    def do_grow(s: Session) -> dict:
        biz, meta = _business(s)
        rw = rewind(biz)
        corrections = workmod.number(s.corrections)
        jobs = {j.id: j for j in workmod.group_jobs(rw.catches, s.splits)}
        return {"meta": meta,
                "scores": [x.model_dump() for x in growmod.scorecards(corrections, jobs, s.splits)],
                "proposals": [p.model_dump() for p in growmod.propose(corrections, jobs, s.splits, s.refused)],
                "splits": s.splits, "ladders": [v.model_dump() for v in workmod.ladders(corrections, s.promotions).values()]}

    @app.post("/dream")
    def do_dream(s: Session) -> dict:
        from . import dream as dreammod
        biz, meta = _business(s)
        rw = rewind(biz)
        d = dreammod.dream(biz, rw, shocks=s.answers.get("dream:shock", "")).model_dump()
        d["brief"], d["brief_dropped"] = _closed_book_brief(biz, d)
        return {"meta": meta, **d}

    @app.post("/inbox")
    def inbox(s: Session) -> dict:
        from . import hands
        from .rewind import fmt
        biz, meta = _business(s)
        rw = rewind(biz)
        records: dict[str, dict] = {}
        customers, suppliers = [], []
        for c in rw.catches:
            r = records.setdefault(c.who, {"open": [], "late": [], "sum": 0, "cur": c.currency})
            if c.kind == "unpaid_in":
                r["open"].append((c.ref, fmt(c.money, c.currency)))
                r["sum"] += c.money or 0
            if c.kind in ("late_out", "late_in") and c.still_open:
                r["late"].append(c.ref)
            (customers if c.kind in ("unpaid_in", "paid_late", "late_out") else suppliers if c.kind == "late_in" else []).append(c.who)
        for r in records.values():
            r["open_total"] = fmt(r["sum"], r["cur"]) if r["sum"] else ""
        # Customers with open bills first, so the demo shows the helper answering from the record.
        customers = sorted(dict.fromkeys(customers), key=lambda w: -records[w]["sum"])
        msgs = hands.demo_inbox(s.sample or "upload", {"customers": customers, "suppliers": list(dict.fromkeys(suppliers))})
        readings = [hands.read_message(m, records, s.owner) for m in msgs]
        return {"mode": "TEST MODE", "messages": [m.model_dump() for m in msgs], "readings": [r.model_dump() for r in readings],
                "permissions": {k: v.model_dump() for k, v in hands.PERMISSIONS.items()}}

    @app.get("/status")
    def status() -> dict:
        try:
            from . import model
            m = model.status()
        except Exception:  # noqa: BLE001 - the adapter may not exist yet; the page must still say so
            m = {"status": "off", "note": "AI writer is off on this preview."}
        return {"ok": True, "model": m}

    @app.get("/prepared/{sid}")
    def prepared(sid: str) -> dict | None:
        """Drafts Minhaj's private script wrote earlier on the made-up samples. Shown as PREPARED EARLIER BY AI, never as live."""
        if sid not in {m["id"] for m in _sample_list()}:
            raise HTTPException(404, "No such sample.")
        p = PREPARED / f"{sid}.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None

    return app


def _closed_book_brief(biz: Business, d: dict) -> tuple[list[dict], list[dict]]:
    """The morning brief may only use row ids that exist, names from the rows, and numbers the simulation produced."""
    rec = closed_book.Record()
    for f in biz.files:
        for r in f.rows:
            rec.ids.add(f"{f.name}:{r.line}")
            for n in (r.who, r.staff, r.item, r.branch):
                if n:
                    rec.names.add(n)
            if r.id:
                rec.refs.add(r.id)
    computed = {k: v for k, v in d.items() if k not in ("brief", "brief_dropped")}
    rec.add_text(json.dumps(computed, ensure_ascii=False, default=str))
    # Money is kept in minor units; the brief shows it in whole units, exactly as dream.brief() formats it.
    for ld in d.get("local", []):
        for amt in (ld.get("money_at_risk") or {}).values():
            rec.numbers.add(f"{amt / 100:,.0f}".replace(",", ""))
    kept, dropped = [], []
    for item in d.get("brief", []):
        res = closed_book.check([{"text": item["text"], "sources": item.get("sources", [])},
                                 {"text": item.get("action", ""), "sources": item.get("sources", [])}], rec)
        if res.dropped:
            dropped += [x.model_dump() for x in res.dropped]
        else:
            kept.append(item)
    return kept, dropped


def _draft(job, by_id: dict[str, Catch], corrections, lad, s: Session):
    return workmod.draft(job, by_id, corrections, lad.get(f"{job.helper}|{job.kind}"), owner=s.owner, limit=s.limit)


@lru_cache(maxsize=1)
def _sample_list() -> tuple[dict, ...]:
    out = []
    for d in sorted(SAMPLES.glob("*/meta.json")):
        meta = json.loads(d.read_text())
        meta["files"] = sorted(p.name for p in d.parent.glob("*.csv"))
        out.append(meta)
    order = {"vendor": 0, "repair": 1, "distributor": 2}
    return tuple(sorted(out, key=lambda m: order.get(m.get("id", ""), 9)))


@lru_cache(maxsize=8)
def _sample_cached(sid: str) -> tuple[dict, tuple[tuple[str, str], ...]]:
    d = SAMPLES / sid
    if not sid.isidentifier() or not (d / "meta.json").is_file():
        raise HTTPException(404, "No such sample.")
    meta = json.loads((d / "meta.json").read_text())
    return meta, tuple((p.name, p.read_text()) for p in sorted(d.glob("*.csv")))


def _sample(sid: str) -> tuple[dict, list[dict]]:
    meta, files = _sample_cached(sid)
    return meta, [{"name": n, "text": t} for n, t in files]


def _business(s: Session) -> tuple[Business, dict[str, Any]]:
    meta: dict[str, Any] = {}
    files = [f.model_dump() for f in s.files[:MAX_BODY_FILES]]
    if s.sample:
        meta, files = _sample(s.sample)
    answers = dict(s.answers)
    fees = meta.get("agreed_fees") or {}
    if s.sample and len(fees) == 1:
        # The sample's own notes say what fee was agreed; the page shows it as the owner's answer, and it can be changed.
        (provider, rate), = fees.items()
        for f in files:
            answers.setdefault(f"{f['name']}:rate", str(rate))
            answers.setdefault(f"{f['name']}:who", provider)
    biz = read_business(files, answers, s.as_of or meta.get("as_of"))
    return biz, meta


def _files_view(biz: Business) -> list[dict]:
    return [{"name": f.name, "kind": f.kind, "direction": f.direction, "rows": f.row_count, "currency": f.currency,
             "currency_how": f.currency_how, "date_style": f.date_style, "agreed_rate": f.agreed_rate,
             "columns": [c.model_dump() for c in f.columns], "errors": f.errors, "skipped": f.skipped[:20],
             "skipped_count": len(f.skipped)} for f in biz.files]
