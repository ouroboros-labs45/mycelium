"""Judge sandbox (SYNTHETIC): a visitor plays the owner of Noor Umrah Tours and makes the Hotel booking helper split.

Every visitor gets a private copy of one recorded starting state (weeks 0-1 in full, week 2 up to 11 Feb 15:20 simulated),
opened as its own Organism on its own SQLite file: own decisions, memory, clock, evolution records. Nothing is shared with
another sandbox or with the main demo. Sessions are capped in number and expire.

What is real: the offers come from the Hotels Desk cell, the owner's answers are recorded as approvals/rejections in the
ledger, the meter is the real ``split.v1`` rule read through its ``trace`` hook, and the split, the sleep and the wake are
applied by the same ``OrgEvolution.run_window`` / ``Organism.route`` calls the main story uses. What is simulated: the clock
(every time shown is simulated), the offers (a fixed synthetic feed), and the owner's answers on the history recorded
before the visitor starts. The rule's threshold is never changed, scripted or forced.
"""

from __future__ import annotations

import asyncio
import math
import os
import secrets
import shutil
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from .api import public
from .contracts import CellStatus
from .contracts.decision import ApprovalStatus
from .contracts.evolution import EvolutionKind, EvolutionStatus
from .demo import umrah as sc
from .evolution import OrgEvolution
from .evolution.metrics import cluster_of, window_decisions
from .evolution.rules import CELL_OVERHEAD_INR_PER_DAY, OWNER_INR_PER_MINUTE, OWNER_MINUTES_PER_OVERRIDE
from .runtime import Organism
from .runtime.bootstrap import bootstrap
from .seed import load_company
from .shape import Profile, helpers, load_profile
from .synth.umrah import IST, to_memory_items

BUSINESS = "umrah"
CUT = datetime(2027, 2, 11, 15, 20, tzinfo=IST)  # recorded history ends here; the judge starts from this moment
MAX_WEEK = 8  # week 9 holds the first booking of the next season; only /enquiry may reach it
CHECK_LABELS = {
    "tasks_in_window": "Jobs handled in the last 7 days",
    "top2_min_cluster_share": "Smaller city's share of the work",
    "sustained_prev_window_share": "Both cities were big enough the week before",
    "quality_drop_worst_cluster": "Rise in how often the owner overrides it (worst city)",
    "org_tokens_per_day_after": "Daily AI budget after splitting",
    "gain_per_cost": "Owner time saved by a specialist, against what it costs",
    "active_cells_after": "Helpers after splitting (limit on team size)",
    "windows_since_last_restructure": "Weeks since this helper last changed",
}
BAND_WORDS = {"A": "within 300 m of the Haram", "B": "farther from the Haram"}
SIM_NOTE = "All times are simulated, not today's date. The offers and hotels are synthetic."


def _label(when: datetime) -> str:
    return when.astimezone(IST).strftime("%a %d %b %Y, %H:%M") + " (simulated)"


def llm_is_safe() -> bool:
    return os.environ.get("MYCELIUM_LLM", "stub") in public.SAFE_LLM_MODES


@dataclass
class Session:
    id: str
    client: str
    path: Path
    org: "Organism"
    profile: "Profile"
    created: float
    touched: float
    queue: list  # hotel offers still to be shown: (iso time, quote)
    by_booking: dict
    offers: dict = field(default_factory=dict)  # decision id -> offer waiting for the owner
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    split: bool = False
    week_cursor: int = 2
    mode: str = "split"  # "split" (the Umrah judge game) or "grow" (a business that starts from one cell)
    business: str = BUSINESS
    steps: list = field(default_factory=list)  # grow mode: the business's story steps (id, title)
    run_step: object = None
    told: set = field(default_factory=set)  # grow mode: growth events already shown to the visitor


