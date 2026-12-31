# Mycelium — Devpost Submission Draft (Zyrelyx)

## Project Name
Mycelium

## Tagline (58 / 60 chars)
An AI org that grows specialists with code-enforced limits

## Team, Contact & Links
- **Team:** DuaLarpa (2 members)
- **Team members:** Minhaj and Aayan Tejani; full names `[verify]`
- **Contact:** `[verify]`
- **Source repository:** https://github.com/ouroboros-labs45/mycelium (confirm the release branch is available to judges)
- **Live demo URL:** `[verify]`
- **Walkthrough video URL:** `[verify]`

---

## First-minute demo

Choose Furniture maker and click Suggest a team. Show the three source phrases. Select only Delivery, rename it Dispatch and create the team. One request waits for the owner. Then try the repair workshop. Three requests create two desks. Add a new kind of work and watch the team change without picking a new industry. Custom actions always need a human.

As a separate example, open `?view=classic`. A kitchen received ₹431.44 on an order due ₹461.24. Open the fee calculation and review the draft in a simulated outbox. Then use **Check a CSV** to compare a different pair of order and commission files locally. The browser checker does not transmit them.

The synthetic examples demonstrate provenance and control. Across three generated payout weeks, joining the same tickets by order ID and sharing them through memory both found 32 of 32 planted cases. A grade-aware generalist beat the historical adaptive buyer on simulated rejections. Imported quotes now check grade from the start. See [methods and limits](../../docs/product-review.md).

## What it does

A repair workshop needs to coordinate inspections and dispatch. A design studio needs artwork approval, print production and invoice follow-up. The people involved are different, but both teams need to route work, keep evidence and decide who can approve an action. Mycelium starts with one coordinator and builds the team from incoming requests.

Mycelium is a glass-box AI operating system modelled as an organism of typed, role-specific cells. **It starts small and grows specialists when the work demands it.**

- **Two independent axes of change:** Structure (splitting generalists into specialists, hibernating idle seasonal cells) is strictly separated from authority (per-cell, per-capability autonomy dials: `SUGGEST`, `APPROVE`, `AUTO`). Fresh specialist children always start at `SUGGEST`; only the owner turns a dial up.
- **Hard red lines in executable code:** `PolicyGuard` evaluates every proposed decision before any side effect. Built-in lines (irreversible external actions, staff decisions, food safety) and company lines (such as never chasing family catering clients for credit, or keeping tax filings and pricing human-only) run in Python, never inside prompts.
- **Shared memory with logical country partitions:** All cells share one append-only Hivemind partitioned by jurisdiction (`IN`, `UAE`, `SA`, `GLOBAL`). Cross-cell reads let one cell reuse another cell's findings inside the same jurisdiction, while blocking cross-border leaks and exposing every read in the UI.
- **Calibrated simulation scored by an independent Referee:** Quantitative prep and pricing decisions are tested in a Monte Carlo **World Engine** fed real local weather, Ramadan/festival, and cricket signals. An independent **Referee** pre-registers predictions and scores them against an isolated held-out generator; a **Router** promotes the simulator only when it earns a 60% paired win rate.
- **One engine, different teams.** A named request creates or reuses a review desk. Typed records such as invoices and supplier quotes activate dedicated tools. The same organization can combine both. The restaurant and travel simulations show advanced specialist workflows.

---

## How we built it

