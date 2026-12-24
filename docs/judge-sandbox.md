# Judge sandbox (Noor Umrah Tours, synthetic)

A visitor plays the owner and makes the Hotel booking helper split, using the real rule. Every visitor gets a private
copy of one recorded starting state (weeks 0-1 plus week 2 up to 11 Feb, 15:20 simulated, with 5 Madinah and 3 Makkah
rejections already on record). Own SQLite file, own memory, ledger, clock and evolution records; nothing is shared.
All times shown are simulated. Offers and hotels are synthetic. Pilgrimage copy is plain.

## Endpoints (all under `/api/sandbox`, only when `umrah` is served)

| Call | What it does |
|---|---|
| `POST /umrah/start` | New sandbox, or `status: "busy"` / `"unavailable"` with the recorded story as fallback (never an error) |
| `GET /{id}/offer` | The next hotel offer, waiting for your answer |
| `POST /{id}/answer` `{offer_id, decision: approve\|reject, reason?}` | Records your answer; returns the updated meter and why it moved |
| `POST /{id}/end-week` | The engine's real weekly check. Splits if the rule passes; otherwise says plainly nothing changed and why |
| `POST /{id}/advance` `{weeks}` | Only after the split. Simulated weeks, one per call is best (a busy week takes 2-4 s) |
| `POST /{id}/enquiry` | After Sales has slept: the first booking of the next season wakes it |
| `GET /{id}/state`, `DELETE /{id}` | Read, or free the place |

## The meter
After each answer the meter is calculated read-only with the real `split.v1` rule (`trace` hook, no change in the
decision). It names the city counted, the count against the 7 needed, one plain sentence, and a `details` field with the
formula and the assumptions (6 minutes per fix, INR 8 a minute, about INR 30 a day), each marked `assumed: true`.
The split happens only on `end-week`, exactly as in the product. The limit (1.5) cannot be changed from the sandbox.

Why the meter once looked one answer late: the engine's window is `start <= created_at < end`. Evaluating at the
current simulated minute left out the answer just recorded. The sandbox moves its clock one minute after every answer
and evaluates one minute ahead. The engine is unchanged.

## Limits (public mode)
8 places (`MYCELIUM_SANDBOX_MAX`), 2 per visitor, 10 minutes idle (`MYCELIUM_SANDBOX_TTL_S`), 30 minutes at most
(`MYCELIUM_SANDBOX_MAX_AGE_S`). Cached or stub text only; refuses to start with a live model. Same rate limits and
size limits as the rest of the public API. Samples: `docs/samples/sandbox-split.json`, `sandbox-nosplit.json`.
