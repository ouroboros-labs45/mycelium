# Mycelium interfaces v0

Status: **SIGNED OFF v0, FROZEN** (friend-a 2026-12-21 19:13 IST, Minhaj 2026-12-21 20:21 IST). Changes after this need a v0.x note + both OKs. Built on friend-a's Step 1 draft (21 Dec).
Source of truth in code: `backend/mycelium/contracts/` (pydantic v2 models + `typing.Protocol`s).
If this doc and the code disagree, the code wins and this doc gets fixed in the same commit.

Stack (locked 21 Dec): Python 3.11+ / FastAPI, SQLite behind the Hivemind interface (Meko adapter in P3),
Vite + React glass-box UI. One process in v0: in-process async event bus, SQLite file for everything durable.

## 0. What changed vs friend-a's draft

| Area | friend-a draft | v0 here | Why |
|---|---|---|---|
| Company config | — | `CompanyConfig` with `reward_weights`, `human_touch_lines`, `autonomy_defaults`, `evolution` params | Per-company reward mix + hard lines in code |
| PolicyGuard | `check(cell, action) -> Allow/RequireApproval/Deny` | same, plus `executor` (cell/human), matched line ids, reasons; reference impl shipped | One implementation of the hard lines, tested |
| Autonomy | `suggest/approve/auto` strings | ordered `IntEnum` SUGGEST<APPROVE<AUTO | Delegate/reclaim = ±1 step; cap = min() |
| Hivemind | write/read/query/check_contradictions/trace | + `requester_partition` on reads, `link(decision, memory_ids)`, `kind`, `synthetic` flag, TABLE modality | Residency enforced on read too; glass box labels synthetic data |
| Events | 8 types | + denied/rejected, memory.*, policy.violation, cost.recorded, evolution.*, council.*; `seq` + `sim_time` | Replay needs total order + sim clock |
| DecisionRecord | as drafted | + `rationale`, `policy` verdict, `reward_estimate`, `cost_usd`, `council_id`, typed `Prediction`/`Outcome` | Ledger → evidence → outcome in one record |
| Evolution | event types only | `EvolutionRecord` (reason, rule checks, evidence, metric snapshot before/after) + rules v1 (§8) | Every org change explainable + reversible |
| World Engine | simulate(decision, horizon, snapshot) | same, typed `SimDecision`/`StateSnapshot`/`DriverValue(real: bool)`; separate `GroundTruth` protocol | Synthetic ground-truth trap |
| Router | as drafted | + `explored` flag, `RouterParams` with promote/demote hysteresis + safe exploration bounds | Bandit problem, no flapping |
| Referee | as drafted | + pre-registration rule, allowed outcome sources, shocked samples counted separately | Honest scoring |
| Council | — | `CouncilSession` / `Position` with evidence + dissent | Owner question demo |
| Cost meter | token_cost field | `CostEntry` + `CostLedger` | Feeds worker-cap rule + ContextCon numbers |

## 1. Primitives (`common.py`)
- ids: `new_id(prefix)` → `dec_…`, `mem_…`, `cell_…`, `evt_…`, `evo_…`, `sim_…`, `cns_…`.
- Two clocks on everything: `sim_time` (drives replay, all business dates) and `wall_time` (cost meter).
- `Residency = IN | UAE | GLOBAL`. `Partition{id, kind: global|dept|branch, residency, parent_id}`;
  ids `global`, `dept:<name>`, `branch:<name>`.
- `Money{amount: Decimal, currency: INR|AED}`. Decimal because payout reconciliation is exact arithmetic.

## 2. Cell (`cell.py`)
```
Cell{id, company_id, name, role: orchestrator|council|dept_head|worker|front_desk, parent_id,
     partition_id, capabilities[str], autonomy{capability -> SUGGEST|APPROVE|AUTO},
     status: active|hibernating|merged|retired, merged_into_id, token_budget_daily, model}
Task{id, company_id, kind, partition_id, payload}
CellRuntime.handle(task, ctx) -> list[DecisionRecord]   # proposes only; never executes side effects
CellRuntime.on_event(event, ctx)
CellContext: hivemind, bus, world, guard, costs, clock, execute(decision) -> DecisionRecord
```
Capabilities are dotted (`payout.raise_dispute`). Missing dial = SUGGEST (new cells start centralised).
Autonomy meanings: SUGGEST = cell drafts, human executes. APPROVE = cell executes after a human yes.
AUTO = cell executes, human notified and can reclaim.

