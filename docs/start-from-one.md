# Start from one cell (synthetic demo)

Off by default. With `MYCELIUM_START_FROM_ONE=1` (or `bootstrap(..., grow=True)`, or the sandbox call below) a business begins with **only its coordinator**. The other helper types stay written down as dormant specs in the stored state and are started by the engine when their first piece of work arrives.

## What is real, what is not
- **Helper types are predefined** (in `runtime/bootstrap.py`, `runtime/plan_umrah.py`, or a business's profile). The engine decides *when* one is needed, not what kinds exist.
- **The growth rule starts the helper**, not the coordinator. In `Organism.route()`, if no active or sleeping helper handles a task, `_grow_for` matches a dormant spec by task prefix and calls `OrgEvolution.grow` (`grow.v1`).
- **No timers, no script.** A helper appears only when a task of its kind is submitted. Without supplier quotes in the data, no buying helper exists (`tests/test_grow.py`).
- **Order comes from the data.** The seeded stories feed tasks in a fixed order, so the order of arrival is the story's order, not a clock.
- Every start is an `EvolutionRecord` of the additive kind `cell.grown`: rule `grow.v1`, status `applied`, a plain reason, the team size before and after, `trigger_task_kind` and `trigger_task_id` (the exact work item), and the decision ids that new helper then made.

## API
- `GET /api/businesses/{id}/growth-story` — read from stored records. A ready-made business returns `mode: "ready_made"` and no events.
- Sandbox (own copy per visitor, same limits and busy answer as the split sandbox): `POST /api/sandbox/{biryani|umrah}/grow`, `POST /api/sandbox/{sid}/grow-step` (next day of the seeded work), `GET /api/sandbox/{sid}/growth-story`.

Response: `{business_id, name, synthetic, mode, team_at_start[], team_now[], events[], not_started[], note}`. Each event: `{id, kind: "grew"|"no_growth", when, when_label, day, helper, helper_id, trigger{what_arrived, task_kind, task_id}, team_size_before, team_size, explanation, changed, before[], after[], source{record_id, rule, decision_ids, memory_ids, task_id}}`. `no_growth` events are the first arrival of a kind that an existing helper took, so nothing started.

Samples from real runs: `docs/samples/growth-story-biryani.json`, `docs/samples/growth-story-umrah.json`.
