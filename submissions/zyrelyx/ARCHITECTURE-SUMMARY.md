# Mycelium — Architecture Summary

**What it is.** Mycelium is an AI operating system for multi-branch small-and-medium businesses built as a typed runtime of role-specialized cells, an append-only residency-partitioned shared memory (**Hivemind**), deterministic code-enforced guardrails (**PolicyGuard**), a calibrated demand simulator (**World Engine**) scored by an independent **Referee**, and a **glass-box UI** that surfaces every decision, memory read, policy verdict, evolution check, and token cost. It starts small and grows specialists when the work demands it. One engine runs two distinct synthetic businesses by swapping only `CompanyConfig`: **Dum & Co. Biryani** (Hyderabad cloud kitchens + Dubai outlet, `MYCELIUM_SEED=biryani`) and **Noor Umrah Tours** (Hyderabad ↔ Saudi operator, `MYCELIUM_SEED=umrah`). All company data is **SYNTHETIC**; local weather, calendar, and cricket signals are real cached public series.

---

## Component Map

Full blueprint: [docs/architecture.md](../../docs/architecture.md) · Interface contracts: [docs/interfaces-v0.md](../../docs/interfaces-v0.md)

Diagrams:
- [01-system-overview.svg](../../docs/diagrams/01-system-overview.svg) — end-to-end runtime, stores, and glass-box API/UI
- [02-cell-lifecycle.svg](../../docs/diagrams/02-cell-lifecycle.svg) — cell states and two-axis evolution rules
- [03-policyguard-flow.svg](../../docs/diagrams/03-policyguard-flow.svg) — 5-step deterministic policy evaluation and approval re-check
- [04-hivemind-residency.svg](../../docs/diagrams/04-hivemind-residency.svg) — `IN` / `UAE` / `SA` / `GLOBAL` partitions, aggregate allowlist, SQLite vs Meko
- [05-world-router-referee.svg](../../docs/diagrams/05-world-router-referee.svg) — World Engine, held-out GroundTruth separation, Referee, and Router hysteresis

| Layer | Location | Responsibility |
| --- | --- | --- |
| **Contracts** | `backend/mycelium/contracts/` | Frozen Pydantic v2 models (`frozen=True, extra="forbid"`) and `@runtime_checkable` `Protocol` boundaries; exact `Decimal` `Money`; reference `PolicyGuard` (`policy.py`). |
| **Runtime & Cells** | `backend/mycelium/runtime/`, `cells/` | Single-process `Organism`, dual-clock `SimClock`, task router, `BaseCell` registry (`Orchestrator`, `DeptHead`, `Council`, plus Biryani and Umrah worker cells). |
| **Hivemind & Ledgers** | `backend/mycelium/store/`, `kb/` | WAL-mode SQLite (`SqliteHivemind` with FTS5, `EventBus`, `DecisionLedger`, `CostLedger`, `memory_reads`) + optional `MekoHivemind` (`store/meko.py`, `meko_local.py`) with SQLite sidecar and KB lookup (`kb/terms.py`). |
| **Evolution & Fission** | `backend/mycelium/evolution/`, `fission/` | Pure rule evaluators (`split.v1`, `retire.v1`/hibernate, `federate.v1`) + engine-level rules (`wake.v1`, `reclaim.v1`) + flag-gated memory fission prototype (`MYCELIUM_FISSION=1`, [docs/fission.md](../../docs/fission.md)). |
| **World, GroundTruth, Referee, Router** | `drivers/`, `world/`, `groundtruth/`, `referee/`, `router/` | Cached real/assumed drivers, Monte Carlo `SegmentDemandWorld` + `pricing.py` + `CalibratedWorld`, isolated `HeldOutDemandGroundTruth`, pre-registered `SqliteReferee`, and `ScoreboardRouter`. |
| **LLM Chain** | `backend/mycelium/llm/chain.py` | Fallback chain (`agy` → Gemini free tier → deterministic `StubLLM`) with SHA-256 `DiskCache` and `cached` replay mode. |
| **Glass-Box API & UI** | `backend/mycelium/api/`, `ui/src/` | FastAPI HTTP API (`127.0.0.1:8765`), Markdown `Export why` (`/api/decisions/{id}/why`), and React 18 / TypeScript / Vite UI served from `ui/dist`. |

---

## Key Design Decisions & Rationale

