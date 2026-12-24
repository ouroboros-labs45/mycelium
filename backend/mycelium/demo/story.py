"""One-click demo story: every step of the glass-box narrative, in order, idempotent.

Each step is recorded in kv "demo_story_done" once it succeeds, so re-running only does what is missing
(safe to press the button twice, and safe across restarts). All data is SYNTHETIC; the World Engine uses
real driver series. Order = the pitch: payouts -> procurement + SPLIT -> calibration -> referee -> prep -> council.
"""

from __future__ import annotations

from datetime import date

from ..contracts import Task, new_id

KV_DONE = "demo_story_done"

STEPS: list[tuple[str, str]] = [
    ("seed_week", "Load a synthetic week of orders + Swiggy/Zomato payouts"),
    ("reconcile", "Payout Reconciler checks every settlement (disputes wait for you)"),
    ("procurement", "Procurement Haggler negotiates 3 weeks of supplier quotes (watch it SPLIT)"),
    ("calibrate", "Calibrate the World Engine on sales before 1 Dec"),
    ("backtest", "Referee scores World Engine vs a naive baseline on held-out days"),
    ("forecast", "Prep Forecaster asks the World Engine about tomorrow"),
    ("udhaar", "Udhaar reviews catering credit (family clients are never chased: human-touch line)"),
    ("ratings", "Ratings Sleuth finds why ratings dropped at two branches"),
    ("council", "Council debates: +25% on chicken dum at Banjara?"),
    ("dubai_vat", "Dubai Compliance drafts the UAE VAT return from UAE-only data (the accountant files it)"),
    ("federate", "Dubai data must stay in the UAE: blocked decisions make the organism propose a local Dubai cell"),
]


async def _run_step(org, step: str) -> str:
    cid = org.config.id
    if step == "seed_week":
        from ..synth import generate_week, to_memory_items
        ids = org.ingest(to_memory_items(generate_week(7, date(2026, 12, 14)), cid))
        return f"{len(ids)} memories (orders + payout statements)"
    if step == "reconcile":
        await org.submit(Task(id=new_id("task"), company_id=cid, kind="ratings.triage_refunds", payload={}))
        recs = await org.submit(Task(id=new_id("task"), company_id=cid, kind="payout.reconcile_week", payload={}))
        pending = sum(1 for r in recs if r.approval_status.value == "pending")
        return f"{len(recs)} decisions, {pending} disputes waiting for approval"
    if step == "procurement":
        from .procurement import run_scenario
        weeks = await run_scenario(org, weeks=3)
        splits = sum(len(w.get("evolution", [])) for w in weeks)
        return f"{sum(w['quotes'] for w in weeks)} quotes over {len(weeks)} weeks, {splits} evolution event(s)"
    if step == "calibrate":
        from .calibration import fit_and_install
        cal = fit_and_install(org)
        return cal.summary().split(";")[0]
    if step == "backtest":
        from ..referee import SqliteReferee
        from ..referee.backtest import run_backtest_detailed
        emit = lambda etype, company_id, payload: org.emit(etype, None, payload,  # noqa: E731
                                                          payload.get("partition_id", "global"))
        run = run_backtest_detailed(org.config, org.db, date(2026, 12, 1), 14, referee=SqliteReferee(org.db, cid),
                                    world=getattr(org, "world", None), emit=emit)
        row = run.scoreboard.rows.get("prep.quantity")
        return (f"n={row.sample_count}: World MAE {row.world_mae:.1f} vs baseline {row.llm_mae:.1f}"
                if row else f"{run.n_scored} scored")
    if step == "forecast":
        recs = await org.submit(Task(id=new_id("task"), company_id=cid, kind="prep.forecast",
                                     payload={"outlet_id": "hyd-banjara", "day": "2026-12-22"}))
        p = recs[0].world_prediction if recs else None
        params = recs[0].proposed_action.params
        who = "World Engine" if params["route"]["acted_by"] == "world" else "baseline (stub)"
        return (f"prep {params.get('biryani_portions')} portions, {who} acted, World confidence {p.confidence:.0%}"
                if p else "no forecast")
    if step == "council":
        recs = await org.submit(Task(id=new_id("task"), company_id=cid, kind="council.convene",
                                     payload={"outlet_id": "hyd-banjara", "item": "chicken_dum", "price_delta_pct": 25}))
        return recs[0].rationale[:160] if recs else "no decision"
    if step == "udhaar":
        from .catering import ingest_catering, run_review
        ingest_catering(org)
        recs = await run_review(org)
        denied = sum(1 for r in recs if r.approval_status.value == "denied")
        holds = sum(1 for r in recs if r.proposed_action.kind == "udhaar.hold_credit")
        return f"{len(recs)} decisions: {denied} reminders to family clients blocked by policy, {holds} credit holds"
    if step == "ratings":
        from ..synth.reviews import generate_reviews, to_memory_items as review_items
        org.ingest(review_items(generate_reviews(seed=42, start_date=date(2026, 11, 30), weeks=4), cid,
                                start_date=date(2026, 11, 30)))
        recs = await org.submit(Task(id=new_id("task"), company_id=cid, kind="ratings.investigate",
                                     payload={"as_of": "2026-12-27"}))
        causes = [f"{r.proposed_action.params['branch_id']}: {r.proposed_action.params['theme']}" for r in recs
                  if r.proposed_action.kind == "ratings.root_cause_report"]
        return "root causes: " + (", ".join(causes) or "none")
    if step == "dubai_vat":
        from ..synth.dubai import generate_dubai_quarter, to_memory_items as dubai_items
        org.ingest(dubai_items(generate_dubai_quarter(), cid))
        recs = await org.submit(Task(id=new_id("task"), company_id=cid, kind="compliance.vat_return",
                                     payload={"quarter": "2026-Q4"}))
        fixes = sum(1 for r in recs if r.proposed_action.capability == "compliance.fix_issue")
        return f"VAT return drafted (waits for the accountant), {fixes} data issues flagged"
    if step == "federate":
        from .federation import run_federation
        denied, fed, _ = await run_federation(org)
        n = sum(1 for d in denied if d.approval_status.value == "denied")
        return (f"{n} Dubai decisions blocked by residency; federate.v1 proposed a local Dubai cell "
                f"(approve it in the Evolution panel)" if fed else f"{n} blocked, no proposal")
    raise ValueError(step)


def story_for(org):
    """(STEPS, run_step) for this company: every seed brings its own story, same button."""
    if org.config.id != "co_dum_pukht_demo":
        from importlib import import_module
        try:
            mod = import_module(f".story_{org.config.id.removeprefix('co_').removesuffix('_demo')}", __package__)
            return mod.STEPS, mod.run_step
        except ModuleNotFoundError:
            from .story_declared import story_from_profile  # a business added by config: its story is in its profile
            return story_from_profile(org)
    return STEPS, _run_step


async def run_story(org) -> list[dict]:
    steps, run_step = story_for(org)
    done: dict = dict(org.kv.get(org.config.id, KV_DONE, {}) or {})
    out = []
    for step, title in steps:
        if step in done:
            out.append({"id": step, "title": title, "ok": True, "detail": done[step], "skipped": True})
            continue
        try:
            detail = await run_step(org, step)
        except Exception as e:  # report and stop: later steps depend on earlier ones
            out.append({"id": step, "title": title, "ok": False, "detail": f"{type(e).__name__}: {e}"})
            break
        done[step] = detail
        org.kv.set(org.config.id, KV_DONE, done)
        out.append({"id": step, "title": title, "ok": True, "detail": detail, "skipped": False})
    return out
