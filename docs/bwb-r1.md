# Mycelium — An AI Organism for SMB Operations

**BuildWithBold India 2026 — Round 1 Submission (29–30 Dec 2026)**
**Team:** [Team Name — TBD] `[verify]`

---

## 1. Problem

Indian cloud kitchens run on thin margins and messy settlement plumbing. Outlets take orders across Swiggy, Zomato, and direct channels while weekly payout sheets bundle base commissions, ad spends, packaging charges, GST, cancellations, and refunds. Small teams rarely reconcile every settlement line against POS logs, so skipped refunds, wrong commission slabs, and duplicate deductions leak cash every week.

Daily kitchen prep is just as brittle. Managers estimate rice, meat, and gravy quantities by habit, even though demand swings with rain, weekday office lunches, weekend families, India cricket matches, festivals, and Ramadan iftar rushes. Over-prepping spoils expensive ingredients; under-prepping causes peak-hour stockouts and drags down platform ratings.

Supplier procurement creates a third quiet leak. Buyers negotiate onions, basmati rice, and meat over WhatsApp and calls. When mandi rates fall, vendors rarely lower quotes unless someone tracks prices and pushes back. Vendor history, quality slips, and catering credit (`udhaar`) stay trapped in personal chats. Expanding across cities—or into Dubai—breaks this informal ops layer and adds strict data-residency rules.

---

## 2. Solution: Mycelium, the Organism

Mycelium joins a business as one generalist cell and grows into that company's operating shape.

- **One cell to specialists:** When workload splits into distinct clusters over consecutive windows, a cell splits into specialist children (live today: procurement splits into meat + staples). Seasonal cells hibernate off-season and wake on demand; merging back is designed as owner-approved and not yet live; cooldowns and hysteresis stop one odd week from reshuffling the org.
- **Per-capability autonomy dial:** Every capability runs at `SUGGEST` (cell drafts, human acts), `APPROVE` (cell acts after owner sign-off), or `AUTO` (cell acts and notifies). Fresh children start at `SUGGEST`, and the owner turns the dial up. When the owner rejects a cell's work on the same capability twice within 7 days, with reasons, its dial drops one level, never below `SUGGEST`. Cell types built to split (procurement here, hotels in our Umrah demo) are exempt for now: their rejections count as evidence for a split instead. Raising the dial automatically after a clean history is designed, not yet live.
- **Shared hivemind with residency partitions:** Cells share one memory partitioned into `GLOBAL`, `IN`, and `UAE`. Indian data stays in `IN`; Dubai data stays in `UAE`. Storage checks block cross-border reads, and only allowlisted numeric aggregates (revenue, order count, waste, rating) publish to `GLOBAL`.
- **Human-touch lines in code:** High-risk boundaries live inside `PolicyGuard`, not prompts. Refunds of INR 2,000+ and supplier commitments of INR 50,000+ need owner approval. Pricing, staff, food safety, and UAE tax filings stay human-only; trusted `udhaar` clients cannot be auto-chased.
- **World Engine and independent Referee:** Cells test consequential calls in a simulator fed real local signals (weather, Ramadan/festivals, cricket) plus mandi prices that are assumed for now, rather than pure LLM role-play. An independent Referee pre-registers predictions and scores a seasonal-naive baseline (standing in for an LLM today) versus the simulator against held-out outcomes.

---

## 3. Architecture Sketch

