# Mycelium copy deck (v2, tone pivot 23 Dec)

This is the single source for on-screen words. Tone and rules are in `brand/BRIEF.md`. Every number here is checked against `docs/contextcon-evidence.md`, `docs/demo-script.md` or the code. Don't invent new ones. Anywhere a number appears, a synthetic label must sit nearby.
Notation: `«hl»word«/hl»` = lime highlighter swipe. `✎ ...` = a Kalam margin note or doodle label. `[FACE]` / `[VOICE]` = slots for Minhaj.

---

## 1. Landing page (paper theme first; dark is the alternate)

**Nav:** mycelium · How it grows · Who's in charge · Proof · What it's bad at · `Watch the demo`

**Hero**
- Eyebrow: AI OPS FOR SMALL BUSINESSES · INDIA ↔ GULF
- H1: Your new hire is a «hl»fungus«/hl».
- Sub: One AI cell joins your business, then grows the team you actually need. It shows its working. Say no twice and it takes the hint.
- CTAs: `Watch it grow (3 min)` · `Read the receipts`
- ✎ next to the doodle: "me, day one" (the root cell) · "pretend biryani empire, real code ↓"

**Problem: "Where the money leaks"**
- H2: Small businesses don't lose money in one big way. They lose it in five boring ones.
- 1 Delivery apps pay out short, and nobody checks the refund line. ✎ "₹29.80 here, ₹29.80 there"
- 2 Suppliers quote a different price every Tuesday.
- 3 Prep is guessed, so you either waste biryani or run out by 9 pm.
- 4 Credit (udhaar) lives in a notebook and someone's memory.
- 5 A one-star review hides the actual reason a refund happened.
- Aside: A five-outlet kitchen can't hire an analyst for each of these. And one chatbot that forgets everything shouldn't be trusted to act alone.

**How it grows: three moves, all real biology (sort of)**
- H2: It grows like a fungus. On purpose.
- SPLIT: "When one cell gets swamped, it does what any healthy organism does: it splits in two." Rule: the owner overrode the generalist buyer's meat offers 38% of the time, so it split into a meat buyer and a staples buyer. ✎ "mitosis, but for procurement"
- FEDERATE: "The fungus respects borders." The Dubai outlet's data stays in the UAE partition; a local cell is proposed and the owner approves. ✎ "visa not required"
- HIBERNATE: "No layoffs. Just naps." After Eid, the Umrah sales cell goes dormant and wakes when the season does. ✎ "zzz"
- Small print: Every change appears on a live org chart with its reason. A split can be reverted.

**Who's in charge: you**
- H2: You hand over trust one job at a time.
- Points:
  - Every job has a dial: suggest → approve → auto. Only you turn it up.
  - Say no twice (with a reason) and it takes the hint: the dial drops a level.
  - Some lines are hard-coded. «hl»It will never chase your auntie for money.«/hl» (udhaar reminders to family clients stay human-only.) ✎ "we checked. twice."
  - Every decision exports its "why": rows, rules, memory reads.
- Dials (match backend/mycelium/seed/company.json): `payout.reconcile` auto · `payout.raise_dispute` approve · `prep.set_quantities` suggest · `procurement.counter_offer` suggest · `udhaar.send_reminder · family` human only ✎ "nope"

**Proof: "The receipts" (synthetic, and proud of it)**
- H2: The ratings cell gossips with the payouts cell. Turns out gossip finds short payouts.
- Big number: 115/139 → 139/139
- Caption: planted short payouts caught across 12 synthetic weeks. Same inputs, on SQLite and on Meko search plus our sidecar.
- Stats: 295/365 → 365/365 over 30 synthetic weeks · +0.17% estimated tokens (demo week) to share memory: we don't claim savings · ₹2,641 in drafted disputes in the synthetic demo week, each linked to its evidence.
- ✎ "pretend biryani empire. real code. 245 tests."

**Demo mock caption:** It shows its working. Like a maths exam, but useful.

**What it's bad at (yet)**
- H2: Things it's bad at. We'd rather tell you first.
- Our crystal ball is on probation. The World Engine beats a simple seasonal baseline on 56% of 68 held-out outlet-days. It needs 60% to get the keys, so it runs in shadow.
- AI text calls are stubbed in the demo, so costs are estimates.
- Disputes go to a simulated outbox. Nobody at a delivery app is reading them (yet).
- Mandi prices are assumed without a data.gov.in key.
- Next: live model calls, the Referee in the loop, one real business's export.

**Footer:** It grows on you. · ✎ "no mushrooms were harmed" · Synthetic demo data. Built for BuildWithBold, ContextCon and the Dubai Create AI Agents championship.

---

## 2. Decks (one source: `brand/deck/slides.html`)
Rule: one idea, one number, one joke per slide. The claim is the title. Small print carries the honesty.