1. **Two orthogonal axes — structure vs control.** Axis 1 (**Differentiation**: cell count and specialization) is decoupled from Axis 2 (**Control**: ordered `IntEnum` `SUGGEST < APPROVE < AUTO` + residency). Splitting a generalist never grants autonomy; specialist children always start at `SUGGEST`, and only the owner turns dials up. *Why:* org growth never expands execution blast radius silently.
2. **Deterministic `PolicyGuard` re-checked on approval.** Cells only propose immutable `DecisionRecord`s (`handle()` runs no side effects). `Organism.execute()` evaluates `contracts/policy.py::evaluate()` in five deterministic steps: active status → capability grant → residency → `BUILTIN_LINES` (non-removable: irreversible external actions, `staff`, `food_safety`) + company `human_touch_lines` (`FORBID`, `HUMAN_ONLY`, `REQUIRE_APPROVAL`) → `min(dial, cap)`. `Organism.approve()` re-checks active status and `PolicyGuard.check()` before `cell.apply()`. *Why:* hard boundaries live in tested Python, not prompts, and stale approvals after a split, retirement, or policy change flip to `DENIED`.
3. **Residency-partitioned Hivemind.** Partitions carry `IN`, `UAE`, `SA`, or `GLOBAL` residency (`IN`/`UAE`/`SA` see own + `GLOBAL`; `GLOBAL` sees `GLOBAL` only). Regional cells publish to `GLOBAL` only via `validate_global_aggregate()` (`kind="aggregate"`, `Modality.TABLE`, numeric-only `GLOBAL_AGGREGATE_FIELDS` allowlist). Updates append via `supersedes_id`; `ReadLoggingHivemind` logs every read/query into `memory_reads`. *Why:* enforces country residency without breaking intra-jurisdiction context or audit traces.
4. **Isolated `world/` vs `groundtruth/` + pre-registered Referee.** `SegmentDemandWorld` (500-draw Monte Carlo on `forecast` drivers + empirical-Bayes `CalibratedWorld` with strict no-lookahead `train_end`) and `HeldOutDemandGroundTruth` (log-linear Negative Binomial on `observed` drivers + shocks) are statically separated by `backend/tests/test_separation.py`. `SqliteReferee` requires `log_predictions()` before immutable `record_outcome()`, allows only `ground_truth`, `real_series`, `owner`, or `arithmetic` sources, excludes shocked days by default, and drives `ScoreboardRouter` (promote `>= 60%` over `>= 20` samples; demote `< 45%` — 15-point hysteresis). *Why:* prevents circular evaluation and keeps uncalibrated simulators in shadow.
5. **LLM chain (`agy` → Gemini → stub) with disk cache & deterministic arithmetic.** `PayoutReconciler`, `DubaiCompliance`, `Udhaar`, and `VisaDesk` keep figures and rules in code; `PayoutReconciler` uses **0 LLM tokens**, while the other three call the LLM only to word their drafts. `llm/chain.py` generates drafts/narratives only: 6,000-char prompt cap, atomic SHA-256 `DiskCache`, 70s chain budget, `AgyBackend` (empty `TemporaryDirectory`, concurrency=1, 60s timeout), `GeminiBackend` (10 req/min limiter, 3 retries, 20s timeout), and guaranteed `StubLLM` fallback. `MYCELIUM_LLM=cached` replays pre-warmed completions (bundled as `backend/data/llm_cache.seed.json` in Docker) with zero network/CLI calls. *Why:* exact finance, $0 reproducible demos.
6. **Rule-driven evolution with hysteresis.** Pure rules in `evolution/rules.py` (split, retire/hibernate, federate) and engine-level rules in `evolution/engine.py` (wake, reclaim) produce `EvolutionRecord`s with `metrics_before`, `RuleCheck`s where a threshold applies, and `metrics_after` filled in one window later; only an applied split can be reverted: `split.v1` (volume `>= 40` / `30` Umrah, top-2 clusters `>= 30%` for 2 windows, `>= 15 pt` override jump OR over token budget, org budget `<= 2M/day`, `gain/cost >= 1.5`, worker cap `<= 12`, 2-window cooldown; parent → passive `DeptHead`, children at `SUGGEST`), `retire.v1`/`wake.v1` (idle 4 windows / 2 Umrah auto-hibernates `seasonal=True` cells and wakes on next task, or proposes owner-gated `RETIRE`), `federate.v1` (`>= 2` residency denials proposes an owner-gated local branch cell at `SUGGEST`), and `reclaim.v1` (2 reasoned owner rejections on `(cell, capability)` within 7 sim days immediately drops dial `-1`, never below `SUGGEST`, clearing the pair for hysteresis and exempting `splittable=True` cells).

---

## Integrations & Error Handling