```text
                  +-------------------------------------+
                  |      Glass Box UI (React/Vite)      |
                  | Org Graph | Dials | Ledger | Replay |
                  +------------------+------------------+
                                     | HTTP (polling)
                  +------------------v------------------+
                  |          FastAPI + EventBus         |
                  +----+-------------+-------------+----+
                       |             |             |
         +-------------v---+   +-----v-----+   +---v---------------+
         |  Orchestrator   |   |  Router   |   |  Decision Ledger  |
         | & Worker Cells  +---> (Baseline |   |  & Cost Ledger    |
         +--------+--------+   | vs World) |   +---------+---------+
                  |            +-----+-----+             |
                  | propose          |                   | score
         +--------v--------+   +-----v-----------+   +---v---------+
         |   PolicyGuard   |   |  World Engine   |   |   Referee   |
         | (Dials & Lines) |   | (Real Signals + |   | (Pre-reg vs |
         +--------+--------+   |  Segment Sim)   |   | GroundTruth)|
                  |            +-----------------+   +-------------+
         +--------v--------------------------------------+
         |     Hivemind (SQLite, IN / UAE / GLOBAL)      |
         +-----------------------------------------------+
```

- **Cells & Orchestrator:** Role-typed agents (`orchestrator`, `dept_head`, `worker`, `council`, `front_desk`) that propose actions without running side effects directly.
- **PolicyGuard:** Runtime gate checking cell status, capabilities, residency, human-touch lines, and dials before execution.
- **Hivemind:** Swappable SQLite + FTS5 store enforcing `IN`/`UAE`/`GLOBAL` isolation, contradiction checks, immutable superseding facts, and evidence links.
- **EventBus:** Persisted, sequence-numbered log (`sim_time` + `wall_time`) powering live updates and timeline replay.
- **Decision ledger:** Immutable record linking each proposal to rationale, memory trace, policy verdict, predictions, outcome, and token cost.
- **World Engine:** Segment Monte Carlo simulator driven by local signals, returning predicted outcomes, confidence, and driver provenance.
- **Router:** Selects the seasonal-naive baseline (standing in for an LLM) or World Engine per decision type (`llm_only`, `shadow`, `world_primary`) using hysteresis and bounded exploration.
- **Referee:** Enforces pre-registration and scores the baseline vs World Engine against isolated held-out outcomes.
- **Glass box:** Web UI showing org graph, editable dials, approve/reject queue, evidence traces, predictions, timeline, and cost meter.

---

## 4. What Already Works Today

Our v0 interfaces are signed off and frozen (`docs/interfaces-v0.md`, typed Pydantic models and `Protocol` stubs in `backend/mycelium/contracts/`, tag `interfaces-v0`), and the backend passes **244 tests**.