1. **Title:** Your new hire is a «hl»fungus«/hl». · sub: Mycelium, the AI team that grows inside your business. · ✎ "(a very organised one)"
2. **Problem:** Small businesses lose money in five boring ways. · the 5 leaks as doodled icons · footer: "A five-outlet kitchen, four in Hyderabad and one in Dubai. Synthetic, but painfully familiar."
3. **Idea:** Hire one AI. It grows the team. · split / federate / hibernate doodles · "mitosis, but for procurement" · "the fungus respects borders" · "no layoffs, just naps" · small: a split can be reverted.
4. **Glass box:** It shows its working. · real screenshot with rough circle + arrow · big: 16 · "evidence items behind one ₹29.80 dispute (synthetic)" · ✎ "like a maths exam, but useful"
5. **Control:** You hand over trust one job at a time. · dials · ✎ on udhaar row: "never chases your auntie. hard-coded." · small: say no twice and the dial drops; only you turn it up.
6. **Split proof:** Swamped? Split. · 38% → 0 · "owner overrides on meat offers, before → after the split (synthetic)" · small: rule split.v1 checked its conditions first; gain-to-cost 2.5.
7. **Residency (Dubai):** The fungus respects borders. · map doodle IN / UAE / GLOBAL partitions · Dubai gets its own prep forecaster; the compliance cell was there from day one. · small: designed for data-residency rules like the UAE PDPL; we don't claim certification.
8. **Shared memory:** Gossip finds short payouts. · 115/139 → 139/139 · "12 synthetic weeks, data built so sharing matters" · small: demo week +0.17% estimated tokens.
9. **(ContextCon) Who read whose memory:** Every read is a receipt. · 30 cross-cell reads · reconciler recall 10/14 → 14/14 · tokens 52,064 → 52,155 (estimated) · Meko search plus our sidecar.
10. **Architecture:** One organism, many cells. · hand-drawn architecture (Orchestrator, cells, PolicyGuard, Hivemind IN/UAE/GLOBAL, EventBus, ledger, World Engine, Router, Referee) · ✎ arrows labelled with verbs.
11. **Honest limits:** Our crystal ball is on probation. · 56% vs a 60% bar · "68 held-out outlet-days (14 days × 5 outlets), against a simple seasonal baseline, not an AI model" · small: AI text calls stubbed, disputes go to a simulated outbox, mandi prices assumed.
12. **Business:** Pay for the cells you use. · pricing to be tested in pilots (no invented numbers) · ✎ "naps are free"
13. **Next + team:** What grows next. · live model calls · Referee in the loop · one real business · [TEAM] slot
14. **Close:** wordmark · "It doesn't replace your staff with one big bot. It grows the team your business needs, shows its working, and gives control back when you say no." · «hl»It grows on you.«/hl»

Deck sets: Dubai = 1,2,3,4,5,6,7,8,10,11,12,14 (12) · BuildWithBold = 1,2,3,4,5,6,8,10,13,14 (10) · ContextCon = 1,3,4,8,9,10,11,14 (8).

---

## 3. Sting (27 s): see the job brief to the video worker; the lines are in BRIEF.md.

---

## 4. Demo edit captions (replace the recorder's captions; keep their numbers)
Chapter notes (✎, hand-written) · caption (Geist, burned in).

**demo-3min**
- 0 · ✎ "meet the fungus" · "Mycelium: one AI cell that grows into the team a small business needs. (Synthetic biryani brand, real code.)"
- 20 · ✎ "day one: payouts" · "First job: check delivery payouts. Every decision links to the exact rows behind it."
- 50 · ✎ "swamped → split" · "The buyer got overruled on meat too often, so rule split.v1 checked its conditions and split it in two. Reason logged; it can be reverted."
- 85 · ✎ "crystal ball, on probation" · "The World Engine forecasts prep, but runs in shadow until it beats the baseline. It doesn't yet."
- 115 · ✎ "hard-coded no" · "Some lines stay human: it never chases family clients for udhaar."
- 145 · ✎ "respects borders" · "Dubai data stays in the UAE. The organism proposes a local cell; the owner approves."
- 170 · ✎ "itemised bill" · "Every call is metered (estimates; AI calls are stubbed in the demo)."
**demo-5min** adds:
- 50 · ✎ "the committee" · "Council: finance, kitchen and procurement argue a price change. Dissent is kept on record."
- 155 · ✎ "what if…" · "What-if runs a change on the World Engine. Nothing is written."
- 175 · ✎ "the referee" · "An independent referee scores held-out days. Right now: a tie with the naive baseline."
- 255 · ✎ "new host" · "Second seed: Noor Umrah Tours. Same core engine, its own cells: split, hibernate, wake."
- 290 · ✎ "itemised bill" · same as 3min/170.

---

## 5. KitBreeze 90 s (LinkedIn, Minhaj on camera; posts himself; no prize talk)
- 0:00–0:07 [FACE] "Delivery apps took a refund out of a biryani kitchen's payout. Nobody noticed. Something did." ✎ caption hook: "₹29.80. gone."
- 0:07–0:20 [FACE] "I built Mycelium. It's an AI that joins a business as one cell, then grows the team it needs. Think less 'chatbot', more 'very organised fungus'. Everything you'll see is a synthetic business, real code."
- 0:20–0:40 [VOICE] over ledger: "Day one it checks payouts. Every claim links to its evidence, the rows, the rules and the memory it read."
- 0:40–0:58 [VOICE] over split: "When the buyer got overruled on meat too often, it split itself into a meat buyer and a staples buyer. Mitosis, but for procurement."
- 0:58–1:12 [VOICE] over dials: "You hand over trust one job at a time. Say no twice and it backs off. And it will never chase your auntie for money. That's hard-coded."
- 1:12–1:30 [FACE] "It shows its working and gives control back when you say no. Mycelium. It grows on you." CTA caption: "comment 'spore' and I'll send the demo"
