# Adding a business to Mycelium

Mycelium serves several synthetic businesses from one process (`MYCELIUM_BUSINESSES=biryani,umrah,…`). Each one is
fully separate: its own database file, organism, hivemind and residency partitions, decision ledger, event log and
cost meter. This page says what a new business needs, step by step, and is plain about what is **not** generic yet.

All businesses are synthetic and must be labelled so (`synthetic: true`, "SYNTHETIC demo company" in the name).
Say "the delivery app", never a real company name, in any text you add.

## What is generic and what is not

| Part | Generic? | Where it lives |
|---|---|---|
| Orchestrator, routing, hivemind, residency checks, decision ledger, autonomy dial, human-touch lines | Yes, driven by the company file | engine |
| Evolution rules (split / sleep / wake / federate), rule checks, owner approvals | Yes, rules read any cell's records | `evolution/` |
| Shape story, team list, front-page bundle, headline case | Yes, read from stored records; wording comes from the profile | `shape/`, `api/multi.py` |
| Day-0 team | Yes **if** it only uses existing cell kinds (profile `cells`); otherwise a code plan | profile, or `runtime/plan_<id>.py` |
| A story of "load data, then run these tasks" | Yes (profile `data` + `story`) | `demo/story_declared.py` |
| **Cell kinds** (the helpers that do the work) | **No. Domain code.** Each kind hard-codes its task names, memory kinds, wording and currency | `cells/*.py` |
| **Synthetic data generators** | **No.** Python, with names and prices written in | `synth/*.py` |
| **Owner simulator** (the "no, that offer is insulting" signal that makes a helper split) | **No.** Python per business | `demo/*.py` |
| Countries (`Residency`) and currencies (`Currency`) | **No.** They are enums in the signed-off contracts (`IN`, `UAE`, `SA`, `GLOBAL`; `INR`, `AED`) | `contracts/common.py` |
| Scripted story with evolution beats | **No.** A step list in Python per business | `demo/story_<id>.py` |

The honest summary: **the engine and the front-page story are generic; the work a business actually does is code.**
A business made only of existing cell kinds and your own data is config. Anything that needs a new kind of work, or
needs to *show the team changing shape*, needs code. See "Measured" at the end.

## Path A: config only (existing cell kinds)

You need three files and no Python. `tailor` in the repo is a complete working example.

1. **Company file** `backend/mycelium/seed/<id>.json` (or any folder named in `MYCELIUM_SEED_DIR`). Validated by
   `CompanyConfig`:
   - `id` (`co_<id>_demo`), `name` ending in "(SYNTHETIC demo company)", `synthetic: true`.
   - `partitions`: always a `global` one; each with a `residency` from the enum above. A partition's residency
     decides where its data may live.
   - `reward_weights` (must sum to 1.0), `human_touch_lines` (rules that always need the owner, or forbid an
     action), `autonomy_defaults` (starting dial per capability), `evolution` (`split_min_tasks`,
     `retire_idle_windows`), `fx_to_inr`.
2. **Profile** `backend/mycelium/seed/profiles/<id>.json` (same file name). Without it the business still runs, but
   the front page shows engine names. Keys:
   - `name`, `description` (one line), `owner` ("the owner").
   - `jobs`: engine cell name → plain job name ("Procurement Haggler" → "Buying"). `clusters`: cluster label →
     plain label. `branches`: partition id → `{label, region}`. `task_names`: task kind → plain phrase.
   - `cells`: the day-0 team, each `{id, kind, name, role, partition, capabilities}`. `kind` must be an existing
     cell kind (`cells/__init__.py` `RUNTIMES`).
   - `data`: records to load, `[{kind, partition, residency, modality, id_field, date_field, tags_field,
     metadata_fields, items:[…]}]`. The records must have the shape the chosen cell kind reads.
   - `story`: tasks to run after loading, `[{id, title, task:{kind, partition, payload}}]`.
   - `case`: optional wording for the front page's headline case (see below). Leave it out if none applies.
3. **Run it:** `MYCELIUM_BUSINESSES=biryani,tailor python -m mycelium.api.run`. The business is discovered by file
   name; no registry edit. Press its story button (`POST /api/b/<id>/demo/story`).