- **SYNTHETIC seed company:** **Dum & Co. Biryani** is explicitly labelled **SYNTHETIC** in config and UI (four Hyderabad outlets plus one Dubai Karama outlet).
- **Payout Reconciler:** Audits a synthetic week of orders and Swiggy/Zomato payouts with five planted discrepancy types. Findings match the hidden answer key exactly; a test enforces that the cell never reads that key. Reconciliation runs `AUTO`, disputes pause at `PolicyGuard` (`refund_over_2k` plus dial), and approval executes to a simulated outbox with full memory traces.
- **Prep Forecaster:** Calls `WorldEngine.simulate()` and proposes prep between p50 and p90 (~0.6 confidence). It starts at `SUGGEST` for the kitchen manager; flipping to `AUTO` lets the cell write the prep plan itself.
- **World Engine v0 & driver honesty:** Uses a segment Monte Carlo demand model. **REAL drivers:** Open-Meteo weather (Hyderabad, Dubai), curated festival/Ramadan calendar, and India cricket fixtures. **ASSUMED drivers:** onion and rice mandi prices (labelled `ASSUMED` until a `data.gov.in` key is added). Tested against a separate held-out negative-binomial generator that cannot import the World Engine (enforced by test), recording 11–17% MAPE.
- **Procurement Haggler + first live SPLIT:** The Haggler counters synthetic supplier quotes against the best earlier quote and drafts the message (LLM calls are stubbed for now, but their estimated tokens and cost already flow into the cost meter). When premium meat suppliers start quoting, the grade-blind generalist keeps under-offering and the simulated owner overrides 38% of its meat proposals. Rule `split.v1` then fires and records an `EvolutionRecord`: tasks 53 ≥ 40, clusters meat 55% / staples 45% sustained over two weeks, override rate up 38 pts, gain/cost 2.5 ≥ 1.5, under the cell cap, outside the cooldown. The Haggler becomes a dept head with *meat* and *staples* specialists that start at `SUGGEST`. The next week's override rate is 0%. The split survives a restart and can be reverted.
- **Referee scoreboard and Router:** Pre-registration is enforced: an outcome without a prior logged prediction is refused, and only allowed outcome sources count. In a 14-day backtest across 5 outlets the calibrated World Engine is slightly closer than a seasonal-naive baseline (MAE 55.6 vs 57.2 portions, n=68), but it wins only 56% of paired days, under the Router's 60% promotion bar. So the baseline still sets the prep number and the card says why. The baseline is a stand-in for an LLM, not a real model.
- **Shared memory that changes an answer:** Order rows carry no refund reason. Ratings Sleuth reads support tickets and writes the causes to the Hivemind; the Payout Reconciler reads them to claim platform-fault refunds. On the demo week it catches 14 of 14 planted discrepancies with shared memory and 10 of 14 with private memory (synthetic data built to need sharing; `docs/contextcon-evidence.md`).
- **Pricing what-if:** `POST /api/whatif` simulates a menu price change per segment, with assumed and labelled elasticities and confidence that falls as the change grows. Example: chicken dum +10% at Banjara Hills gives −10.5% portions and +INR 869/day gross margin at confidence 0.41. It has its own separate held-out ground-truth response, and the gap between the two is something the Referee can catch.
- **Persistent Hivemind & Glass box:** SQLite enforces `IN`/`UAE` residency and the Dubai-to-`GLOBAL` numeric aggregate allowlist. Event, decision, and cost ledgers survive restarts (verified live: 78 events). The FastAPI + Vite/React UI works on desktop and phone, showing the org graph, dials, Approve/Reject ledger with traces, prediction cards, timeline, and cost meter.

---

## 5. Plan: R2 and R3

**Already built ahead of plan:** Council debate with cited evidence, the other three workers (catering `udhaar`, ratings, Dubai compliance), the Dubai federation proposal, and the Router side-by-side.

**Round 2 (31 Dec–3 Jan — working link + repo):**
- Public working link and a clean setup from the repo.
- Switch LLM drafts from the stub to live calls, so the cost meter shows real spend and the Referee compares the World Engine with a real model.

**Round 3 (5–7 Jan):**
- **Referee in the loop:** Score live decisions (not only backtests) as outcomes arrive, and let the Router promote or demote the World Engine from that score.
- Validate with one real business: replace one synthetic data feed with an owner's export.

---

## 6. Why It's Different

- **Two independent axes (split vs control):** Most frameworks bundle specialisation with autonomy. Mycelium separates Axis 1 (differentiation: how many cells exist) from Axis 2 (control: who executes). New children start at `SUGGEST`, and gain autonomy only when the owner grants it. In cell types not built to split, repeated owner rejections take a level away. Federation shifts control without losing global aggregates.
- **Glass box, not black box:** Every decision links to memory evidence, `PolicyGuard` checks, predictions, outcomes, and token cost. Every restructure logs its rule thresholds, and a split can be reverted.
- **Honest simulation:** Pure LLM role-play drifts into circular guesses. Mycelium calibrates on real local signals, labels synthetic entities and assumed drivers openly, isolates held-out ground truth via import tests, and scores predictors through an independent Referee.

---

## 7. Team

- **Minhaj** — [Full name, IIT Patna, 3rd-year CSE, email/GitHub] `[verify]` — Architecture, World Engine, Router, Referee.
- **Teammate 2 (friend-a)** — [Full name, college/year, GitHub `aayan873`, email] `[verify]` — Agent layer, Hivemind, interface co-design.
- **Teammate 3 (TBD)** — [Full name, college/year, role: Glass box UI, pitch, demo video] `[verify]`.
