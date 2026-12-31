# Mycelium v0 — Architecture Blueprint

**Target:** Technical architecture review (KitBreeze R3 / BuildWithBold 2026)  
**Source of truth:** `backend/mycelium/`, `ui/src/`, `Dockerfile`, and `backend/tests/`  
**Data disclosure:** Both built-in seed companies (`co_dum_pukht_demo` — *Dum & Co. Biryani*, and `co_umrah_demo` — *Noor Umrah Tours*) are **SYNTHETIC** operational datasets, labelled explicitly in configuration and UI. External drivers for weather, festivals/Ramadan, and cricket fixtures are real cached public series; mandi commodity prices are assumed until a live feed key is supplied.

---

## 1. System Overview

![System Architecture Overview](diagrams/01-system-overview.svg)  
*Editable source: [`docs/diagrams/01-system-overview.excalidraw`](diagrams/01-system-overview.excalidraw)*

Mycelium is an AI operating system for small-and-medium businesses modelled as an **adaptive organism of role-typed cells** rather than a static prompt chain or an opaque black-box agent. It starts with a compact set of cells, learns from shared operational memory, splits generalists into specialists when workload and quality metrics justify it, isolates regulated regional data by residency, and exposes every decision, memory read, policy check, prediction, and token cost in a **glass-box UI**.

### Core architectural principles

1. **Two orthogonal axes of evolution.** Structure (**Axis 1 — Differentiation**: how many cells exist and how specialised they are) is strictly separated from authority (**Axis 2 — Control**: who executes an action and in which residency zone). Splitting a worker into specialists never grants autonomy; fresh specialist children always start at `SUGGEST`.
2. **Proposals are separated from side effects.** Cells implement `handle(task, ctx) -> list[DecisionRecord]` and never execute external actions directly. Every state-changing side effect flows through `RuntimeContext.execute()` → `PolicyGuard.check()` → `cell.apply()` (or waits for owner approval in `Organism.approve()`).
3. **Deterministic arithmetic and calibrated simulation over LLM guesses.** Payout reconciliation (`cells/payout_reconciler.py`), UAE VAT 201 preparation (`cells/dubai_compliance.py`), credit ageing (`cells/udhaar.py`), and visa checks (`cells/visa_desk.py`) run pure Python `Decimal` / rule logic with zero LLM tokens. Demand and price elasticity forecasts come from a Monte Carlo simulator (`world/engine.py`, `world/pricing.py`), never from an LLM. The LLM chain (`llm/chain.py`) writes human-readable drafts and summaries only.
4. **Single-process, restart-safe persistence.** In v0, the entire backend runs in one Python 3.11+ / FastAPI process (`backend/mycelium/api/run.py`) backed by a single WAL-mode SQLite file (`backend/mycelium/store/sqlite.py`) plus an optional Meko memory backend (`store/meko.py`, `store/meko_local.py`). Cells, dials, the simulated clock, evolution records, council sessions, router modes, events, decisions, costs, and referee scores all survive restarts.
5. **Multi-company engine.** The runtime, contracts, PolicyGuard, Hivemind, and evolution engine are company-agnostic. Selecting `MYCELIUM_SEED=biryani` or `MYCELIUM_SEED=umrah` (`backend/mycelium/seed/__init__.py`) loads a different `CompanyConfig` and day-0 cell plan (`runtime/bootstrap.py`, `runtime/plan_umrah.py`) on the exact same core.

---

## 2. Core Contracts & Data Model

All cross-module boundaries live in `backend/mycelium/contracts/` as frozen Pydantic v2 models (`Model` with `frozen=True, extra="forbid"`) and `@runtime_checkable` `typing.Protocol` interfaces (`docs/interfaces-v0.md`). Immutable updates use `model_copy(update=...)` followed by persistence.

### Shared primitives (`contracts/common.py`)

