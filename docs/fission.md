# Memory fission (v0.2 prototype, `MYCELIUM_FISSION=1`)

One org's Hivemind divides into two independent orgs, the way a family business splits. The split is driven by an explicit `FissionPlan`. Every item's fate is decided by a named rule, written to a report, and approved by the owner before any file is created.

Off by default. With the flag unset every `/api/fission/*` route answers 404 and the demo story is untouched.

## The plan

`FissionPlan(company_id, side_a, side_b, rules, default_owner="a")`

- A **side** is `{org_id, name, residencies, partitions}`. `global` is always implicit. A side may only hold partitions whose residency is in its `residencies` (or GLOBAL).
- A **rule** is `{id, selector, action, redact_fields?, owner?, note}`. The selector fields are `partition` (glob), `kind` (glob), `author_cell` (glob) and `tag` (matches `metadata.tags`, `entity`, `branch_id` or `outlet_id`). Fields are ANDed and at least one is required.
- Rules are tried in order and **the first match wins**. Rule ids must be unique.
- An item's **owner side** is the side whose partitions contain it. If neither side or both sides hold it, the owner is `default_owner`. A rule's `owner` overrides this.

| action | owner side | other side |
|---|---|---|
| `KEEP_A` / `KEEP_B` | A / B gets it | the other side gets a tombstone |
| `COPY_BOTH` | full copy | full copy (an explicit, listed duplicate) |
| `PRIVATE` | full copy | tombstone only (reason, no content) |
| `REDACT` | full copy | copy with `redact_fields` masked |

Anything no rule matches is **PRIVATE to its owner side**, flagged `defaulted`, and counted separately. Nothing is ever duplicated unless a rule says `COPY_BOTH` or `REDACT`.

## Residency and partitions

A side can receive an item only if the item's partition is on that side and the item's residency is one the side holds. A UAE item can never land in an IN-only org.

- A delivery that would break this is **blocked** and becomes a tombstone with the reason, listed in `report.blocked`.
- GLOBAL-residency aggregates (for example Dubai's) whose partition is not on a side are re-homed into that side's `global` partition and marked `fission_rehomed_from`.
- An item that ends up on neither side is an error, so `report.ok` is false and propose/execute refuse.

## Masking

REDACT replaces each named key with `"[REDACTED]"`, recursively, in JSON `content` and in `metadata`. For aggregates in a non-global partition the key is dropped, because the numeric allowlist forbids placeholders. Non-JSON content (text, PDF, image) is masked whole, which fails closed. The fields actually found are recorded per item.

## Execute

`execute(plan)` writes two SQLite Hiveminds at `<out>/<org_id>.db`.

- Each present item gets a new deterministic id, `company_id = side.org_id`, and metadata `fission_of` (the original id), `fission_id`, `fission_side`, `fission_action` and `fission_redacted`.
- Each absent item gets a row in `fission_tombstones(original_id, reason, action)`. Every source item is therefore accounted for exactly once on each side.
- `supersedes_id` is remapped when the superseded item is on the same side, otherwise dropped and noted.
- Decisions and the ledger are **not** copied. This is a memory-only prototype.

`FissionReport` holds: counts per action, per-side present/redacted/tombstone/blocked, every item id mapped to its destination, the redactions, the duplicates, the re-homed items, unused rules and a plan digest.

## Approval

Fission follows the federate pattern:

1. `POST /api/fission/preview` is a dry run. It writes nothing: no files, no events, no records.
2. `POST /api/fission/propose` saves an `EvolutionRecord(kind="org.fission", status=PROPOSED, requires_owner=True)`. It carries the reason, the checks, `evidence_memory_ids` (a capped sample of the PRIVATE, REDACT and blocked items) and the plan digest.
3. `POST /api/evolution/{id}/approve` applies the fission. This only works with `approved_by == "owner"`, the flag on, and a placement digest identical to the one proposed.
4. `GET /api/fission/{id}` returns the record, the plan and the report. Pass `?full=1` for every placement.

## Example (biryani seed)

- **A, Hyderabad:** the four Hyderabad outlets plus finance, kitchen, procurement and customer departments (IN).
- **B, Dubai:** Karama plus a copy of procurement (UAE, with IN for the shared supplier memories).
- `catering_invoice` items tagged `family_client` (the udhaar family credit) are PRIVATE to A.
- Dubai aggregates are COPY_BOTH and re-homed to A's global partition.
- Other Dubai items are KEEP_B.
- `supplier_quote` items are REDACT of `price_per_kg`: A keeps the real prices and B gets masked copies.
- Everything else defaults to PRIVATE for A.

## Not in v0

Splitting decisions or the ledger, live cells, and Meko-backed Hiveminds (sqlite only). `EvolutionPanel` has no label for `org.fission`, so it falls back to the raw kind.