## 3. Company config (`config.py`)
```
CompanyConfig{id, name, synthetic, partitions[], reward_weights{RewardTerm -> w}, human_touch_lines[],
              autonomy_defaults{capability -> dial}, evolution: EvolutionParams, inr_per_usd, fx_to_inr}
RewardTerm = margin | cash | customer | waste | staff_load | compliance | token_cost   (weights >= 0, sum 1)
HumanTouchLine{id, description, rule: require_approval|human_only|forbid,
               capabilities[prefix], action_kinds[], min_amount (INR), external_facing?, partitions[], tags[]}
```
A line matches when ALL its set fields match (AND). Seed: `backend/mycelium/seed/company.json`
(SYNTHETIC "Dum & Co. Biryani": 4 Hyderabad branches + Dubai Karama, finance/kitchen/procurement depts).

## 4. PolicyGuard (`policy.py`, reference implementation)
`check(cell, action) -> PolicyVerdict{verdict: allow|require_approval|deny, executor: cell|human|none,
effective_autonomy, matched_line_ids, reasons}`. Runs in `ctx.execute()` before ANY side effect. Order:
1. cell not ACTIVE → deny. 2. capability not granted → deny.
3. residency: a cell may act only on partitions of its own residency or GLOBAL; a GLOBAL-home cell may not
   act on `personal_data` outside GLOBAL (the UAE cell does that) → deny.
4. human-touch lines (built-ins + config): any `forbid` → deny; otherwise cap = min over matched lines
   (`require_approval` → APPROVE, `human_only` → SUGGEST).
5. effective = min(cell dial, cap). AUTO → allow; APPROVE → require_approval/executor cell;
   SUGGEST → require_approval/executor human.

Built-in lines (no config can remove them): irreversible + external-facing → approval;
`staff` tag → human only; `food_safety` tag → human only.
Amounts in other currencies are converted with `fx_to_inr` before comparing to `min_amount`.

## 5. Hivemind (`hivemind.py`)
```
MemoryItem{id, company_id, partition_id, residency, modality: text|table|pdf|image, kind, content,
           metadata, source_ref, author_cell_id, created_at(sim), supersedes_id, synthetic}
write(item, actor_cell_id) -> id          # residency must match partition (GLOBAL may go anywhere)
read(id, requester_partition) -> item     # raises ResidencyViolation
query(q, requester_partition, partitions?, modalities?, kinds?, k) -> [item]
check_contradictions(item) -> [Conflict{existing_id, new_id, field, existing_value, new_value}]
link(decision_id, memory_ids); trace(decision_id, requester_partition) -> [item]
```
Read visibility: IN partitions see IN + GLOBAL; UAE partitions see UAE + GLOBAL; `global` sees GLOBAL
(plus allowlisted numeric aggregates the UAE cell published as GLOBAL, see §14.3). Violations raise + emit `policy.violation`.
v0 query = SQLite FTS5 keyword + filters (no embeddings yet); Meko adapter implements the same Protocol.
Facts are never overwritten: a new item `supersedes_id` the old one so traces stay valid.

## 6. Event bus (`events.py`)
`Event{id, company_id, type, source_cell_id, partition_id, payload, sim_time, wall_time, seq}`.
`publish(event)` appends to the SQLite event log (assigns `seq`) then fans out; `subscribe(type|'*', handler)`;
`replay(company_id, since_seq, until_sim_time)`. Types: task.received, decision.{proposed, approved,
rejected, executed, denied}, outcome.observed, memory.{written, conflict}, policy.violation, cost.recorded,
evolution.proposed, cell.{split, merged, retired, hibernated}, control.changed, council.{opened, resolved}.
The glass box subscribes `'*'` over a websocket; replay = re-render from the log.