- **Prefixed opaque IDs:** `new_id(prefix)` generates 20-hex-char prefixed identifiers (`cell_`, `mem_`, `evt_`, `dec_`, `evo_`, `sim_`, `cou_`, `cost_`, `task_`, `err_`).
- **Dual clocks:** Every durable record carries `sim_time` (persisted via `SimClock` in `runtime/clock.py` to drive deterministic timelines and replay) and `wall_time` (UTC, used for cost accounting).
- **Residency & Partitions:** `Residency` is `IN | UAE | SA | GLOBAL` (`SA` added in v0.1 for the Umrah operator's Makkah operations). `Partition` records `{id, kind: global|dept|branch, residency, parent_id}` using IDs `global`, `dept:<name>`, and `branch:<name>`.
- **Exact Money:** `Money{amount: Decimal, currency: INR | AED}` prevents floating-point drift in settlement reconciliation and VAT arithmetic. (SAR amounts in the Umrah seed are converted to INR using `CompanyConfig.fx_to_inr`.)

### Key contract models

| Contract | File | Purpose & key fields |
| --- | --- | --- |
| **`Cell` & `Autonomy`** | `contracts/cell.py` | Unit of the organism: `id`, `company_id`, `name`, `role` (`orchestrator \| council \| dept_head \| worker \| front_desk`), `parent_id`, `partition_id`, `capabilities: list[str]`, `autonomy: dict[str, Autonomy]`, `status` (`active \| hibernating \| merged \| retired`), `merged_into_id`, `token_budget_daily` (default `200_000`), `model` (default `claude-haiku-5-5`). Missing dial defaults to `Autonomy.SUGGEST`. |
| **`CompanyConfig`** | `contracts/config.py` | Per-company `partitions`, `reward_weights` (7 `RewardTerm` weights summing to `1.0`: `margin`, `cash`, `customer`, `waste`, `staff_load`, `compliance`, `token_cost`), `human_touch_lines`, `autonomy_defaults`, `evolution: EvolutionParams`, `inr_per_usd` (`85.0`), `fx_to_inr` (`{"AED": 23.0}` in Biryani; `{"AED": 23.0, "SAR": 22.5}` in Umrah). |
| **`DecisionRecord`** | `contracts/decision.py` | Immutable audit record linking `ProposedAction` (`kind`, `capability`, `params`, `amount`, `target_partition`, `external_facing`, `reversible`, `tags`, `draft`), `rationale`, deduplicated `evidence_memory_ids`, optional `llm_prediction` / `world_prediction`, `routed_to` (`llm \| world \| shadow \| none`), `policy: PolicyVerdict`, `approval_status` (`proposed \| auto \| pending \| approved \| rejected \| denied \| executed`), `approved_by`, `token_cost`, `cost_usd`, `reward_estimate`, `actual_outcome`, and `council_id`. |
| **`EvolutionRecord`** | `contracts/evolution.py` | Explains every org change: `kind` (`cell.split`, `cell.merged`, `cell.retired`, `cell.hibernated`, `cell.woken`, `control.changed`, `control.reclaimed`, `control.federated`), `axis` (`differentiation \| control`), `rule_id`, `status` (`proposed \| approved \| applied \| rejected \| reverted`), `subject_cell_ids`, `result_cell_ids`, `control_changes`, plain-English `reason`, structured `checks: list[RuleCheck]`, evidence IDs, `metrics_before`, `metrics_after` (back-filled one window later), `est_reward_gain`, `est_added_cost_usd_per_day`, `requires_owner`, and `reverts_id`. |
| **`MemoryItem` & `Hivemind`** | `contracts/hivemind.py` | Versioned memory item (`modality: text \| table \| pdf \| image`, `kind`, `content`, `metadata`, `source_ref`, `author_cell_id`, `supersedes_id`, `synthetic`). `Hivemind` protocol defines `write`, `read`, `query`, `check_contradictions`, `link`, and `trace`. |
| **`Event` & `EventBus`** | `contracts/events.py` | Ordered durable log (`seq`, `sim_time`, `wall_time`, `type: EventType`, `source_cell_id`, `partition_id`, `payload`) supporting `publish`, `subscribe`, and `replay(company_id, since_seq, until_sim_time)`. |
| **`CouncilSession`** | `contracts/council.py` | Structured multi-lens debate (`question`, `chair_cell_id`, `member_cell_ids`, `positions`, `recommendation`, `dissent`, `decision_id`, `max_rounds=2`). |

### The Autonomy Dial (`contracts/cell.py`)

`Autonomy` is an ordered `IntEnum`:

| Level | Value | Meaning | Who executes | Status after PolicyGuard |
| --- | --- | --- | --- | --- |
| **`SUGGEST`** | `0` | Cell drafts; human performs the action externally | `Executor.HUMAN` | `PENDING` → owner approve sets `APPROVED` (no machine side effect) |
| **`APPROVE`** | `1` | Cell prepares; executes only after owner sign-off | `Executor.CELL` | `PENDING` → owner approve runs `cell.apply()` → `EXECUTED` |
| **`AUTO`** | `2` | Cell executes immediately; owner is notified and can reclaim | `Executor.CELL` | Runs `cell.apply()` immediately → `AUTO` |

Because `Autonomy` is ordered, policy capping is simply `min(cell.dial(capability), cap)`, and control step-down (`reclaim.v1`) is `Autonomy(level - 1)`.

---

## 3. Cell Lifecycle & Two-Axis Evolution

![Cell Lifecycle and Evolution Rules](diagrams/02-cell-lifecycle.svg)  
*Editable source: [`docs/diagrams/02-cell-lifecycle.excalidraw`](diagrams/02-cell-lifecycle.excalidraw)*

### Cell runtimes (`backend/mycelium/cells/`)

Every cell runtime subclasses `BaseCell` (`cells/base.py`) and registers in `RUNTIMES` (`cells/__init__.py`) so `Organism` can reconstruct live runtimes from persisted `SqliteKV["cells"]` state after a restart:

- **Shared infrastructure cells:** `Orchestrator` (`orchestrator.py`), `DeptHead` (`dept_head.py`, passive parent created on `SPLIT`), `Council` (`council.py`).
- **Biryani seed (`co_dum_pukht_demo`, `runtime/bootstrap.py`):** `PayoutReconciler` (`payout_reconciler.py`), `PrepForecaster` (`prep_forecaster.py`), `ProcurementHaggler` (`procurement_haggler.py`, `splittable=True`), `Udhaar` (`udhaar.py`), `RatingsSleuth` (`ratings_sleuth.py`), `DubaiCompliance` (`dubai_compliance.py`).
- **Umrah seed (`co_umrah_demo`, `runtime/plan_umrah.py`):** `VisaDesk` (`visa_desk.py`), `HotelsDesk` (`hotels_desk.py`, `splittable=True`), `SeasonalSales` (`seasonal_sales.py`, `seasonal=True`).

### Task routing (`Organism.route()` in `runtime/organism.py`)

When `Organism.submit(task)` runs:
1. `_check_outlet(task)` validates any `outlet_id` / `branch_id` payload against `CompanyConfig.partitions` before any cell runs.
2. `route(task)` finds all `ACTIVE` runtimes whose `task_prefixes` match `task.kind` and whose optional `accepts(task)` returns `True` (used by split specialists to claim only their cluster/city and by federated clones to claim branch tasks).
3. If no active cell matches, `_wake_for(task)` checks `HIBERNATING` runtimes; the first matching cell is woken via `OrgEvolution(self).wake(cid, task.kind)`.
4. If the task names a branch partition and a matching cell lives in that branch's residency zone, the local cell wins (this is how `FEDERATE` transfers branch control without moving data).

### Implemented evolution rules (`evolution/engine.py`, `evolution/rules.py`, `evolution/metrics.py`)

`OrgEvolution.run_window(end)` evaluates a `window_days` window (default 7 sim days), back-fills `metrics_after` on changes applied at least one window earlier, auto-applies rule-approved records (`approved_by="rule"`), and saves owner-gated proposals as `PROPOSED` (emitting `evolution.proposed`).

| Rule | Axis | Trigger conditions (verified in code) | Effect & owner gate |
| --- | --- | --- | --- |
| **`split.v1`** (`rules.py`) | Differentiation | Cell is `ACTIVE`, `role in (WORKER, DEPT_HEAD)`, runtime has `splittable=True`; `tasks >= split_min_tasks` (40 default, 30 Umrah); top-2 clusters each `>= 30%` sustained for `split_sustain_windows` (2) consecutive windows; **quality drop** (worst-cluster `override_rate` up `>= 15 pts` vs prior window) **OR** `tokens/day > cell.token_budget_daily`; projected org tokens `<= daily_token_budget` (2M); `gain / cost >= 1.5` (INR/day using labelled assumed owner-time & cell-overhead economics); `active_cells + pending_cells + 2 <= max_cells` (12); `windows_since_last_restructure >= cooldown_windows` (2). | Parent becomes `DeptHead` (`role=DEPT_HEAD`, passive). Two specialist children spawn in parent's partition with scoped capabilities (`<cap>.<cluster>`) and autonomy forced to **`SUGGEST`**. Worker splits auto-apply; splitting a `DEPT_HEAD` requires owner approval (`dept_head.split`). Emits `cell.split`. |
| **`revert`** (`engine.py`) | Differentiation | Owner calls `POST /api/evolution/{id}/revert` on an `APPLIED` `SPLIT` record. | Specialist children become `RETIRED` (`merged_into_id = parent`); parent restores original `kind` and `role` from `SqliteKV["evolution_meta"]`. Writes a new `EvolutionKind.MERGE` record (`rule_id="revert"`, `reverts_id=old.id`) and emits `cell.merged`. |
| **`retire.v1` — Hibernate / Retire** (`hibernate_v1` in `rules.py`) | Differentiation | Cell is `ACTIVE` `WORKER`, has worked at least once (`last_active is not None`), `idle_windows >= retire_idle_windows` (4 default, 2 Umrah), `windows_since_last_restructure >= 2`, no open retire/hibernate proposal, and not previously owner-declined since `last_active`. | If runtime has `seasonal=True` (e.g. `SeasonalSales`), **auto-applies `HIBERNATE`** (`status=HIBERNATING`, owner notified via `cell.hibernated`, memory and dials preserved). Otherwise proposes **`RETIRE`** (owner-gated; approval checks staleness so a cell that received new work cannot be retired). |
| **`wake.v1`** (`engine.py`) | Differentiation | First matching task arrives in `Organism.route()` when no active cell handles it and a `HIBERNATING` cell matches. | Sets `status=ACTIVE`, marks the prior `HIBERNATE` record `REVERTED`, saves a `WAKE` record (`reverts_id`), emits `cell.woken`. |
| **`federate.v1`** (`rules.py`) | Control | At least `FEDERATE_MIN_DENIALS` (`2`) PolicyGuard decisions `DENIED` with a `"residency:"` reason in the window for a target partition (e.g. `branch:dubai-karama` UAE or `branch:makkah-ops` SA); `active_cells + pending_cells + n_new <= max_cells`; not already covered or within owner-rejection cooldown. | **Always owner-gated** (`requires_owner=True`). On approve, spawns a local clone inside the branch partition at **`SUGGEST`**; routing immediately prefers the local clone for that branch's residency. Emits `control.changed` (`kind: "federate"`). |
| **`reclaim.v1`** (`note_rejection` in `engine.py`) | Control | Triggered directly from `Organism.reject()` on owner rejections **with a non-empty stated reason**. Counts `>= 2` reasoned owner rejections on the same `(cell_id, capability)` within 7 sim days while `dial > SUGGEST`. **Exempts `splittable=True` cells** (their rejections feed `split.v1` first: specialise before reclaiming). | **Immediate, auto-applied** (`approved_by="rule"`): steps dial down by `-1` (`AUTO → APPROVE → SUGGEST`), clears that `(cell, cap)` rejection pair so the next drop requires two fresh rejections (hysteresis), and emits `control.changed`. |

> **Implementation note vs v0 spec:** Two rules specified in `docs/interfaces-v0.md` §8 — automatic `merge.v1` (proposing a merge when child share drops below 10% for 3 windows) and automatic `delegate.v1` (promoting a dial +1 after 20 clean decisions) — are not yet auto-triggered in `evolution/rules.py`. In v0, merges occur via explicit `revert`, and autonomy promotions happen via owner dial turns (`POST /api/cells/{id}/dial`).

---

## 4. PolicyGuard & Human-Touch Lines

![PolicyGuard Flow for a DecisionRecord](diagrams/03-policyguard-flow.svg)  
*Editable source: [`docs/diagrams/03-policyguard-flow.excalidraw`](diagrams/03-policyguard-flow.excalidraw)*

Hard safety boundaries live in executable Python code (`backend/mycelium/contracts/policy.py`), never inside LLM system prompts. `PolicyGuard.evaluate(cell, action, config)` is a pure, zero-I/O reference function wrapped by `ConfigPolicyGuard` and invoked by `Organism.execute()` — the single path from a proposed `DecisionRecord` to `cell.apply()`.

### Five-step deterministic evaluation order

1. **Cell status:** If `cell.status != CellStatus.ACTIVE` → `DENY (executor=NONE)`.
2. **Capability grant:** If `action.capability not in cell.capabilities` → `DENY`.
3. **Residency boundary:**
   - A non-`GLOBAL` cell may act only on partitions matching its home residency or `GLOBAL`; otherwise → `DENY` with reason `"residency: <home> cell cannot act on <target> partition"` (which `federate.v1` inspects).
   - A `GLOBAL`-home cell may act on non-`GLOBAL` partitions **except** when `"personal_data"` is in `action.tags` → `DENY` (`"residency: personal data in <target> must be handled by a local cell"`).
4. **Human-touch lines (`BUILTIN_LINES` + `config.human_touch_lines`):**
   - Each line matches via **logical AND** across every non-empty field (`capabilities` prefix match, exact `action_kinds`, `external_facing`, `partitions`, any-match `tags`, and `min_amount` in INR after converting `action.amount` via `config.fx_to_inr`). Actions with `reversible=False` automatically gain the synthetic tag `"irreversible"`.
   - **Three built-in lines cannot be removed by company config:**
     - `builtin.irreversible_external`: `external_facing=True` AND `reversible=False` → `REQUIRE_APPROVAL` (caps at `APPROVE`).
     - `builtin.staff_decisions`: tag `"staff"` → `HUMAN_ONLY` (caps at `SUGGEST`).
     - `builtin.food_safety`: tag `"food_safety"` → `HUMAN_ONLY` (caps at `SUGGEST`).
   - **Company-specific lines in seed configs:**
     - *Dum & Co. Biryani (`seed/company.json`):* `refund_over_2k` (`payout.raise_dispute`, every amount, `REQUIRE_APPROVAL`), `supplier_commit_50k` (`procurement.`, `>= INR 50,000`, `REQUIRE_APPROVAL`), `price_change` (`pricing`, `HUMAN_ONLY`), `udhaar_regular_clients` (`udhaar.` + `family_client`, **`FORBID`**), `uae_tax_filing` (`tax_filing`, `HUMAN_ONLY`).
     - *Noor Umrah Tours (`seed/umrah.json`):* `refund_over_25k` (`sales.refund`, `>= INR 25,000`, `REQUIRE_APPROVAL`), `special_assistance_human_only` (`special_assistance`, `HUMAN_ONLY`), `visa_submission_human_only` (`visa.submit` + `external_facing`, `HUMAN_ONLY`), `hotel_commit_10l` (`hotels.negotiate_block`, `>= INR 10,00,000`, `REQUIRE_APPROVAL`).
   - Any matching **`FORBID`** line returns `DENY` immediately. Otherwise `cap` is the minimum autonomy ceiling across all matched lines (`REQUIRE_APPROVAL → APPROVE`, `HUMAN_ONLY → SUGGEST`, none → `AUTO`).
5. **Effective autonomy:** `effective = min(cell.dial(action.capability), cap)`.
   - `AUTO` → `Verdict.ALLOW`, `Executor.CELL` → `Organism._apply()` runs `cell.apply()` immediately (`approval_status=AUTO`, emits `decision.executed`).
   - `APPROVE` → `Verdict.REQUIRE_APPROVAL`, `Executor.CELL` → stored as `PENDING`.
   - `SUGGEST` → `Verdict.REQUIRE_APPROVAL`, `Executor.HUMAN` → stored as `PENDING`.

### Approval-time re-check and owner rejection memory (`runtime/organism.py`)

- **No stale approvals:** When the owner calls `Organism.approve(decision_id)`, the runtime re-checks that the cell still exists, is `ACTIVE`, and still passes `self.guard.check(cell, rec.proposed_action)`. If a cell was retired/split or a policy changed in the meantime, `_deny_on_approve()` flips the decision to `DENIED` rather than executing a stale action. If `executor == HUMAN` (`SUGGEST`), approval records `APPROVED` without invoking `cell.apply()`.
- **Learning from rejections without mutating prompts blindly:** When the owner rejects a `PENDING` decision with a stated reason, `Organism._remember_rejection()` writes a partition-local `owner_feedback` memory item (never to `GLOBAL`, so free-text notes cannot leak across residency zones) indexed in `kv["owner_feedback_index"]` by `partition|capability|subject` (without `cell_id`, so split specialist children inherit parent feedback). Before future matching proposals reach the owner, `_recall_feedback()` reads that memory via `ctx.hivemind.read()` (logged in `memory_reads`) and appends the prior rejection reason to the decision rationale and evidence chain.

---

## 5. Hivemind Partitions, Residency & Backends

![Hivemind Partitions and Residency](diagrams/04-hivemind-residency.svg)  
*Editable source: [`docs/diagrams/04-hivemind-residency.excalidraw`](diagrams/04-hivemind-residency.excalidraw)*

The Hivemind (`contracts/hivemind.py`) is the shared memory layer across all cells. Facts are append-only: updating a fact writes a new `MemoryItem` with `supersedes_id` pointing to the old ID so historical decision evidence traces remain intact. Writing an item with `metadata.fact_key` automatically runs `check_contradictions()` against non-superseded items with the same key and emits `memory.conflict` on disagreement.

### Residency partitions and the aggregate exit valve

Every read, query, write, and decision trace enforces the visibility matrix (`_VISIBLE` in `store/sqlite.py` and `store/meko.py`):

| Requester partition residency | Visible residencies | Blocked residencies |
| --- | --- | --- |
| `GLOBAL` (`global`) | `{GLOBAL}` | `IN`, `UAE`, `SA` |
| `IN` (`dept:*`, `branch:hyd-*`, `branch:hyd-office`) | `{IN, GLOBAL}` | `UAE`, `SA` |
| `UAE` (`branch:dubai-karama`) | `{UAE, GLOBAL}` | `IN`, `SA` |
| `SA` (`branch:makkah-ops`) | `{SA, GLOBAL}` | `IN`, `UAE` |

- **Violation semantics:** Disallowed writes or direct `read(memory_id, requester_partition)` calls raise `ResidencyViolation` (mapped to HTTP `403`) and emit a `policy.violation` event on the bus. `query()` and `trace()` filter strictly to allowed residencies.
- **Controlled outbound aggregates (`validate_global_aggregate()` in `contracts/hivemind.py`):** A regional partition (`IN`, `UAE`, `SA`) may publish a `GLOBAL` item **only** if `kind == "aggregate"`, `modality == Modality.TABLE`, `content` is a JSON object whose keys are a strict subset of `GLOBAL_AGGREGATE_FIELDS` (`period_start`, `period_end`, `outlet_id`, `revenue`, `order_count`, `waste`, `avg_rating`, `currency`), and all metric fields are numeric (non-boolean). Any extra key (e.g. customer name, invoice ID, passport number) raises `ResidencyViolation` and emits `policy.violation`.

### Swappable backends: SQLite vs Meko + SQLite Sidecar

`runtime/organism.py::_make_hivemind()` selects the backend via `MYCELIUM_HIVEMIND`:

1. **`SqliteHivemind` (`store/sqlite.py`, default):** Stores items in `memory` (Pydantic JSON as source of truth plus indexed `company_id`, `kind`, `fact_key`), indexes `TEXT` and `TABLE` content + metadata in an SQLite FTS5 virtual table (`memory_fts`, ranked by `bm25()`), and stores ordered decision-to-memory evidence edges in `evidence(decision_id, memory_id, ord)`.
2. **`MekoHivemind` (`store/meko.py` + `store/meko_local.py`, `MYCELIUM_HIVEMIND=meko`):**
   - Maps each legal `Residency` to its own dedicated Meko datapack (`{prefix}:in`, `{prefix}:uae`, `{prefix}:sa`, `{prefix}:global`, where `prefix = f"mycelium-{config.id}"`) so regional isolation holds at the storage boundary.
   - Talks to Meko Local REST (`/api/v1`, `MEKO_URL` defaulting to `http://127.0.0.1:7777`, auth via `MEKO_TOKEN`) using Python stdlib `urllib` with retries on `429/502/503/504`.
   - **SQLite Sidecar (`<db_path>.meko-sidecar`, override `MEKO_SIDECAR`):** Because Meko Local's search drops weak/empty queries (`score < 0.2`) and does not expose metadata-filtered newest-N listings, item-ID lookup, or graph edges, `MekoLocalClient` maintains a companion SQLite sidecar (`datapacks`, `items`, `edges`). Keyword queries run **hybrid retrieval**: Meko semantic hits first (`score >= 0.2`), topped up with exact-term matches from the sidecar for order IDs and proper names.
   - **Meko Knowledge Base integration (`kb/terms.py`):** `PayoutReconciler` cites settlement contract clauses via `kb.terms.cite()`. Under Meko, `platform-terms.md` is content-hashed (SHA-256) and uploaded once per residency datapack (`kb_add`) and queried via `kb_search`; under SQLite (or if Meko misses the clause), `cite()` falls back deterministically to the local `domain/platform_terms.py` clauses and tags `found_by: "local"` vs `"meko"`.
   - Offline tests use `InMemoryMekoClient` (`store/meko_fake.py`) and `StubMeko` (`tests/meko_stub.py`).

### Memory-read audit log (`ReadLoggingHivemind`)

Every cell receives `ctx.hivemind` wrapped in `ReadLoggingHivemind` (`runtime/organism.py`), regardless of whether the backing store is SQLite or Meko:
- Every `read()` and `query()` inserts `(company_id, reader_cell_id, memory_id, author_cell_id, kind, op, sim_time)` into SQLite's `memory_reads` table inside a single batched transaction.
- `GET /api/memory-reads` (`api/routes_memory_reads.py`) aggregates reader→author edges, separating raw orchestrator `ingest` reads from genuine **cross-cell reads** (one worker reusing another worker's memory).
- Setting `MYCELIUM_MEMORY=isolated` activates the ablation arm where each worker sees only ingested records and its own writes. In `docs/contextcon-evidence.md` (measured via `scripts/bench_contextcon.py`), shared memory lifts `PayoutReconciler` recall on synthetic platform-fault refunds from **10/14 (isolated)** to **14/14 (shared)** (and **365/365 vs 295/365** across 30 generated weeks) because `RatingsSleuth` writes `refund_cause` items that `PayoutReconciler` reads; `Council` also cites `PayoutReconciler`'s `reconciliation_report`.

---

## 6. World Engine → Router → Referee Loop

![World Engine, Router, and Referee Loop](diagrams/05-world-router-referee.svg)  
*Editable source: [`docs/diagrams/05-world-router-referee.excalidraw`](diagrams/05-world-router-referee.excalidraw)*

To avoid pure LLM role-play on quantitative operational choices, Mycelium pairs a domain simulator (**World Engine**) with a **Router** governed by an independent **Referee** that pre-registers predictions and scores against isolated held-out outcomes.

### World Engine & Driver Honesty (`backend/mycelium/world/`, `backend/mycelium/drivers/`)

- **Offline cached drivers (`backend/data/drivers/`, `drivers/state.py`):** Every `DriverValue` carries `real: bool` and `source_ref`. Real cached drivers cover Open-Meteo Hyderabad/Dubai weather (`weather_hyderabad.json`, `weather_dubai.json`), curated festival and Ramadan calendar (`calendar.json`), and India cricket match fixtures (`cricket.json`). Onion and rice mandi prices (`drivers/mandi.py`) are explicitly marked `real=False` (`ASSUMED`). Crucially, the cache separates **`forecast`** series (fed to `WorldEngine`) from **`observed`** series (fed only to `GroundTruth`).
- **Prep demand model (`world/engine.py`):** `SegmentDemandWorld` runs 500 deterministic Monte Carlo draws (`seed` hashed via CRC32 of decision/outlet/day/horizon/knobs) across 5 customer segments (`families`, `students`, `office_lunch`, `weekend_crowd`, Ramadan-only `iftar_crowd`), split into dine-in and delivery channels, with rule-agent flags for `competitor_promo` and `supplier_delay`. It returns `portions_p10 / p50 / p90`, `waste_kg_if_prep_p50`, `stockout_prob`, `capacity_portions`, `drivers_used` (computed via counterfactual switch-off sensitivity), explicit `assumptions`, and a `confidence` score discounted by both interval width and the fraction of assumed drivers.
- **Pricing what-if model (`world/pricing.py`):** Handles `decision_type="price.change"` (`price_delta_pct` in `[-30, +30]`) for Hyderabad menu items using common random numbers across baseline vs new price, segment/channel/festival elasticities (explicitly labelled `ASSUMED`), biryani-to-biryani cannibalisation recapture, and an extrapolation confidence penalty that shrinks as `|price_delta_pct|` grows.
- **Empirical-Bayes calibration (`world/calibration.py`):** `CalibratedWorld` wraps `SegmentDemandWorld` for `prep.quantity`, fitting shrunk log-space `outlet_bias` and `weekday_effect` plus per-outlet residual spread `sigma` on past `(forecast, observed)` pairs (`fit_calibration()`). It raises `ValueError` on any observation dated `>= train_end` (strict no-lookahead), excludes shocked days, tags any in-sample forecast `"IN-SAMPLE"`, and persists fitted parameters in `SqliteKV` (`demo/calibration.py`).

### Held-out Ground Truth & Package Separation (`backend/mycelium/groundtruth/`)

`HeldOutDemandGroundTruth` (`groundtruth/generator.py`) implements a structurally different generative process — a log-linear Negative Binomial (gamma-mixed Poisson) model with day-of-week tables, log-rain and quadratic-temperature responses, and stochastic shocks (`heavy_rain`, `platform_outage`, `local_event`) driven by the **`observed`** weather series — plus a separate kinked reference-price response for `price.change` (`groundtruth/pricing.py`).  
**`backend/tests/test_separation.py`** enforces statically across all `.py` files that `mycelium.world` never imports `mycelium.groundtruth` and vice versa.

### Independent Referee (`backend/mycelium/referee/`)

`SqliteReferee` (`referee/sqlite_referee.py`) creates two append-only tables (`referee_predictions`, `referee_outcomes`) and enforces four invariants:
1. **Pre-registration:** `record_outcome(decision_id, outcome)` raises `PreRegistrationError` unless `log_predictions(decision_id, decision_type, llm_pred, sim_pred)` was called earlier for that `decision_id`. Both predictions and outcomes are immutable once written.
2. **Allowed outcome sources only:** `outcome.source` must be in `ALLOWED_OUTCOME_SOURCES` (`ground_truth`, `real_series`, `owner`, `arithmetic`). Any simulator-sourced outcome raises `DisallowedOutcomeSource`.
3. **Declared scoring targets (`referee/targets.py`):** Computes absolute error (`|predicted - actual|`) on the declared numeric target (`prep.quantity`: `portions_p50` vs `portions`) and paired `world_win_rate` (ties = 0.5). Shocked outcomes are counted in `shocked_count` and excluded from `sample_count`, MAE, and win-rate unless `include_shocked=True`.
4. **Quantile reliability:** `referee.calibration()` checks empirical coverage of the World Engine's `p10`, `p50`, and `p90` quantiles (target ~80% inside `p10–p90`).

### ScoreboardRouter & Hysteresis (`backend/mycelium/router/__init__.py`)

`ScoreboardRouter` reads the Referee's `Scoreboard` and persists per-decision-type modes in `SqliteKV["router_modes"]`:
- No simulator → `LLM_ONLY`.
- `sample_count < promote_min_samples` (`20`) → `SHADOW` (incumbent acts, World Engine logged).
- `world_win_rate >= promote_min_win_rate` (`0.60`) → promotes to `WORLD_PRIMARY`.
- Once `WORLD_PRIMARY`, stays promoted until `world_win_rate < demote_win_rate` (`0.45`) — **15-point hysteresis band** prevents flapping on noisy weeks.
- **Safe exploration:** When `safe_to_explore=True` (reversible action under `explore_max_amount_inr = 2000.0`) and a deterministic `key` is supplied, a SHA-1 hash flips to the non-default predictor with `explore_rate = 0.10` and flags `explored=True`.

> **Honest v0 boundary:** In v0, the "LLM" incumbent on `prep.quantity` is **`NaiveBaseline`** (`referee/baseline.py`) — a deterministic 28-day seasonal-naive stub explicitly labelled `[llm_stub]`, not a live LLM call. `POST /api/referee/backtest` (and the story's `backtest` step) runs the full pre-registration loop (`referee/backtest.py`); `PrepForecaster` reads the resulting `Scoreboard` to pick `WORLD_PRIMARY` vs `SHADOW` (without setting `safe_to_explore=True`), while live automatic outcome capture and real-LLM forecasting remain Round 3 work.

---

## 7. LLM Chain & Cost Meter

All text generation passes through `backend/mycelium/llm/__init__.py` (`llm.complete(ctx, purpose=..., prompt=..., fallback=...)`) into the active `ChainLLM` (`backend/mycelium/llm/chain.py`), installed at API startup via `install_from_env()`.

### Fallback chain and safety bounds (`llm/chain.py`)

```text
prompt (capped at 6,000 chars)
  └─> SHA-256 DiskCache hit?  ──yes──> return cached text ("cache:<backend>", $0.00)
        │ no
        ▼ (70s total wall-clock budget across chain)
  1. AgyBackend    — `agy -p <DIRECT_PREFIX + prompt> --output-format text --mode plan --print-timeout 45s`
                     Runs inside an empty TemporaryDirectory (repo untouchable), threading.Lock() concurrency=1,
                     60s subprocess timeout, rejects error/plan markers via looks_like_error(). Logs $0.00.
        │ fail / unavailable
        ▼
  2. GeminiBackend — REST `POST .../models/{model}:generateContent` (default `gemini-flash-latest`, `GEMINI_API_KEY`)
                     Sliding-window rate limiter (10 req/min), 3 tries with 1s/2s backoff on 429/5xx, 20s timeout.
                     Logs $0.00 (free tier).
        │ fail / no key
        ▼
  3. StubLLM       — Always succeeds; returns caller's deterministic `fallback` template labelled `stub:<model>`
                     with estimated tokens (~4 chars/token) and estimated USD from `ASSUMED_PRICE_PER_MTOK`.
```

### Runtime modes (`MYCELIUM_LLM`) & Disk Cache

| Mode | Behaviour | Typical use |
| --- | --- | --- |
| `auto` *(default outside Docker)* | Builds `[AgyBackend, GeminiBackend]` filtered by `.available()`, backed by `DiskCache` + `StubLLM` fallback | Local dev with `agy` or `GEMINI_API_KEY` |
| `agy` / `gemini` | Pin to one live backend + `DiskCache` + `StubLLM` fallback | Targeted testing / warming |
| `cached` | Empty backend list + `DiskCache` (`MYCELIUM_LLM_CACHE`, default `backend/var/llm_cache.json`); misses fall back to `StubLLM` without any network/CLI call | Fast deterministic demos & recordings with real pre-warmed text (`scripts/warm_llm_cache.py`) |
| `stub` *(default in Docker & `pytest`)* | Empty backend list, no cache — pure deterministic `StubLLM` | CI, tests (`tests/conftest.py`), zero-key containers |

`DiskCache` keys entries by `sha256(f"{model}\x00{purpose}\x00{prompt}")` and writes atomically via a `.tmp` sibling + `Path.replace()`. Every completion calls `ctx.record_cost()`, persisting a `CostEntry` in `SqliteCostLedger` (`costs` table) and emitting `cost.recorded`. `GET /api/costs` reports per-cell totals (showing deterministic cells at `0 tokens`), while `GET /api/costs/backends` breaks down calls, tokens, and USD by backend prefix (`agy`, `gemini`, `cache`, `stub`, `world-engine-v0`, `deterministic`).

---

## 8. Glass-Box API & UI

### HTTP API (`backend/mycelium/api/`)

`create_app()` (`api/app.py`) binds to `127.0.0.1:8765` by default (`api/run.py`, overridable via `MYCELIUM_HOST`/`MYCELIUM_PORT`), restores any persisted World Engine calibration on startup (`demo/calibration.py::restore`), mounts `ui/dist/` as static files when present, and converts every exception (`ResidencyViolation` → 403, `UnknownTask` → 400, `ValueError`/`OverflowError` → 422, unhandled → 500 with opaque `err_` ref) into structured `{error, detail, path}` JSON without leaking stack traces.

| Area | Endpoints | Source file |
| --- | --- | --- |
| **Health & Org** | `GET /api/health`, `GET /api/org`, `POST /api/cells/{cell_id}/dial`, `POST /api/tasks` | `api/app.py` |
| **Decisions & Audit** | `GET /api/decisions`, `GET /api/decisions/{id}` (includes residency-filtered evidence trace), `GET /api/decisions/{id}/why` (one-click Markdown audit export), `POST /api/decisions/{id}/approve`, `POST /api/decisions/{id}/reject` | `api/app.py`, `api/why.py` |
| **Memory & Traces** | `GET /api/memory/{id}?as_partition=...`, `GET /api/memory-reads` | `api/app.py`, `api/routes_memory_reads.py` |
| **Evolution** | `GET /api/evolution`, `POST /api/evolution/{id}/approve`, `POST /api/evolution/{id}/reject`, `POST /api/evolution/{id}/revert`, `POST /api/demo/procurement` | `api/routes_evolution.py` |
| **World, Router & Referee** | `GET /api/forecast`, `GET /api/world/calibration`, `POST /api/whatif`, `GET /api/router/side-by-side`, `GET /api/router/modes`, `GET /api/referee/scoreboard`, `POST /api/referee/backtest` | `api/app.py`, `api/routes_whatif.py`, `api/routes_router.py`, `api/routes_referee.py` |
| **Council** | `GET /api/council`, `POST /api/council` | `api/routes_council.py` |
| **Events, Costs & Demo** | `GET /api/events?since=<seq>&limit=500`, `GET /api/costs`, `GET /api/costs/backends`, `GET /api/llm/status`, `POST /api/demo/seed-week`, `POST /api/demo/story` (serialized with `asyncio.Lock`), `POST /api/demo/calibrate` | `api/app.py` |

### Glass-Box React UI (`ui/src/`)

Built with React 18, TypeScript, and Vite (`ui/package.json`), the UI (`ui/src/App.tsx`, `ui/src/api.ts`, `ui/src/styles.css`) uses **incremental HTTP polling** (`usePoll` every 3s for org/decisions/costs/evolution/council, 5s for memory reads, 12s for scoreboard, plus cursor-based `GET /api/events?since=lastSeq` up to 20,000 events) rather than WebSockets. Key panels:

- **`OrgGraph.tsx`:** Live cell hierarchy with split/federate/hibernate badges, per-capability `SUGGEST / APPROVE / AUTO` dials, and replay highlight state.
- **`Ledger.tsx` & `DetailPanel.tsx`:** Filterable decision queue with inline Approve/Reject modals, PolicyGuard verdicts and matched human-touch lines, evidence memory previews, and Markdown `why` export.
- **`EvolutionPanel.tsx` & `Replay.tsx` (`replay.ts`):** Inspects every `EvolutionRecord` (rule thresholds, `metrics_before` vs `metrics_after`, approve/reject/revert controls) and scrubs `seq` history to reconstruct past org graphs client-side (`cellsAt()`).
- **`Scoreboard.tsx`, `RouterCard.tsx`, `ForecastCard.tsx`, `WhatIf.tsx`:** Displays MAE, win rate with 45%/60% hysteresis markers, quantile calibration bars, explicit `REAL`/`ASSUMED` driver chips, and zero-write pricing/prep what-ifs.
- **`Council.tsx` & `MemoryTraces.tsx`:** Shows multi-lens debate positions with clickable evidence memory IDs and visible dissent, plus a reader→author cross-cell memory flow graph.
- **Persistent honesty cues:** Header displays a `SYNTHETIC` chip, simulated clock (`sim_time`), and `CostMeter` showing both per-cell tokens and per-backend spend (`agy`, `gemini`, `cache`, `stub`, `World Engine`).

### Regenerating Architecture Diagrams

All five diagrams in `docs/diagrams/` are stored as valid Excalidraw v2 JSON (`roughness: 1`, `fontFamily: 1` Virgil) and exported headlessly on `linux/arm64` via `roughjs` in [`scripts/diagrams/export.mjs`](../scripts/diagrams/export.mjs) (all colours are centralized in the `PALETTE` constant at the top of `export.mjs` so branding updates require editing one object):

```bash
cd scripts/diagrams && npm install
node scripts/diagrams/export.mjs          # exports all docs/diagrams/*.excalidraw -> .svg
```

---

## 9. Tests & Deployment

### Automated test suite (`backend/tests/`)

Running the full suite from the repo root:

```bash
PYTHONPATH=backend .venv/bin/pytest backend/tests -q
```

Verified result (baseline run prior to parallel fission work): **245 passed, 4 skipped** (249 tests collected across 33 test modules; the 4 skipped tests require a live local Meko server). An `autouse` fixture in `backend/tests/conftest.py` pins `MYCELIUM_LLM=stub` and unsets `GEMINI_API_KEY` so tests never hit the network or `agy`.

Notable architectural invariant suites:
- **`test_separation.py`:** Statically asserts `mycelium.world` and `mycelium.groundtruth` never import each other.
- **`test_contracts.py` & `test_store.py`:** Validates `PolicyGuard` precedence, residency isolation, `validate_global_aggregate()`, contradiction detection, FTS5 search, and restart durability.
- **`test_meko.py`, `test_meko_local.py`, `test_terms_kb.py`:** Verifies `MekoHivemind` parity with `SqliteHivemind`, sidecar hybrid search/listings, residency datapack isolation, and Knowledge Base clause fallback.
- **`test_shared_memory_claims.py` & `test_memory_reads.py`:** Verifies cross-cell recall uplift (`RatingsSleuth` → `PayoutReconciler`) and `memory_reads` logging.
- **`test_evolution.py`, `test_evolution_fixes.py`, `test_federation.py`, `test_reclaim.py`, `test_feedback_loop.py`:** Covers `split.v1`, `revert`, `federate.v1`, `retire.v1`/hibernate/wake, `reclaim.v1`, staleness checks, and owner rejection feedback memory.
- **`test_world.py`, `test_pricing.py`, `test_calibration.py`, `test_calibration_wiring.py`, `test_referee.py`, `test_router.py`:** Verifies Monte Carlo determinism, no-lookahead calibration, pre-registration immutability, disallowed-source rejection, and Router hysteresis.
- **`test_api.py`, `test_api_bad_input.py`, `test_hardening.py`, `test_story.py`, `test_umrah.py`, `test_llm.py`:** End-to-end HTTP routes, error hardening, both synthetic company stories, and LLM fallback/cache behaviour.

### Packaging & Deployment (`Dockerfile`, `scripts/deploy.sh`, `docs/deploy.md`)

- **Multi-stage, multi-arch container (`Dockerfile`):** Stage 1 (`node:22-slim`) runs `npm ci && npm run build` for `ui/`; Stage 2 (`python:3.12-slim`) installs `backend/` (pure Python deps: `pydantic`, `fastapi`, `uvicorn`), copies `backend/data` (bundled offline driver cache) and `ui/dist`, creates non-root user `mycelium` (UID 10001), exposes port `8765`, mounts `/data` for `mycelium.db` and `llm_cache.json`, and configures a `/api/health` Docker `HEALTHCHECK`. Works natively on both `linux/arm64` and `linux/amd64`.
- **Local Docker & cloud dry-run script (`scripts/deploy.sh`):**
  - `./scripts/deploy.sh local [biryani|umrah]` builds and runs the container bound strictly to `127.0.0.1:8765` with a persistent Docker volume (`MYCELIUM_LLM=stub` by default; `MYCELIUM_LLM=cached` replays pre-warmed completions from `/data/llm_cache.json`).
  - `./scripts/deploy.sh fly [biryani|umrah]` and `./scripts/deploy.sh render [biryani|umrah]` print ready-to-run deployment commands for [`fly.toml`](../fly.toml) (single machine `--ha=false` + 1 GB persistent volume in `bom`) and [`render.yaml`](../render.yaml) (Docker Blueprint in `singapore`; note free tier has ephemeral disk) without making any network calls.
- **Current status:** As recorded in [`docs/deploy.md`](deploy.md), **nothing is publicly deployed yet**; all container and cloud templates remain local/unapplied pending owner approval and pre-public checklist sign-off.