- **Meko memory (optional, `MYCELIUM_HIVEMIND=meko`):** Maps each residency (`in`, `uae`, `sa`, `global`) to a separate Meko datapack over Meko Local REST (`/api/v1`) with retries on `429/502/503/504`. A companion SQLite sidecar (`<db>.meko-sidecar`) handles metadata-filtered newest-N listings, evidence edges, and hybrid exact-term top-up for order IDs. Platform contract clauses (`kb/terms.py`) query Meko Knowledge Base first and fall back deterministically to `domain/platform_terms.py`.
- **Real local drivers (`backend/data/drivers/`):** Offline-cached Open-Meteo weather (Hyderabad + Dubai, separate `forecast` and `observed` series), curated Ramadan/iftar and Telangana festival calendar, and India men's cricket fixtures. Agmarknet mandi prices require `DATA_GOV_IN_KEY`; without it, onion and rice prices carry `real=False` and `ASSUMED` labels.
- **Error handling:**
  - *Residency violations:* blocked by `PolicyGuard` (`DENY`, logged as `decision.denied`) or by `Hivemind` (`ResidencyViolation` → HTTP `403`, logged as `policy.violation`).
  - *Stale approvals:* `Organism.approve()` re-checks active state and `PolicyGuard`, flipping invalid pending records to `DENIED`.
  - *LLM failures & timeouts:* bounded by 60s `agy` / 20s Gemini / 70s chain timeouts; `looks_like_error()` rejects error or plan text; guaranteed fallback to `StubLLM`.
  - *API hardening:* every error returns JSON `{error, detail, path}` with an opaque `err_` ref on 500s (no stack traces); `asyncio.Lock` returns HTTP `409` on overlapping `/api/demo/story` calls.
  - *Data-honesty labels:* `SYNTHETIC` company badge and `ASSUMED` driver/price labels propagate from contracts into UI headers, forecast cards, and audit exports.

---

## Measured Evidence & Verification

| Evaluation | Metric | Result | Source |
| --- | --- | --- | --- |
| **Shared vs isolated memory (demo week, seed 7)** | `PayoutReconciler` recall (SQLite & Meko) | **14/14 (1.0)** shared vs **10/14 (0.714)** isolated (precision 1.0; catches 4 `platform_fault_refund_charged` cases via `RatingsSleuth` → `PayoutReconciler` reads; 30 cross-cell reads) | [contextcon-evidence.md](../../docs/contextcon-evidence.md) |
| **Shared vs isolated memory (30 weeks, SQLite)** | Planted discrepancies caught | **365/365** (0 missed weeks) shared vs **295/365** (30 missed weeks) isolated; 0 false claims (12 weeks SQLite & Meko: **139/139** vs **115/139**; Meko without sidecar top-up: **136/139**) | [contextcon-evidence.md](../../docs/contextcon-evidence.md) |
| **Shared memory token overhead** | Whole Biryani story (stub estimate) | **+0.17%** (+91 tokens: 52,064 → 52,155; USD 0.0897 → 0.0899 at assumed prices; `PayoutReconciler` uses 0 tokens; `Council` rises 701 → 792). No token saving claimed. | [contextcon-evidence.md](../../docs/contextcon-evidence.md) |
| **World Engine vs 60% Referee bar** *(Dec 1–14 `n=68` / Dec 1–21 `n=102`, shocked excluded; fit Aug 24–Nov 30)* | MAE (portions) & paired win rate vs seasonal-naive stub (MAE 57.15 / 58.86) | **Raw:** 64.53 (41.2%) / 67.15 (39.7%) · **v0.1 (default):** 55.61 (55.9%) / 57.91 (51.0%) · **v0.2 (opt-in):** 54.03 (58.1%, 95% CI [45.6%, 69.1%]) / 56.21 (52.4%, CI [42.2%, 61.8%]) · **v0.3 (opt-in):** 53.05 (55.9%, CI [44.1%, 67.6%]) / 56.26 (51.0%, CI [41.2%, 60.8%]). **v0.1, v0.2, and v0.3 all MISS the 60% bar** — Router keeps `prep.quantity` in `SHADOW`. | [calibration.md](../../docs/research/calibration.md) |
| **Automated test suite** | `cd backend && python -m pytest -q` | **298 passed, 4 skipped** *(the 4 live-Meko tests need a running Meko server; includes `test_separation.py`)* | `backend/tests/` |

---

## Honest Limits

- **Starter team, not one cell on day 0:** Bootstrap creates a small starter team (8 cells in Biryani, 4 in Umrah: Orchestrator plus starter domain cells) and then splits/federates/hibernates as work demands.
- **No automatic merge or dial promotion yet:** `merge.v1` and `delegate.v1` are designed in [docs/interfaces-v0.md](../../docs/interfaces-v0.md) §8, not auto-fired in `evolution/rules.py`. Merges happen via owner `revert` of a split, and raising autonomy dials is manual, owner-only.
- **World Engine does not beat the 60% bar:** Raw, v0.1, v0.2, and v0.3 all miss the pre-registered 60% paired win-rate threshold against the seasonal-naive baseline (`NaiveBaseline`, an explicit `[llm_stub]`), so the Router keeps the simulator in `SHADOW`.
- **All company data is synthetic:** Both seed companies, planted payout discrepancies, and held-out demand outcomes are synthetic; mandi prices are labelled `ASSUMED` unless `DATA_GOV_IN_KEY` is provided.
- **Cached / stub LLM text in demos:** In `MYCELIUM_LLM=cached` mode (default in Docker via `backend/data/llm_cache.seed.json`), narrative text is pre-warmed real `agy` output replayed from disk cache (or deterministic `StubLLM` on misses/tests). Token costs are estimates, not billed API usage.
