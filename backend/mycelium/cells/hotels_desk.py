"""Hotels Desk: negotiates room blocks in Makkah and Madinah, and (on the Saudi side) builds rooming plans.

Two kinds of task:

``hotels.quote`` (payload ``{quote_memory_id, city, band}``): one hotel quote in ``dept:ops``. The cell looks at
earlier quotes and drafts a counter a little under the best earlier price. Counters reach a hotel, so they are
owner-gated by the dial (SUGGEST at start) and by the ``hotel_commit_10l`` human-touch line.

``hotels.rooming_list`` (payload ``{manifest_memory_id, manifest_id, group_id, city, branch_id}``): confirm the rooming list for a group
arriving in Saudi Arabia. The manifest (pilgrim names, passports, medical needs) is SA-resident in
``branch:makkah-ops``. An India-hosted desk cannot read it: it proposes blind and PolicyGuard DENIES the decision
(cross-residency). That is what federate.v1 notices; after the owner approves, a local clone inside the Saudi
partition reads the manifest, proposes the rooming plan and a special-assistance note (always a person's job,
seed line ``special_assistance_human_only``). Decisions carry counts, never names or passport numbers.

Scope is read from the capabilities, so a SPLIT only has to hand out new capabilities:
  * generalist:  ``hotels.negotiate_block``          compares across Makkah AND Madinah, ignores distance band
  * specialist:  ``hotels.negotiate_block.<city>``   only that city, compares by city + distance band
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from decimal import Decimal

from .. import llm
from ..contracts.cell import Task
from ..contracts.common import Currency, Money, Residency, new_id
from ..contracts.decision import DecisionRecord, ProposedAction
from ..contracts.hivemind import MemoryItem, Modality
from ..domain.umrah import (ASSIST_CAPABILITY, CITIES, COUNTER_DECISION_TYPE, HOTEL_QUOTE_KIND, NEGOTIATE_CAPABILITY,
                            PARTITION_OPS, PARTITION_SA, ROOMING_CAPABILITY, SAR_TO_INR)
from .base import BaseCell

COUNTER_UNDER_BEST = 0.97
LOOKBACK_DAYS = 28
MAX_EVIDENCE = 5
ROOM_CAPACITY = 4


def scope_of(capabilities: list[str]) -> tuple[str, ...]:
    """Cities this desk covers; empty tuple = generalist (everything, band-blind)."""
    if NEGOTIATE_CAPABILITY in capabilities:
        return ()
    return tuple(c.rsplit(".", 1)[1] for c in capabilities
                 if c.startswith(NEGOTIATE_CAPABILITY + ".") and c.rsplit(".", 1)[1] in CITIES)


def cap_for(capabilities: list[str], base: str, city: str) -> str:
    return base if base in capabilities else f"{base}.{city}"


def plan_rooms(pilgrims: list[dict]) -> list[dict]:
    """Pure: keep families together, ROOM_CAPACITY to a room."""
    fams: dict[str, list[int]] = {}
    for i, p in enumerate(pilgrims):
        fams.setdefault(p["family_id"], []).append(i)
    rooms: list[dict] = []
    for fam, idx in sorted(fams.items()):
        for k in range(0, len(idx), ROOM_CAPACITY):
            rooms.append({"room": len(rooms) + 1, "family_id": fam, "pilgrim_refs": [f"p{i}" for i in idx[k:k + ROOM_CAPACITY]]})
    return rooms


class HotelsDesk(BaseCell):
    kind = "hotels_desk"
    splittable = True
    task_prefixes = ("hotels.",)

    @property
    def _local_sa(self) -> bool:
        return self.cell.partition_id == PARTITION_SA

    def accepts(self, task: Task) -> bool:
        if self.cell.partition_id.startswith("branch:"):  # a local clone only does branch work
            return task.kind.startswith("hotels.rooming")
        scope = scope_of(self.cell.capabilities)
        if not scope:
            return True
        city = task.payload.get("city")
        return city in scope if city else False

    async def handle(self, task: Task, ctx) -> list[DecisionRecord]:
        if task.kind.startswith("hotels.rooming"):
            return await self._rooming(task, ctx)
        return await self._quote(task, ctx)

    # ---- hotel quotes -------------------------------------------------------------------------------
    async def _quote(self, task: Task, ctx) -> list[DecisionRecord]:
        qmem = ctx.hivemind.read(task.payload["quote_memory_id"], PARTITION_OPS)
        q = json.loads(qmem.content)
        scope = scope_of(self.cell.capabilities)
        band_aware = bool(scope)
        quoted_at = datetime.fromisoformat(q["quoted_at"])

        refs = []
        for m in ctx.hivemind.query("", PARTITION_OPS, partitions=[PARTITION_OPS], kinds=[HOTEL_QUOTE_KIND], k=2000,
                                    company_id=ctx.company_id):
            r = json.loads(m.content)
            if m.id == qmem.id:
                continue
            if band_aware and (r["city"] != q["city"] or r["band"] != q["band"]):
                continue
            t = datetime.fromisoformat(r["quoted_at"])
            if quoted_at - timedelta(days=LOOKBACK_DAYS) <= t < quoted_at:  # no peeking at later quotes
                refs.append((r["rate_sar"], m.id, r))
        refs.sort(key=lambda x: x[0])

        quote_rate = float(q["rate_sar"])
        if refs:
            best = refs[0][0]
            counter = round(min(quote_rate, best * COUNTER_UNDER_BEST), 1)
        else:
            best, counter = None, quote_rate  # nothing to compare with yet: accept and start remembering
        accept = counter >= quote_rate
        nights_total = q["rooms"] * q["nights"]
        saving_inr = round((quote_rate - counter) * nights_total * SAR_TO_INR, 2)
        basis = "city+distance band" if band_aware else "all hotels (Makkah and Madinah)"

        ref_lines = "\n".join(f"- {r['vendor_name']} {r['city']} band {r['band']} SAR {p}/room-night on {r['quoted_at'][:10]}"
                              for p, _, r in refs[:20])
        prompt = (f"You negotiate Umrah room blocks for a Hyderabad tour operator. Scope: "
                  f"{', '.join(scope) or 'Makkah and Madinah'}. Compare by {basis}.\nQuote: {q['vendor_name']} "
                  f"({q['city']}, band {q['band']}) offers {q['rooms']} rooms x {q['nights']} nights at SAR "
                  f"{quote_rate}/room-night.\nEarlier quotes:\n{ref_lines or '(none)'}\nDraft a short counter in English.")
        if accept:
            fallback = (f"Dear {q['vendor_name']}, thank you. We accept SAR {quote_rate} per room-night for "
                        f"{q['rooms']} rooms x {q['nights']} nights. Please send the contract.")
        else:
            fallback = (f"Dear {q['vendor_name']}, thank you for SAR {quote_rate} per room-night for {q['rooms']} rooms x "
                        f"{q['nights']} nights. We hold recent offers near SAR {best}. Can you do SAR {counter}? "
                        f"We can confirm the block this week.")
        rec_id = new_id("dec")
        res = llm.complete(ctx, purpose="hotels.draft", prompt=prompt, fallback=fallback, decision_id=rec_id)

        cap = cap_for(self.cell.capabilities, NEGOTIATE_CAPABILITY, q["city"])
        total = Decimal(str(round(counter * nights_total * SAR_TO_INR, 2)))
        why = (f"accept: SAR {quote_rate} is at or under the best earlier {basis} rate" if accept else
               f"counter SAR {counter} = 3% under best earlier {basis} rate SAR {best} ({len(refs)} earlier quotes); "
               f"saves ~INR {saving_inr:,.0f}")
        return [DecisionRecord(
            id=rec_id, company_id=ctx.company_id, cell_id=self.cell.id, partition_id=PARTITION_OPS,
            decision_type=COUNTER_DECISION_TYPE, capability=cap,
            proposed_action=ProposedAction(
                kind="hotel.accept_quote" if accept else "hotel.send_counter_offer", capability=cap,
                params={"quote_id": q["quote_id"], "vendor_id": q["vendor_id"], "vendor_name": q["vendor_name"],
                        "city": q["city"], "band": q["band"], "cluster": q["city"], "rooms": q["rooms"],
                        "nights": q["nights"], "quote_rate_sar": quote_rate, "counter_rate_sar": counter,
                        "reference_rate_sar": best, "reference_basis": basis, "reference_count": len(refs),
                        "est_saving_inr": saving_inr, "llm_stub": res.stub},
                amount=Money(amount=total, currency=Currency.INR), target_partition=PARTITION_OPS,
                external_facing=True, reversible=True, tags=["hotels"], draft=res.text),
            rationale=why, evidence_memory_ids=[qmem.id] + [mid for _, mid, _ in refs[:MAX_EVIDENCE]],
            token_cost=res.tokens_in + res.tokens_out, cost_usd=res.cost_usd,
            reward_estimate={"margin": saving_inr}, created_at=ctx.now())]

    # ---- rooming lists (Saudi side) -----------------------------------------------------------------
    async def _rooming(self, task: Task, ctx) -> list[DecisionRecord]:
        city = task.payload.get("city", "makkah")
        branch = f"branch:{task.payload.get('branch_id', 'makkah-ops')}"
        cap = cap_for(self.cell.capabilities, ROOMING_CAPABILITY, city)
        group = task.payload.get("group_id", "?")
        if not self._local_sa:
            # blind proposal: this cell may not read SA data, so it proposes without it. PolicyGuard denies.
            return [DecisionRecord(
                id=new_id("dec"), company_id=ctx.company_id, cell_id=self.cell.id, partition_id=self.cell.partition_id,
                decision_type="hotels.rooming", capability=cap,
                proposed_action=ProposedAction(
                    kind="hotel.confirm_rooming", capability=cap, target_partition=branch, external_facing=False,
                    reversible=True, tags=["hotels"],
                    params={"manifest_id": task.payload.get("manifest_id"), "group_id": group, "city": city,
                            "cluster": city}),
                rationale=(f"Rooming list for {group} in {city.title()} has to be confirmed against the Saudi "
                           f"manifest, which lives in {branch} (SA). This cell is hosted in India and cannot read it, "
                           f"so it can only propose; PolicyGuard decides."),
                evidence_memory_ids=[], created_at=ctx.now())]

        mem = ctx.hivemind.read(task.payload["manifest_memory_id"], self.cell.partition_id)
        man = json.loads(mem.content)
        pilgrims = man["pilgrims"]
        rooms = plan_rooms(pilgrims)
        needy = [i for i, p in enumerate(pilgrims) if p["needs"] or p["age"] >= 70]
        need_counts: dict[str, int] = {}
        for i in needy:
            for n in pilgrims[i]["needs"] or ["age_70_plus"]:
                need_counts[n] = need_counts.get(n, 0) + 1
        out = [DecisionRecord(
            id=new_id("dec"), company_id=ctx.company_id, cell_id=self.cell.id, partition_id=self.cell.partition_id,
            decision_type="hotels.rooming", capability=cap,
            proposed_action=ProposedAction(
                kind="hotel.confirm_rooming", capability=cap, target_partition=self.cell.partition_id,
                external_facing=False, reversible=True, tags=["hotels"],
                params={"manifest_id": man["manifest_id"], "group_id": man["group_id"], "city": city,
                        "cluster": city, "pilgrims": len(pilgrims), "rooms": rooms}),
            rationale=(f"{len(pilgrims)} pilgrims of {man['group_id']} in {len(rooms)} rooms of up to "
                       f"{ROOM_CAPACITY}, families kept together (hotel {man['hotel_id']})."),
            evidence_memory_ids=[mem.id], created_at=ctx.now(), reward_estimate={"customer": 1.0})]
        if needy:
            acap = cap_for(self.cell.capabilities, ASSIST_CAPABILITY, city)
            out.append(DecisionRecord(
                id=new_id("dec"), company_id=ctx.company_id, cell_id=self.cell.id, partition_id=self.cell.partition_id,
                decision_type="hotels.assistance", capability=acap,
                proposed_action=ProposedAction(
                    kind="hotel.request_special_assistance", capability=acap, target_partition=self.cell.partition_id,
                    external_facing=True, reversible=True, tags=["hotels", "special_assistance"],
                    params={"manifest_id": man["manifest_id"], "group_id": man["group_id"], "cluster": city,
                            "pilgrims_needing_assistance": len(needy), "needs": need_counts},
                    draft=(f"{len(needy)} pilgrim(s) of {man['group_id']} need special assistance on arrival "
                           f"({', '.join(f'{k} x{v}' for k, v in sorted(need_counts.items()))}). A coordinator must "
                           f"call the hotel and the Haram assistance desk before arrival.")),
                rationale=(f"{len(needy)} of {len(pilgrims)} pilgrims are elderly or have medical needs. Special "
                           f"assistance is always handled by a person; this is only the briefing note."),
                evidence_memory_ids=[mem.id], created_at=ctx.now(), reward_estimate={"compliance": 1.0}))
        return out

    async def apply(self, decision: DecisionRecord, ctx) -> dict:
        p = decision.proposed_action
        sa = decision.partition_id == PARTITION_SA
        if p.kind == "hotel.confirm_rooming":
            kind, content, modality = "rooming_plan", json.dumps(p.params, sort_keys=True), Modality.TABLE
        elif p.kind == "hotel.request_special_assistance":
            kind, content, modality = "assistance_note", p.draft or "", Modality.TEXT
        else:
            kind, content, modality = "hotel_message", p.draft or "", Modality.TEXT
        msg = MemoryItem(
            id=new_id("mem"), company_id=decision.company_id, partition_id=decision.partition_id,
            residency=Residency.SA if sa else Residency.IN, modality=modality, kind=kind, content=content,
            metadata={"decision_id": decision.id, "vendor_id": p.params.get("vendor_id"),
                      "counter_rate_sar": p.params.get("counter_rate_sar"), "outbox": "simulated"},
            source_ref=f"cell:{self.cell.id}", author_cell_id=self.cell.id, created_at=ctx.now())
        ctx.hivemind.write(msg, self.cell.id)
        ctx.hivemind.link(decision.id, [msg.id])
        return {"memory_id": msg.id, "outbox": "simulated"}