Check: `GET /api/businesses` lists it; `GET /api/b/<id>/decisions` shows its decisions;
`GET /api/businesses/<id>/front` is the front page bundle.

## Path B: a new kind of work (needs code)

Do Path A's files, then add:

1. **A cell kind** in `cells/<kind>.py`: subclass `BaseCell`, set `kind` and `task_prefixes`, implement `handle()`
   (returns `DecisionRecord`s) and `apply()` for approved actions; register it in `cells/__init__.py`. If the cell
   should be splittable, set `splittable = True` and put a `cluster` in each decision's `proposed_action.params` (the
   evolution engine groups work by that label) and read the cell's scope from its capabilities, as
   `procurement_haggler` and `hotels_desk` do.
2. **Seasonal helpers** set `seasonal = True` so an idle one sleeps instead of being retired. The first matching new
   task wakes it.
3. **A data generator** in `synth/<id>.py` that turns a seed number into memory items. It must be deterministic.
4. **An owner simulator and a story** in `demo/<id>.py` / `demo/story_<id>.py` (`STEPS` and `async run_step`).
   The shape only changes if the simulated owner pushes back on one kind of work. This is the part that makes
   the demo move, and it is written by hand per business.
5. **A new currency or country** is a change to the v0 contracts (`Currency`, `Residency`), not config. Treat it as
   an additive interface change and get it signed off.
6. **A day-0 plan** in `runtime/plan_<id>.py` only if the profile's `cells` list cannot say it.

## Things people forget

- **Residency:** a partition only accepts data with its own residency (or `GLOBAL`). A cell on a Saudi partition
  cannot read Indian data and the reverse, in any business.
- **Public mode** (`MYCELIUM_PUBLIC=1`): live LLM backends are switched off; text comes from the cache
  (`backend/data/llm_cache.seed.json`, copied to `MYCELIUM_LLM_CACHE` on first boot). For a new business, warm the
  cache first (`scripts/warm_llm_cache.py <id>`); until then its drafts fall back to the stub text. Rate limits and
  the "no secrets" rules are shared by all businesses.
- **Databases:** the default business keeps `MYCELIUM_DB`; every other one gets `<stem>-<id>.db` beside it. Delete a
  business's file to reset only that business.
- **Wording:** the front page uses plain words, no engine terms. Put them in the profile, not in code. The headline
  case needs a decision type whose params name the counterparty, the ask, the offer and the basis (`profile.case`);
  a business without such a decision type just has no headline case.
- **Dates** in the shape story come from the simulated calendar, not the real one. The response says so.
- **Tests to copy:** `tests/test_multi_business.py` (isolation, no data crossing, third business) and
  `tests/test_parallel_reads.py`.

## Measured: how much did the third business take?

`tailor` (Thimble & Thread Tailors, a synthetic neighbourhood tailoring shop whose bulk clients pay on credit):

- **New business-specific code: none.** No cell kind, generator, owner simulator or story script.
- **New config:** a 58-line company file and a profile of about 270 lines, almost all of it the 15 invoices.
- **New generic code, written once for every future business:** about 120 new lines (seed discovery 48, a declared day-0 plan 17, a declared story 53, plus small edits; 
  nothing in them names tailoring).
- **What it does:** boots, loads its invoices, runs the existing customer-credit helper, and the shop's own "never
  chase a family friend" line blocks one reminder.
- **What it does not do:** it never changes shape. The credit helper cannot be split, put to sleep or woken, because
  nothing in its work has two kinds, an owner who pushes back, or a quiet season. Its shape story is empty and it has no
  headline case. It reuses a cell kind written for the biryani business (its record kind is still called
  `catering_invoice`), so it is a weak test of generality, not a strong one.

For comparison, Noor Umrah Tours, the business that *does* change shape, took about 1,140 lines of code (three cell
kinds, a 359-line data generator, an owner simulator, a story script, a plan) plus a 44-line company file.

So the true answer to "is it config only?" is: **running a business is config; making it show the engine adapting is
code.** Do not show `tailor` in the demo: it holds up as a test, not as a story.