- **Typed contracts first (`backend/mycelium/contracts/`):** Every boundary—`Cell`, `CompanyConfig`, `DecisionRecord`, `EvolutionRecord`, `MemoryItem`, `Event`, `CouncilSession`, `PolicyVerdict`, `SimulationResult`, `Scoreboard`—is a frozen Pydantic v2 model (`frozen=True, extra="forbid"`) paired with `@runtime_checkable` `typing.Protocol` interfaces. Money uses Python `Decimal` so reconciliation and UAE VAT 201 math stay exact with zero LLM tokens.
- **Single-process, restart-safe core (`runtime/`, `cells/`, `store/`):** One Python 3.12 / FastAPI process backs the entire organism on WAL-mode SQLite (FTS5 search, ordered event log, decision ledger, cost meter, `memory_reads` audit log). Cells implement `handle(task, ctx) -> list[DecisionRecord]` and never execute external actions directly; `Organism.execute()` gates everything through `PolicyGuard`, and `Organism.approve()` re-checks `PolicyGuard` and active cell state so stale approvals cannot fire.
- **Swappable Hivemind (`store/sqlite.py`, `store/meko.py`, `store/meko_local.py`):** Defaults to SQLite and supports **Meko** via `MYCELIUM_HIVEMIND=meko`, mapping each residency to its own Meko datapack (`in`, `uae`, `sa`, `global`), using Meko Knowledge Base for platform contract clauses, and pairing Meko with a SQLite sidecar for newest-N listings, evidence graph edges, and hybrid exact-term retrieval.
- **Rule-driven evolution engine (`evolution/`):** `split.v1`, `retire.v1`/hibernate, `wake.v1`, `federate.v1`, and `reclaim.v1` evaluate explicit numerical thresholds with hysteresis and cooldowns, producing auditable `EvolutionRecord`s with `metrics_before`, and `metrics_after` filled in one window after a change is applied; an applied split can be reverted. A flag-gated v0.2 memory-fission prototype (`MYCELIUM_FISSION=1`) splits one org's Hivemind into two independent orgs with explicit `PRIVATE`/`REDACT`/`COPY_BOTH` rules and tombstones.
- **World Engine, GroundTruth, Referee & Router (`drivers/`, `world/`, `groundtruth/`, `referee/`, `router/`):** `SegmentDemandWorld` runs 500 deterministic Monte Carlo draws across 5 customer segments on `forecast` drivers plus empirical-Bayes `CalibratedWorld` (strict no-lookahead `train_end`). `HeldOutDemandGroundTruth` uses a separate log-linear Negative Binomial process on `observed` weather + shocks. `backend/tests/test_separation.py` statically enforces zero cross-imports between `world` and `groundtruth`. `SqliteReferee` enforces pre-registration and allowed outcome sources, driving `ScoreboardRouter` (60% promote / 45% demote hysteresis).
- **Resilient LLM chain (`llm/chain.py`):** Bounded fallback chain (`agy` CLI in an empty temp dir → Gemini free tier with rate limiting and retries → deterministic `StubLLM`) with an atomic SHA-256 `DiskCache` and `MYCELIUM_LLM=cached` offline replay mode. LLMs write drafts and narratives only, never numbers.
- **Glass-box UI & Docker (`ui/src/`, `Dockerfile`):** React 18 + TypeScript + Vite dashboard served by FastAPI, with live org graph, autonomy dials, decision ledger, inline PolicyGuard verdicts, one-click Markdown **Export why**, cross-cell memory flow graph, client-side event-log replay scrubber, Council debate view, and Referee scoreboard. Packaged in a multi-stage, non-root, multi-arch (`linux/arm64` + `linux/amd64`) Docker image.

---

## Challenges we ran into

- **Avoiding circular simulator evaluation:** Early on, it was easy for a demand simulator to look accurate only because it shared assumptions with its test outcomes. We split `world/` and `groundtruth/` into separate packages with different statistical families and separate `forecast` vs `observed` weather streams, locked the boundary with `test_separation.py`, and built a pre-registered Referee that rejects simulator-sourced outcomes.
- **Honest calibration missing the promotion bar:** Raw World Engine MAE (64.53 portions on Dec 1–14) lost badly to a seasonal-naive stub (57.15). Empirical-Bayes calibration (v0.1: 55.61, 55.9% win rate) plus pre-registered v0.2 (location × weekday: 54.03, 58.1%) and v0.3 (local Gulf weekend in the engine: 53.05, 55.9%) lowered MAE but all missed the 60% paired win-rate bar against irreducible day-to-day noise on `n=68–102` samples. Keeping the bar intact and leaving the simulator in `SHADOW` was harder—and more useful—than tuning against the test set.
- **Hybrid retrieval on Meko:** Meko Local's semantic search drops weak queries (`score < 0.2`) and has no metadata-filtered newest-N listing or edge store, causing missed exact order-ID lookups (136/139 vs 139/139 without top-up). Building a companion SQLite sidecar restored 100% parity while measuring and reporting exactly how many hits came from Meko (22/30) vs the sidecar (8/30).
- **Residency without broken learning:** Owner rejection feedback needed to persist across cell splits without leaking free-text notes across country borders. Storing `owner_feedback` in the local partition indexed by `(partition, capability, subject)` (not `cell_id`) lets split specialists inherit parent feedback while never writing free text to `GLOBAL`.
- **Preventing org flapping and stale approvals:** Without cooldowns, hysteresis, and worker caps, a single noisy week could split cells endlessly or leave pending approvals pointing at retired cells. We enforced 2-window sustain + cooldown + gain/cost checks on `split.v1`, rejection-pair clearing on `reclaim.v1`, and full `PolicyGuard` re-evaluation inside `Organism.approve()`.