## 7. Decisions, predictions, outcomes, cost (`decision.py`)
```
ProposedAction{kind, capability, params, amount: Money?, target_partition, external_facing, reversible, tags, draft}
Prediction{source: llm|world, outcomes{metric->float}, confidence 0..1, horizon_days, drivers_used, assumptions, rationale}
Outcome{source: ground_truth|real_series|owner|arithmetic, values, observed_at, external_shocks, note}
DecisionRecord{id, company_id, cell_id, partition_id, decision_type, capability, proposed_action, rationale,
  evidence_memory_ids, llm_prediction?, world_prediction?, routed_to: llm|world|shadow|none, route_rationale,
  policy: PolicyVerdict?, approval_status: proposed|auto|pending|approved|rejected|denied|executed,
  approved_by, token_cost, cost_usd, reward_estimate{term->delta}, actual_outcome?, council_id?,
  created_at, resolved_at?}
CostEntry{id, company_id, cell_id, decision_id?, model, tokens_in, tokens_out, cost_usd, wall_time, purpose}
DecisionLedger.put/get/list; CostLedger.record/summary
```
Records are immutable; an update is `model_copy(update=…)` + `put`. Payout reconciliation decisions use
`routed_to=none` and `Outcome.source=arithmetic` (deterministic, per friend-a's note).

## 8. Evolution (`evolution.py`) — record + rules v1
```
EvolutionRecord{id, company_id, kind, axis: differentiation|control, rule_id, status: proposed|approved|applied|rejected|reverted,
  subject_cell_ids, result_cell_ids, control_changes[{capability, from_level, to_level, from_cell_id, to_cell_id}],
  reason, checks[{name, value, threshold, passed}], evidence_memory_ids, evidence_decision_ids,
  metrics_before: MetricSnapshot, metrics_after?, est_reward_gain, est_added_cost_usd_per_day,
  requires_owner, approved_by, reverts_id, created_at, applied_at}
MetricSnapshot{window_start, window_end, cells{cell_id -> CellMetrics}, org_tokens_per_day, active_cells}
CellMetrics{tasks, task_clusters{label->n}, approval_rate, override_rate, incidents, referee_rel_error, tokens, cost_usd, reward}
EvolutionEngine.evaluate(company_id, snapshot, history) -> [proposed]   # pure
EvolutionEngine.apply(record) / revert(record_id, reason)
```
Evaluated once per window (`window_days`, default 7 sim days). All thresholds live in `EvolutionParams`.

**Axis 1 — differentiation**
- **SPLIT (split.v1)** a cell splits into its top-2 task clusters when ALL hold:
  tasks ≥ `split_min_tasks` (40) in the window; each of the top-2 clusters ≥ `split_min_cluster_share` (30%);
  this held for `split_sustain_windows` (2) consecutive windows; quality signal is degrading
  (override_rate up or referee error up vs previous window) **or** the cell's tokens/task exceed its budget;
  `est_reward_gain / est_added_cost ≥ split_min_gain_per_cost` (1.5, both in INR);
  `active_cells + 1 ≤ max_cells` (12) and projected org tokens/day ≤ `daily_token_budget`;
  no restructure touched this cell in the last `cooldown_windows` (2).
  Children inherit the parent's memory access and partition, get the cluster's capabilities, and start at
  **SUGGEST** (a split never hands over control; that's axis 2). Parent becomes their dept head or retires
  if it has nothing left. Splitting a dept head needs the owner.
- **MERGE (merge.v1)** a child carrying < `merge_max_share` (10%) of its parent group's load for
  `merge_sustain_windows` (3), or whose reward/cost is below its sibling average for 3 windows, merges into
  its parent or nearest sibling. Memory stays (status=merged, `merged_into_id`). Needs the owner.
- **RETIRE / HIBERNATE (retire.v1)** no tasks for `retire_idle_windows` (4) → retire; if its task kinds
  are seasonal (e.g. iftar prep), hibernate instead and wake on the first matching task. Hibernate auto-applies (owner notified); retire and merge need the owner.
- **Hysteresis**: enter split at ≥30% share for 2 windows; merge only at <10% for 3 windows. The gap plus
  the cooldown means one weird week can't make the org flap.

**Axis 2 — control**
- **DELEGATE (delegate.v1)** per (cell, capability): ≥ `delegate_min_decisions` (20) in the window,
  owner approval-unchanged rate ≥ 95%, zero incidents, referee relative error ≤ 15% (where predicted) →
  dial +1 step. Never above the cap the human-touch lines impose (the guard would cap it anyway).
  APPROVE→AUTO needs the owner (`control.to_auto`).
- **RECLAIM (reclaim.v1)** any incident (rejected-after-execute, attempted violation, outcome error over
  bound) → dial −1 step immediately, no owner needed. Fast down, slow up. v0.2: two owner rejections
  *with a stated reason* on one cell+capability within 7 days also count (never below SUGGEST; the pair is
  consumed so the next step needs two fresh ones). Splittable cells are exempt: their rejections feed
  split.v1 first (specialise before reclaiming).
- **FEDERATE (federate.v1)** a branch whose residency differs from its controller's (Dubai = UAE) or that
  has its own rule set gets a local cell in its partition, and control over that branch's capabilities
  moves to it (`control_changes` with from/to cell). Always needs the owner.
- **FISSION (fission.v0, v0.2, behind `MYCELIUM_FISSION=1`)** one org's Hivemind divides into two independent
  orgs (a family business splitting) by an explicit, auditable `FissionPlan` (docs/fission.md). Additive:
  `EvolutionKind.ORG_FISSION = "org.fission"`. Always PROPOSED first, always owner-gated (`approved_by` must be
  `"owner"`; a rule can never apply it); `evidence_memory_ids` = a capped sample of the items the owner is
  deciding about. Nothing else in the contracts changes.

Every applied record emits its event (`cell.split`, `cell.merged`, `control.changed`, …) with the record as
payload, and is reversible (`revert` writes a new record with `reverts_id`). `metrics_after` is filled one
window later so the glass box can show whether the change paid off.

## 9. World Engine (`world.py`)
```
DriverValue{driver, kind: mandi_price|weather|ramadan|festival|cricket|platform, location, day, value, unit, real: bool, source_ref}
StateSnapshot{company_id, sim_time, outlets{id->state}, drivers[]}
SimDecision{decision_type, outlet_id, knobs{name->float}}
SimulationResult{id, prediction: Prediction(source=world), segments{segment->outcomes}, n_samples, seed, narrative}
WorldEngine.simulate(decision, horizon_days, state) -> SimulationResult
DriverFeed.get(driver, location, start, end) -> [DriverValue]
GroundTruth.observe(decision, day) -> Outcome   # separate package, separate params
```
Rules (mandatory): real drivers (Agmarknet onion/rice, weather, Ramadan/iftar + prayer times, festivals,
cricket); segment demand model (families, students, office lunch, iftar crowd); competitors/suppliers as
rule agents; LLM only for `narrative` and edge cases, never the numbers. Confidence always shown;
anything assumed goes into `assumptions` and `DriverValue.real=False`, and the UI labels it.
**Ground truth is separate**: `mycelium.groundtruth` must not import `mycelium.world` (and vice versa);
a test enforces it. It uses held-out real series (later weeks of mandi prices, observed weather vs forecast)
plus its own demand process with different structure/params. Referee rejects outcomes sourced from the sim.

## 10. Router (`router.py`)
`route(decision_type, llm_pred, sim_pred, scoreboard, safe_to_explore) -> RouteDecision{selected, mode, explored, rationale}`.
Modes per decision type: `llm_only` → `shadow` (default) → `world_primary`. Promote when ≥20 scored
samples and world win-rate ≥ 0.6; demote below 0.45 (hysteresis). Exploration (10%) only when the action
is reversible and under INR 2,000, and it's flagged `explored=True` in the ledger.

## 11. Referee (`referee.py`)
`log_predictions(decision_id, type, llm_pred, sim_pred)` must come before `record_outcome(decision_id, outcome)`
(pre-registration). Outcome sources allowed: ground_truth, real_series, owner, arithmetic.
`scoreboard(type?, since?, include_shocked=False) -> {type: ScoreRow{sample_count, shocked_count, llm_mae,
world_mae, world_win_rate}}`. Shocked samples are counted and shown, excluded from win-rate by default.
Known limits shown in the UI: only the taken branch is observed (bandit); small samples; synthetic company.

## 12. Council (`council.py`)
`convene(question, member_cell_ids) -> CouncilSession{question, chair_cell_id, member_cell_ids,
positions[{cell_id, stance, argument, evidence_memory_ids, world_sim_id, round}], recommendation, dissent,
decision_id, status, max_rounds=2}`. The owner decides; the recommendation becomes a DecisionRecord.

## 13. HTTP surface for the glass box (Step 2, sketch, not frozen)
`GET /api/org` (cells + dials) · `GET /api/decisions?…` · `GET /api/decisions/{id}/trace` ·
`POST /api/decisions/{id}/approve|reject` · `PATCH /api/cells/{id}/autonomy` · `GET /api/evolution` ·
`GET /api/costs` · `GET /api/referee/scoreboard` · `POST /api/world/simulate` · `WS /api/events` (live + replay).

## 14. Sign-off decisions (friend-a, 2026-12-21)
1. SPLIT clustering: task `kind` prefix + LLM label in v0 (deterministic, no embedding infra before 28 Dec, explainable in the glass box). Embeddings maybe later.
2. MERGE stays owner-gated (structural). Seasonal HIBERNATE auto-applies with an owner notification (lossless; wakes on the next matching task). RETIRE stays as in retire.v1.
3. Dubai publishes daily GLOBAL aggregates, but only as `kind="aggregate"` TABLE rows whose fields come from the numeric-only allowlist `GLOBAL_AGGREGATE_FIELDS` (period_start, period_end, outlet_id, revenue, order_count, waste, avg_rating, currency). No PII, customer ids or raw invoices. `validate_global_aggregate()` enforces this on every GLOBAL write from an IN/UAE partition (raises `ResidencyViolation`, emits `policy.violation`).
4. Meko adapter notes for P3: (a) map residency/partition_id to separate Meko namespaces or stores so IN/UAE isolation holds under Meko; (b) TABLE modality, `check_contradictions` and `link()`/`trace()` live in the adapter layer (or a companion SQLite metadata store), not assumed native to Meko.

---
## v0.1 additive notes (22 Dec, pending friend-a + Minhaj OK; nothing existing changed)
- `Residency.SA` (Saudi), used by the second seed `co_umrah_demo` (partition `branch:makkah-ops`). SQLite and Meko visibility: SA → {SA, GLOBAL}.
- `EventType.CELL_WOKEN = "cell.woken"`, emitted with a `wake.v1` EvolutionRecord when a hibernating seasonal cell gets its first matching task again. `hibernate_v1` implements the §8 retire.v1 rule: a seasonal cell auto-hibernates, a non-seasonal one gets a RETIRE proposal that needs the owner.

---
## v0.1 changelog: where the code differs from this spec (23 Dec)
Additive notes only. The frozen sections above are not edited; where the code differs, the code is the current behaviour and this list is the record. Found while writing `docs/architecture.md`.

**HTTP surface (§13 was a sketch):**
- No `WS /api/events`. The UI polls `GET /api/events?since=<seq>&limit=500` every 3 s; replay uses the same endpoint from `since=0`.
- `PATCH /api/cells/{id}/autonomy` is `POST /api/cells/{cell_id}/dial`.
- `GET /api/decisions/{id}/trace` is `GET /api/decisions/{id}` (evidence trace inline) plus `GET /api/decisions/{id}/why` (markdown export, `?download=1`).
- `POST /api/world/simulate` is `POST /api/whatif`. Calibration is `GET /api/world/calibration`, and `GET /api/forecast` serves the prep forecast.
- Added routes:
  - Evolution: `POST /api/evolution/{id}/approve|reject|revert`.
  - Council: `GET|POST /api/council`.
  - Router: `/api/router/{side-by-side,modes,backtest}`.
  - Referee: `/api/referee/scoreboard`.
  - Memory reads: `/api/memory-reads` (who read whose memory) and `GET /api/memory/{id}`.
  - Status: `GET /api/costs/backends`, `GET /api/llm/status`, `GET /api/health`.
  - Demo: `POST /api/demo/{story,seed-week,calibrate,procurement}`.
  - Fission, flag-gated (404 unless `MYCELIUM_FISSION=1`): `/api/fission/{status,preview,propose,{id}}`.
- `GET /api/org` always returns `company.synthetic: true` (the seed is synthetic). It does not yet read `config.synthetic`.

**Evolution rules (§8):**
- `split.v1` worker cap: the parent stays on as `dept_head` and two children are added, so the check is `active_cells + pending_cells + 2 <= max_cells` (spec says `active_cells + 1`). Pending (proposed, not yet approved) cells count against the cap. `federate.v1` uses the same cap with `+ n_new`.
- `split.v1` does not use `referee_rel_error` yet (`evolution/metrics.py` leaves it `None`).
- `merge.v1` and `delegate.v1` are not auto-fired. MERGE happens through an owner `revert` of a split (`OrgEvolution.apply()` raises `NotImplementedError` for a MERGE record), and dial increases are manual, owner only. No rule ever raises a dial.
- `reclaim.v1` fires on 2 owner rejections with a reason, same cell and capability, within 7 days. It lowers the dial by 1, never below SUGGEST, and exempts splittable cells. It does not yet fire on PolicyGuard violations or Referee error over bound (see the v0.2 RECLAIM note).
- `org.fission` (v0.2, flag-gated): memory-only split of one org into two, owner approval only. See `docs/fission.md`.

**Hivemind (§5):** Meko is implemented behind `MYCELIUM_HIVEMIND=meko` (`store/meko.py` + `store/meko_local.py`), with a SQLite sidecar for TABLE rows, `link()`/`trace()` and the memory-read log, as §14.4 planned. `Residency.SA` is live (v0.1 note above).

**Router / World (§9–10):**
- `prep.quantity` forecasting (PrepForecaster, backtest, `/api/router`) uses `NaiveBaseline` as the LLM incumbent, a deterministic stand-in. The LLM chain (agy → Gemini → stub, with disk cache and `MYCELIUM_LLM=cached`) only writes text drafts and narrative.
- PrepForecaster does not pass `safe_to_explore=True` and does not log live predictions to the Referee. The Referee is fed by backtests and the story.
- The pricing decision type is `"price.change"` in code (`world/pricing.py`, council, whatif), not `"pricing.change"` as in the `contracts/world.py` comment. Code wins.

**Ids:** Council records use the prefix `cou_`, not `cns_` from `common.py`.