class SandboxManager:
    def __init__(self, *, max_sessions: int | None = None, ttl_s: float | None = None, max_age_s: float | None = None,
                 max_per_client: int = 2, base_dir: str | Path | None = None, clock=time.monotonic):
        env = os.environ.get
        self.max_sessions = max_sessions if max_sessions is not None else int(env("MYCELIUM_SANDBOX_MAX", "8"))
        self.ttl_s = ttl_s if ttl_s is not None else float(env("MYCELIUM_SANDBOX_TTL_S", "600"))
        self.max_age_s = max_age_s if max_age_s is not None else float(env("MYCELIUM_SANDBOX_MAX_AGE_S", "1800"))
        self.max_per_client, self.clock = max_per_client, clock
        self.dir = Path(base_dir) if base_dir else Path(tempfile.mkdtemp(prefix="mycelium-sandbox-"))
        self.dir.mkdir(parents=True, exist_ok=True)
        self.sessions: dict[str, Session] = {}
        self.template = self.dir / "template.db"
        self._template_task: asyncio.Task | None = None
        self.template_seconds: float | None = None
        self.history_note: dict = {}

    # ---------------------------------------------------------------- template (the recorded history)
    def _build_template(self) -> dict:
        async def build() -> dict:
            t0 = time.perf_counter()
            for suffix in ("", "-wal", "-shm"):
                Path(str(self.template) + suffix).unlink(missing_ok=True)
            org = bootstrap(load_company(BUSINESS), self.template)
            cid, ds = org.config.id, sc.dataset()
            org.ingest(to_memory_items(ds, cid))
            await sc.run_weeks(org, 2)
            by_booking = {b.booking_id: b for b in ds.bookings}
            for at, what, obj in sc._events(ds, 2, cid):
                if datetime.fromisoformat(at) < CUT:
                    await sc.run_event(org, at, what, obj, by_booking)
            org.clock.set(CUT)
            note = self._tally(org)
            org.close()
            self.template_seconds = round(time.perf_counter() - t0, 2)
            return note
        return asyncio.run(build())

    async def ensure_template(self) -> None:
        if self._template_task is None:
            self._template_task = asyncio.create_task(asyncio.to_thread(self._build_template))
        self.history_note = await asyncio.shield(self._template_task)

    @staticmethod
    def _tally(org) -> dict:
        end = org.clock.now() + timedelta(minutes=1)
        rej: dict[str, int] = {}
        for d in window_decisions(org.ledger, org.config.id, end - timedelta(days=7), end):
            if d.decision_type == "hotels.rate_counter" and d.approval_status == ApprovalStatus.REJECTED:
                rej[cluster_of(d)] = rej.get(cluster_of(d), 0) + 1
        return {"rejections_on_record": rej, "recorded_until": _label(org.clock.now())}

    # ---------------------------------------------------------------- sessions
    def sweep(self) -> int:
        now, gone = self.clock(), 0
        for sid, s in list(self.sessions.items()):
            if now - s.touched > self.ttl_s or now - s.created > self.max_age_s:
                self._drop(sid)
                gone += 1
        return gone

    def _drop(self, sid: str) -> None:
        s = self.sessions.pop(sid, None)
        if s is None:
            return
        try:
            s.org.close()
        finally:
            for suffix in ("", "-wal", "-shm"):
                Path(str(s.path) + suffix).unlink(missing_ok=True)

    def close(self) -> None:
        for sid in list(self.sessions):
            self._drop(sid)
        shutil.rmtree(self.dir, ignore_errors=True)

    def get(self, sid: str) -> Session | None:
        self.sweep()
        s = self.sessions.get(sid)
        if s is not None:
            s.touched = self.clock()
        return s

    def fallback(self, business: str = BUSINESS) -> dict:
        return {"recorded_story": f"/api/businesses/{business}/shape-story", "front_page": f"/api/businesses/{business}/front",
                "note": "Showing the recorded story instead: the same events, as they happened in the main demo."}

    def _admit(self, client: str) -> dict | None:
        """None if a place is free for this visitor, else the 'unavailable' / 'busy' answer (never an error)."""
        self.sweep()
        if not llm_is_safe():
            return {"status": "unavailable", "detail": "The sandbox runs only from cached text; set MYCELIUM_LLM=cached or stub.",
                    "fallback": self.fallback()}
        if os.environ.get("MYCELIUM_HIVEMIND", "sqlite").strip().lower() != "sqlite":
            return {"status": "unavailable", "detail": "The sandbox needs the SQLite memory backend.", "fallback": self.fallback()}
        mine = sum(1 for s in self.sessions.values() if s.client == client)
        if len(self.sessions) >= self.max_sessions or mine >= self.max_per_client:
            why = (f"You already have {mine} sandboxes open." if mine >= self.max_per_client
                   else f"All {self.max_sessions} sandbox places are taken right now.")
            return {"status": "busy", "detail": why + " Places free up within about "
                    f"{int(self.ttl_s // 60)} minutes of inactivity.", "retry_after_s": 30,
                    "places": {"in_use": len(self.sessions), "total": self.max_sessions}, "fallback": self.fallback()}
        return None

    async def start(self, client: str) -> dict:
        if (refusal := self._admit(client)) is not None:
            return refusal
        t0 = time.perf_counter()
        await self.ensure_template()
        sid = secrets.token_urlsafe(12)
        path = self.dir / f"s-{sid}.db"
        shutil.copyfile(self.template, path)
        org = bootstrap(load_company(BUSINESS), path)
        ds = sc.dataset()
        queue = [(at, obj) for at, what, obj in sc._events(ds, 2, org.config.id)
                 if what == "quote" and datetime.fromisoformat(at) >= CUT]
        now = self.clock()
        s = Session(id=sid, client=client, path=path, org=org, profile=load_profile(BUSINESS, org.config), created=now,
                    touched=now, queue=queue, by_booking={b.booking_id: b for b in ds.bookings})
        self.sessions[sid] = s
        out = self.view(s)
        out.update(status="ok", started_in_ms=round((time.perf_counter() - t0) * 1000), places={"in_use": len(self.sessions),
                   "total": self.max_sessions}, how_it_works=[
            "You are the owner. Offers from hotels arrive one at a time; approve the fair ones and reject the weak ones.",
            "The meter shows the real rule that decides whether the helper splits. You cannot change its limit.",
            "Press 'End the week' to let the engine run its weekly check, as it does every 7 days in the real company."])
        return out

    # ---------------------------------------------------------------- views
    def team(self, s: Session) -> list[dict]:
        return helpers(s.org, s.profile)

    def meter(self, s: Session) -> dict:
        org, p = s.org, s.org.config.evolution
        end = org.clock.now() + timedelta(minutes=1)  # the window end is exclusive: include what was decided just now
        trace: dict = {}
        OrgEvolution(org).evaluate(end, trace=trace)
        split_rec = next((r for r in OrgEvolution(org).records() if r.kind == EvolutionKind.SPLIT
                          and r.status == EvolutionStatus.APPLIED), None)
        window = {"from": _label(end - timedelta(days=p.window_days)), "to": _label(end),
                  "note": "The rule looks at the 7 days up to this simulated moment."}
        hotels = next((t for t in trace.values() if t.get("checks")), None)
        if hotels is None and split_rec is None:
            return {"state": "not_ready", "window": window,
                    "sentence": "The helper is not handling enough kinds of work in this window for the rule to apply."}
        if hotels is None:
            fired = {"state": "split", "window": window, "sentence": "The helper has already split; each city now has its own specialist."}
            if split_rec:
                fired["fired_checks"] = [self._check(c) for c in split_rec.checks]
                fired["reason"] = split_rec.reason
            return fired
        checks = hotels["checks"]
        per, cost = hotels["per_override_inr_per_day"], hotels["cost_inr_per_day"]
        limit = p.split_min_gain_per_cost
        need = math.ceil(limit * cost / per - 1e-9) if per else None
        rej: dict[str, int] = {}
        for d in window_decisions(org.ledger, org.config.id, end - timedelta(days=p.window_days), end):
            if d.decision_type == "hotels.rate_counter" and d.approval_status == ApprovalStatus.REJECTED:
                rej[cluster_of(d)] = rej.get(cluster_of(d), 0) + 1
        counted = hotels["worst_cluster"]
        city = s.profile.cluster(counted) if counted else None
        gain = next(c for c in checks if c.name == "gain_per_cost")
        sentence = (f"Fixing {city} offers by hand now costs you more time than a specialist would." if gain.passed and city else
                    f"Fixing {city} offers by hand costs you time, but not yet more than a specialist would cost." if city else
                    "No city is being overridden more than before, so there is nothing for a specialist to fix.")
        return {
            "state": "can_split" if all(c.passed for c in checks) else "below_limit", "window": window, "sentence": sentence,
            "main": {"name": "gain_per_cost", "label": CHECK_LABELS["gain_per_cost"], "value": round(gain.value, 2), "limit": gain.threshold,
                     "passed": gain.passed},
            "city_counted": city, "rejections_counted": hotels["overrides"], "rejections_needed": need,
            "count_line": (f"{hotels['overrides']} rejected offers counted in {city}, the rule needs {need}" if city else None),
            "rejections_by_city": {s.profile.cluster(k): v for k, v in sorted(rej.items())},
            "why_this_city": "The rule counts the city where the owner's overrides rose the most compared with last week.",
            "history_note": self._history_line(s),
            "checks": [self._check(c) for c in checks],
            "details": {
                "assumptions_marked": True,
                "formula": ("gain = rejected offers in the counted city x minutes per fix x INR per minute / 7 days; "
                            "cost = 2 new helpers x INR per helper per day (+ their AI spend); the helper splits when gain / cost >= limit"),
                "assumptions": [{"name": "minutes the owner spends per fix", "value": OWNER_MINUTES_PER_OVERRIDE, "assumed": True},
                                {"name": "value of the owner's time, INR per minute", "value": OWNER_INR_PER_MINUTE, "assumed": True},
                                {"name": "running cost of one helper, INR per day", "value": CELL_OVERHEAD_INR_PER_DAY, "assumed": True}],
                "gain_inr_per_day": round(hotels["gain_inr_per_day"], 2), "cost_inr_per_day": round(cost, 2), "window_days": hotels["days"]},
        }

    @staticmethod
    def _check(c) -> dict:
        return {"name": c.name, "label": CHECK_LABELS.get(c.name, c.name), "value": c.value, "limit": c.threshold, "passed": c.passed}

    def _history_line(self, s: Session) -> str | None:
        h = self.history_note.get("rejections_on_record") or {}
        if not h:
            return None
        parts = ", ".join(f"{n} in {s.profile.cluster(k)}" for k, n in sorted(h.items()))
        return f"Recorded before you started: {parts} earlier rejections are on record (simulated owner, up to {self.history_note['recorded_until']})."

    def view(self, s: Session) -> dict:
        return {"session": {"id": s.id, "expires_in_s": max(0, int(self.ttl_s - (self.clock() - s.touched))),
                            "simulated_now": _label(s.org.clock.now()), "simulated": True, "note": SIM_NOTE},
                "team": self.team(s), "rule": self.meter(s), "offers_waiting": len(s.offers), "offers_left": len(s.queue)}

    # ---------------------------------------------------------------- offers
    def _offer_view(self, s: Session, rec) -> dict:
        p = rec.proposed_action.params
        cell = s.org.cells[rec.cell_id]
        asked, offered = float(p["quote_rate_sar"]), float(p["counter_rate_sar"])
        return {"offer_id": rec.id, "when": _label(rec.created_at), "simulated": True, "currency": "SAR",
                "city": s.profile.cluster(p["city"]), "band": p["band"], "distance": BAND_WORDS.get(p["band"], ""),
                "hotel_asked_per_night": asked, "our_offer_per_night": offered, "share_of_ask_pct": round(offered / asked * 100),
                "from_helper": s.profile.job(cell.name.split(" · ")[0]) + (f" · {s.profile.cluster(cell.name.split(' · ', 1)[1])}" if " · " in cell.name else ""),
                "helper_id": cell.id, "helper_name": cell.name,
                "question": "Would you send this offer to the hotel?", "answers": ["approve", "reject"]}

    async def _submit_next(self, s: Session, city: str | None = None):
        idx = next((i for i, (_, q) in enumerate(s.queue) if city is None or q.city == city), None)
        if idx is None:
            return None
        at, quote = s.queue.pop(idx)

        async def hold(org, task):  # submit and leave the answer to the judge
            recs = await org.submit(task)
            return recs

        recs = await sc.run_event(s.org, at, "quote", quote, s.by_booking, drive=hold)
        rec = next(r for r in recs if r.decision_type == "hotels.rate_counter")
        s.offers[rec.id] = self._offer_view(s, rec)
        return s.offers[rec.id]

    async def next_offer(self, s: Session) -> dict:
        async with s.lock:
            if s.offers:
                return {"offer": next(iter(s.offers.values())), "status": "waiting_for_you"}
            offer = await self._submit_next(s)
            if offer is None:
                return {"offer": None, "status": "no_more_offers",
                        "detail": "That is every offer in this sandbox's week. Press 'End the week' for the engine's check."}
            return {"offer": offer, "status": "new"}

    async def answer(self, s: Session, offer_id: str, decision: str, reason: str = "") -> dict:
        async with s.lock:
            offer = s.offers.pop(offer_id, None)
            if offer is None:
                return {"error": "unknown_offer", "detail": "That offer is not waiting for an answer (already answered or never shown)."}
            before = self.meter(s)
            if decision == "approve":
                rec = await s.org.approve(offer_id, by="owner")
            else:
                text = (reason or "").strip()[:public.MAX_TEXT_CHARS] or "Too low; I would not send this offer."
                rec = await s.org.reject(offer_id, by="owner", reason=text)
            s.org.clock.advance(minutes=1)
            after = self.meter(s)
            out = {"recorded": decision + "d" if decision == "approve" else "rejected", "decision_id": rec.id, "simulated_now": _label(s.org.clock.now()),
                   "rule": after, "team": self.team(s)}
            if after.get("main") and before.get("main"):
                out["meter_moved"] = {"from": before["main"]["value"], "to": after["main"]["value"], "limit": after["main"]["limit"],
                                      "because": ("a rejection was counted in " + str(after["city_counted"]) if decision == "reject" and
                                                  after["rejections_counted"] > before["rejections_counted"] else
                                                  "your answer did not add a rejection to the counted city"
                                                  if after["rejections_counted"] == before["rejections_counted"] else
                                                  "the rule now counts " + str(after["city_counted"]))}
            return out

    async def run_week(self, client: str) -> dict:
        """Start a copy, turn down each offer until the rule can split, run the check and give the place back.

        One request, so it works when the next request would reach a different server.
        """
        started = await self.start(client)
        if started["status"] != "ok":
            return started
        sid = started["session"]["id"]
        s, rule, rejected = self.sessions[sid], started["rule"], 0
        try:
            while rule.get("state") != "can_split" and (offer := (await self.next_offer(s))["offer"]):
                rule = (await self.answer(s, offer["offer_id"], "reject"))["rule"]
                rejected += 1
            week = await self.end_week(s)
            return {"status": "ok", "offers_rejected": rejected, "rule": rule, "changed": week["changed"],
                    "headline": week["headline"], "before_after": week.get("before_after")}
        finally:
            self._drop(sid)

    # ---------------------------------------------------------------- the weekly check
    async def end_week(self, s: Session) -> dict:
        async with s.lock:
            org = s.org
            org.clock.advance(minutes=1)
            before_meter = self.meter(s)
            records = await OrgEvolution(org).run_window(org.clock.now())
            split = next((r for r in records if r.kind == EvolutionKind.SPLIT and r.status == EvolutionStatus.APPLIED), None)
            events = [{"kind": r.kind.value, "status": r.status.value, "reason": r.reason,
                       "checks": [self._check(c) for c in r.checks]} for r in records]
            out = {"simulated_now": _label(org.clock.now()), "evolution": events, "rule_before": before_meter}
            if split is not None:
                s.split = True
                gain = before_meter.get("main") or {}
                out.update(changed=True, headline="The engine split the hotel helper into one specialist for each city.",
                           why=(f"{before_meter.get('count_line')}. The gain-to-cost figure reached {gain.get('value')} against a limit of "
                                f"{gain.get('limit')}, so two specialists now cost less than fixing offers by hand."),
                           engine_reason=split.reason, new_helpers=[org.cells[c].name for c in split.result_cell_ids])
                out.update(await self._before_after(s))
            elif before_meter.get("state") == "split":
                out.update(changed=False, headline="Nothing changed: the helper had already split.")
            else:
                gain = before_meter["main"]
                out.update(changed=False, headline="Nothing changed this week.",
                           why=(f"{before_meter['count_line']}. The gain-to-cost figure is {gain['value']} against a limit of "
                                f"{gain['limit']}, so one helper for both cities is still the cheaper way. "
                                "You can keep answering offers and end the week again.") if before_meter.get("count_line") else
                           "No city's rejections rose enough for a specialist to pay for itself. You can keep answering offers.")
            out.update(self.view(s))
            return out

    async def _before_after(self, s: Session) -> dict:
        org, cid = s.org, s.org.config.id
        old = [d for d in org.ledger.list(cid, decision_type="hotels.rate_counter", limit=5000)
               if d.proposed_action.params.get("city") == "madinah" and d.cell_id == "cell_hotels_desk"
               and d.approval_status == ApprovalStatus.REJECTED]
        before = None
        if old:
            d = max(old, key=lambda x: x.created_at)
            before = {**self._offer_view(s, d), "outcome": "rejected by the owner",
                      "owner_said": next((r["reason"] for r in _rejections(org) if r["decision_id"] == d.id), "")}
        after = None
        if not any(o["city"] == s.profile.cluster("madinah") and "Madinah" in o["helper_name"] for o in s.offers.values()):
            after = await self._submit_next(s, "madinah")
        else:
            after = next(o for o in s.offers.values() if "Madinah" in o["helper_name"])
        return {"before_after": {"before": before, "after": after,
                                 "note": ("Same city, new specialist: the next Madinah offer now comes from the Madinah helper. "
                                          "It is waiting for your answer." if after else "No Madinah offers are left in this sandbox's week.")}}

    # ---------------------------------------------------------------- time passes
    async def advance(self, s: Session, weeks: int) -> dict:
        async with s.lock:
            if not s.split:
                return {"error": "locked", "detail": "The team has not changed shape yet, so there is nothing to carry forward. "
                        "Keep answering offers and press 'End the week'."}
            t0 = time.perf_counter()
            org, cid, ds = s.org, s.org.config.id, sc.dataset()
            steps, start_week = [], s.week_cursor
            target = min(s.week_cursor + max(1, min(weeks, 7)), MAX_WEEK + 1)
            if s.week_cursor >= MAX_WEEK + 1:
                return {"error": "end_of_sandbox", "detail": "That is as far as this sandbox goes. Use /enquiry for the first booking of the next season.",
                        **self.view(s)}
            while s.week_cursor < target:
                k = s.week_cursor
                seen = {id(q) for _, q in s.queue}
                if k == 2:  # finish this week: the simulated owner answers what is left of it
                    for at, what, obj in sc._events(ds, 2, cid):
                        if datetime.fromisoformat(at) >= CUT and (what != "quote" or id(obj) in seen):
                            await sc.run_event(org, at, what, obj, s.by_booking)
                    s.queue.clear()
                    end = sc.week_start(2) + timedelta(days=7)
                    org.clock.set(datetime.combine(end, datetime.min.time(), tzinfo=IST))
                    evo = await OrgEvolution(org).run_window(org.clock.now())
                    org.kv.set(cid, sc.KV_PROGRESS, 3)
                    steps.append({"week": 2, "evolution": [e.kind.value for e in evo]})
                else:
                    r = await sc.run_week(org, k)
                    steps.append({"week": k, "bookings": r["booking"], "evolution": [e["kind"] for e in r["evolution"]]})
                s.week_cursor += 1
            out = {"simulated_now": _label(org.clock.now()), "weeks_run": steps, "from_week": start_week, "to_week": s.week_cursor,
                   "note": ("Simulated weeks of the real synthetic feed: every helper's work is replayed, and the simulated owner answers. "
                            "A busy week takes a few seconds, so move one week at a time."),
                   "elapsed_ms": round((time.perf_counter() - t0) * 1000)}
            out.update(self.view(s))
            out["sales"] = self._sales(s)
            return out

    def _sales(self, s: Session) -> dict:
        cell = s.org.cell_by_kind("seasonal_sales")
        return {"helper": s.profile.job(cell.name) if cell else None, "status": cell.status.value if cell else None}

    async def enquiry(self, s: Session) -> dict:
        async with s.lock:
            cell = s.org.cell_by_kind("seasonal_sales")
            if cell is None or cell.status != CellStatus.HIBERNATING:
                return {"error": "sales_awake", "detail": "Sales is not asleep yet. Move time forward until it has had two quiet weeks.",
                        **self._sales(s)}
            ds, cid = sc.dataset(), s.org.config.id
            at, what, obj = next(e for e in sc._events(ds, 9, cid) if e[1] == "booking")
            t0 = time.perf_counter()
            await sc.run_event(s.org, at, what, obj, s.by_booking)
            s.week_cursor = 9
            wake = next((r for r in OrgEvolution(s.org).records() if r.kind == EvolutionKind.WAKE), None)
            out = {"simulated_now": _label(s.org.clock.now()), "enquiry_arrived": _label(datetime.fromisoformat(at)),
                   "woke": wake is not None, "headline": "A new enquiry arrived and Sales woke up." if wake else "Sales stayed asleep.",
                   "why": ("Sales was asleep and a new enquiry arrived, so it woke up. Its memory and settings were kept while it slept."
                           if wake else None), "engine_reason": wake.reason if wake else None, "elapsed_ms": round((time.perf_counter() - t0) * 1000)}
            out.update(self.view(s))
            out["sales"] = self._sales(s)
            return out

    async def start_grow(self, client: str, business: str) -> dict:
        """A private copy of one business that begins with only its coordinator. Work from the seeded story arrives step
        by step; each kind of helper is started by the engine's grow rule when its first piece of work shows up."""
        from .demo.story import story_for
        if business not in GROW_BUSINESSES:
            return {"status": "not_found", "detail": f"Growing from one cell is built for: {', '.join(GROW_BUSINESSES)}."}
        if (refusal := self._admit(client)) is not None:
            refusal["fallback"] = self.fallback(business)
            return refusal
        t0 = time.perf_counter()
        sid = secrets.token_urlsafe(12)
        path = self.dir / f"g-{sid}.db"
        org = bootstrap(load_company(business), path, grow=True)
        steps, run_step = story_for(org)
        now = self.clock()
        s = Session(id=sid, client=client, path=path, org=org, profile=load_profile(business, org.config), created=now, touched=now,
                    queue=[], by_booking={}, mode="grow", business=business, steps=list(steps), run_step=run_step)
        self.sessions[sid] = s
        out = self.grow_view(s)
        out.update(status="ok", started_in_ms=round((time.perf_counter() - t0) * 1000),
                   places={"in_use": len(self.sessions), "total": self.max_sessions},
                   how_it_works=["Only the coordinator is working. The other helper types are written down but not started.",
                                 "Press 'Next day of work' and the business's own synthetic work arrives in order.",
                                 "When a kind of work arrives that nobody does, the engine starts the helper for it and writes down why."])
        return out


    def grow_view(self, s: Session) -> dict:
        from .demo.story import KV_DONE
        from .shape import growth_story
        done = s.org.kv.get(s.org.config.id, KV_DONE, {}) or {}
        pending = [t for sid_, t in s.steps if sid_ not in done]
        return {"session": {"id": s.id, "mode": "start_from_one", "business": s.business, "simulated": True, "note": SIM_NOTE,
                            "expires_in_s": max(0, int(self.ttl_s - (self.clock() - s.touched)))},
                "team": self.team(s), "steps_done": len(done), "steps_total": len(s.steps), "next_step": pending[0] if pending else None,
                "growth": growth_story(s.org, s.profile)}


    async def grow_step(self, s: Session) -> dict:
        """Run the next day of the business's seeded story (the same steps as the main demo). Nothing here names a helper."""
        from .demo.story import KV_DONE
        async with s.lock:
            org = s.org
            done = dict(org.kv.get(org.config.id, KV_DONE, {}) or {})
            step = next(((sid_, t) for sid_, t in s.steps if sid_ not in done), None)
            if step is None:
                return {"finished": True, "detail": "That is all the work in this business's story.", **self.grow_view(s)}
            t0 = time.perf_counter()
            try:
                detail = await s.run_step(org, step[0])
            except Exception as e:  # later steps depend on earlier ones, as in the main demo
                return {"error": "step_failed", "step": step[0], "detail": f"{type(e).__name__}: {e}"}
            done[step[0]] = detail
            org.kv.set(org.config.id, KV_DONE, done)
            view = self.grow_view(s)
            new = [e for e in view["growth"]["events"] if e["id"] not in s.told]
            s.told.update(e["id"] for e in view["growth"]["events"])
            return {"step": step[0], "title": step[1], "what_happened": detail, "new_in_growth_story": new,
                    "elapsed_ms": round((time.perf_counter() - t0) * 1000), **view}


def _rejections(org) -> list[dict]:
    from .shape import build
    return build._owner_rejections(org)


GROW_BUSINESSES = ("biryani", "umrah")