---

## Accomplishments that we're proud of

- **Measured shared-memory ablation:** Across the Biryani story (seed 7), shared Hivemind memory lifted `PayoutReconciler` recall from **10/14 (0.714)** isolated to **14/14 (1.0)** shared (on SQLite, and on Meko with our sidecar) by letting it read `RatingsSleuth`'s `refund_cause` triage; across 30 generated weeks on SQLite, recall rose from **295/365** to **365/365** (0 false claims) at **+0.17%** estimated token overhead (+91 tokens, 52,064 → 52,155; `PayoutReconciler` itself uses 0 tokens).
- **One core, two companies, three evolution shapes:** The same runtime executes Biryani (split + federate) and Umrah (split + seasonal hibernate/wake + federate) purely from config and day-0 plans.
- **Honest negative results surfaced in the UI:** Rather than lowering the 60% Referee bar to force a demo win, the Router visibly keeps the calibrated World Engine in `SHADOW` and shows the win rate, sample count, and `ASSUMED` mandi price flags on screen.
- **Full auditability & test coverage:** **362 automated tests passed and 4 live Meko checks were skipped**, across contracts, residency, PolicyGuard, Meko parity, evolution rules, calibration no-lookahead, `test_separation.py`, and hardened API routes, plus one-click Markdown `Export why` audit traces for every decision.

---

## What we learned

- **Deterministic code beats LLMs for operational finance and safety.** Exact `Decimal` reconciliation, VAT arithmetic, and code-enforced `PolicyGuard` rules cost zero tokens, never hallucinate numbers, and stay testable across restarts.
- **Shared memory pays off where real workflows split information.** Order rows do not contain support-ticket refund causes; sharing structured memory across cells inside the same residency partition solves a concrete recall gap without needing massive prompts.
- **Statistical discipline matters for simulators.** Improving MAE by 1.5–4 portions over a seasonal baseline on noisy daily counts (`sigma ≈ 0.15`) is not enough to reliably cross a 60% paired win-rate threshold on 2–3 weeks of data. Pre-registering hypotheses and keeping the Referee independent exposes that immediately.

---

## What's next

- Implement automatic `merge.v1` (low-share child consolidation) and `delegate.v1` (earned autonomy promotion up to human-touch ceilings) as designed in `docs/interfaces-v0.md` §8.
- Test three different operating teams on redacted work. Compare time to route, wrong assignments and owner corrections against their current process.
- Add Gulf-specific weekend segment multipliers and longer multi-month history to test whether the World Engine can honestly clear the 60% Referee bar, alongside live Referee outcome capture.
- Extend `MYCELIUM_FISSION=1` from memory-only SQLite org splitting to full live cells, ledgers, and Meko datapacks.

---

## Built with

- **Backend:** Python 3.12, FastAPI, Uvicorn, Pydantic v2, SQLite (WAL + FTS5)
- **Optional Memory Engine:** Meko (over local REST API + SQLite sidecar)
- **Frontend:** React 18, TypeScript, Vite
- **LLM Integration:** Antigravity CLI (`agy`), Google Gemini API (`gemini-flash-latest`), deterministic `StubLLM` + SHA-256 disk cache
- **Real Data Signals:** Open-Meteo (weather), curated Ramadan/festival & cricket schedules, Agmarknet (`data.gov.in`, optional)
- **Testing & Packaging:** Pytest, HTTPX, Docker (multi-stage, multi-arch `arm64`/`amd64`), rough.js / Excalidraw (architecture diagrams)
