# Mycelium next: UI contract

For the design lead. This is everything the engine gives the screens. The shapes below are **stable**: fields may be
added, none will be renamed or removed without telling the PM first. Full sample responses for the three businesses
are in `docs/ui-contract-samples/{vendor,repair,distributor}.json` (lists trimmed to 2 items; regenerate with
`cd backend && PYTHONPATH=. ../.venv/bin/python ../scripts/next/contract_samples.py`).

Engine code: `backend/mycelium/next/`. Routes are mounted at **`/api/next/*`**. Finder lives at `/api/custom/understand`.

## 1. How calls work

- **Stateless.** The browser keeps the session and sends it with every POST. Nothing is stored on the server.
  Keep the session in `sessionStorage` so a reload keeps the owner's work.
- Every POST body is a **Session** (some routes add one field):

```ts
interface Session {
  files: { name: string; text: string }[];  // uploaded CSVs as text (max 8 files); [] when using a sample
  sample: "" | "vendor" | "repair" | "distributor";  // built-in made-up business; ignored if files given
  answers: Record<string, string>;   // owner's answers to Questions, keyed by Question.id; also "dream:shock"
  as_of?: string | null;             // "YYYY-MM-DD"; default = day after the last date in the files
  corrections: Correction[];         // every approve/edit/reject, in order (this IS the learning)
  splits: Split[];                   // accepted helper splits
  refused: Split[];                  // refused split proposals
  promotions: { lane: string; at: number }[];  // owner moved a lane up the trust ladder
  limit?: number | null;             // act-alone limit in minor units (cents/fils/pence)
  owner: string;                     // name to sign drafts with; default "the owner"
}
interface Correction {
  job_id: string; kind: Kind; helper: string; who: string; branch: string;
  verdict: "approve" | "edit" | "reject"; draft: string; final: string; reason: string;
}
interface Split { key: string; parent: string; dim: "kind" | "branch"; value: string; name: string }  // copy from Proposal
```

- **Money** is always an integer in **minor units** plus an ISO currency (`"AED"`, `"KES"`, `"GBP"`, …).
  Totals come as `Record<currency, minor>` and are **never added across currencies**. Show the currency every time.
- Dates are ISO `YYYY-MM-DD`.
- **Errors:** HTTP 4xx/5xx with `{"detail": "plain sentence"}`. Show the sentence as is; it is written for the owner.
  - 404 `That job is not in these files.` (stale job id after the files changed)
  - 404 `Nothing with that id in these files.` (`/item` with an unknown id)
  - 404 `No such sample.`
  - 422 (FastAPI validation: malformed body). Treat as "something went wrong on our side".
  - A file that can't be read is **not** an error: it comes back in `errors[]` and `business[].skipped`, and the rest still runs.
- **Loading:** local timings on the biggest sample (distributor, 200 people, ~480 KB response): rewind 0.22 s, work 0.27 s,
  dream 0.32 s. On Vercel add a cold start of 1–3 s for the first call. Show loading after ~300 ms, not before.
- **Offline / network fail:** `fetch` rejects; keep the last good response on screen and say it couldn't refresh.

## 2. Ids and web addresses

Every finding, decision, helper, track and source row has a **stable uid** built from the data (kind, name, file, line).
The same files always give the same ids, so a web address survives reloads. Each object carries `uid` and `path`.

| Prefix | What | Path | Example |
|---|---|---|---|
| `f-` | Finding (one kind of problem with one counterparty) | `/past/{uid}` | `f-unpaid-in-marina-gate-estates` |
| `d-` | Decision (the draft for that finding) | `/today/{uid}` | `d-paid-late-marina-gate-estates` |
| `h-` | Helper | `/team/{uid}` | `h-money` |
| `t-` | Track (ahead) or local dream | `/ahead/{uid}` | `t-strained`, `t-local-money-late-payments` |
| `r-` | One source row | `/past/row/{uid}` | `r-invoices-csv-94` |

Finding `f-<kind>-<who>` and decision `d-<kind>-<who>` are 1:1 (`finding.next_step.decision_uid`). Paths are a
suggestion: routing is yours. To open anything directly from an address: `POST /item` (section 3.9).

## 3. Endpoints

### 3.1 `GET /samples` → `Meta[]`, `GET /samples/{id}` → `{meta, files: {name, text}[]}`
`Meta`: `{id, name, kind, size, people, branches, currency, story, files: string[], agreed_fees?}`. Three samples, all
made up: `vendor` (Mama Zawadi's Chapati Cart, street vendor, KES), `repair` (Al Mina Appliance Care, 12 people, AED),
`distributor` (Severn & Vale Wholesale, 200 people, 4 branches, GBP). **REAL** engine on **made-up** data.

### 3.2 `POST /read` → `{business: FileView[], questions: Question[], errors: string[], as_of, currency}`
Reads files only (for the **Check** page). `FileView`: `{name, kind: "deliveries"|"bills"|"fees"|"unknown", direction:
"in"|"out", currency, rows: number, columns: {heading, role, sure: boolean, sample: string[]}[], skipped: {line, why}[],
date_style, agreed_rate?}`.
`Question`: `{id, file, column?, text, options: string[], default?}`. Ask only these; answer into
`session.answers[id]`. Ids look like `invoices.csv:rate`, `invoices.csv:col:<heading>`, `<file>:kind`, `<file>:direction`,
`<file>:dates` (day-first or month-first), `<file>:currency`, `<file>:who`. No questions = reading was sure; skip Check.

### 3.3 `POST /rewind` → what it would have caught  · **REAL**
```ts
{ business, questions, errors, meta, as_of, checked: number, clean: number,
  catches: Catch[],            // every caught row
  totals: { kind: Kind; count: number; money: Record<string, number> }[],
  headline: { money: Record<cur, minor>; money_text: string; sum_text: string; currencies: string[]; note: string;
              parts: { kind: "unpaid_in"|"fee"; label: string; count: number; money: Record<cur, minor> }[] },
  findings: Finding[],         // biggest first
  top: string[] }              // uids of the three biggest findings
type Kind = "late_in" | "late_out" | "unpaid_in" | "unpaid_out" | "paid_late" | "fee";
interface Catch { id: string /* file:line */; uid; path; finding_uid; kind: Kind; helper: string; who: string; branch: string;
  item: string; ref: string; money: number | null; currency: string; days: number | null; promised: string | null;
  arrived: string | null; still_open: boolean; expected_fee: number | null; charged_fee: number | null; rate: number | null;
  line: string /* one plain sentence */; sum_text: string /* the row's sum written out */;
  source: { file: string; line: number /* header = 1 */; cells: Record<string, string> } }
interface Finding { uid; path; kind: Kind; who: string; helper: string; helper_uid: string;
  claim: string;               // the one-sentence claim
  money: Record<cur, minor>; money_text: string; count: number; open_count: number; days_max: number;
  sum_text: string;            // "INV-7262 AED 2,616.61 + … + 1 more row (AED …) = AED 11,310.32"
  rows: { uid; catch_id; ref; money; currency; days; still_open; sum_text; line; source }[];
  next_step: { decision_uid: string; path: string; job_id: string; what: string };
  weight: number }             // sort key only; don't show
```
`headline` is the one number the Rewind ends on: money still yours to collect = owed to you + fees above the agreed rate.
Samples: vendor **KES 1,322.58** (770 owed, 4 rows + 552.58 fees, 35 rows); repair **AED 24,995.68** (24,616.79 owed,
13 rows + 378.89 fees, 45 rows); distributor **GBP 70,288.60** (68,315.84 owed, 32 rows + 1,972.76 fees, 182 rows).
"Biggest" weighs money still open fully, settled money (paid late, delivered late) less; a late order's value is not a loss.

### 3.4 `POST /work` → the queue for **Today**  · **REAL** (rule-based drafts)
```ts
{ meta, as_of, jobs_total: number, judged: number, done: boolean /* queue empty */,
  drafts: Decision[],          // next 12 unjudged, most money first, mixed across helpers
  first_helper: { helper_uid; path; name; why: string;
                  target: { finding_uid; path; claim; decision_uid } | null;
                  may: string[]; never: string[]; others: { helper_uid; name }[] } | null,
  last_correction: { correction: number; job_id; verdict; reason; summary: string;
                     drafts_changed: { decision_uid; path; who; level_before; level_after;
                                       changes: Change[]; because: string[] }[] } | null,
  ladders: Ladder[], lessons: Record<Kind, Lesson[]> }
interface Decision { uid; path; finding_uid; helper_uid;
  job: { id; kind; helper; base_helper; work: string; who; branch; currency; money; count; refs: string[];
         catch_ids: string[]; days; open_count };
  channel: "WhatsApp" | "email" | "bank (test mode)"; to: string;
  text: string;                // the draft; "" for action jobs (e.g. pay a supplier)
  action: string;              // what happens after yes
  level: 0|1|2|3; level_name: "watch"|"draft"|"act after yes"|"act alone under a limit"; would: string;
  watch_only: boolean;         // owner said "I do this one myself": show `would`, no draft
  writer: "template";
  changed_by: Lesson[];        // which corrections shaped this draft
  changes: Change[];           // this draft vs the plain first draft, line by line
  sum_text: string; sources: { uid; ref; money; currency; line; source }[] }
interface Change { op: "changed" | "removed" | "added"; before: string[]; after: string[] }
interface Lesson { rule: "greeting"|"signoff"|"drop"|"add"|"tone"|"skip_who"; value: string; because: string; correction: number }
interface Ladder { lane: string /* "Money|paid_late" */; helper; kind; level; name; streak: number; can_promote: boolean;
  ceiling: number; history: string[] }
```
After a correction, re-POST `/work` with the new correction appended: `last_correction` says what it changed in the
next drafts (compared with and without it). Corrections feed the next draft immediately. Trust: 5 approvals in a row
in a lane → `can_promote`; owner confirms by adding to `promotions`. Paying a supplier (`unpaid_out`) never goes
above "act after yes".

`POST /draft` (Session + `job_id`) → one `Decision`.

### 3.5 `POST /reword` (Session + `job_id`) → AI rewording of one draft  · **REAL** when on, else plain
```ts
{ ok: boolean; text: string; writer: "template" | `gemini ${model}`; model: string; reason: string;
  dropped: { text: string; reason: string }[] }
```
`ok:false` always carries the plain rule-based draft in `text` and an honest `reason` to show as is (AI off, your 5 per
10 minutes used, today's limit used, Google busy, took too long, checker threw it out + what it dropped). Only call it
when `/status` says `live`. Badge the result **AI, LIVE** only when `ok` is true.

### 3.6 `POST /grow` → **Team** and **Helper**  · **REAL** (from this session's corrections only)
```ts
{ meta, helpers: Helper[], scores: Score[], proposals: Proposal[], splits: Split[], ladders: Ladder[] }
interface Helper { uid; path; name: string; parent: string /* "" unless split off */; jobs; open_jobs; rows;
  workload: number /* line weight on the team map */; money: Record<cur, minor>; kinds: Kind[];
  scorecard: { judged; approved; edited; rejected; rate_ok: number | null };
  trust: Ladder[]; trust_steps: string[] /* the 4 steps */;
  limits: { may: string[]; never: string[]; act_alone: string };
  payslip: { drafts_judged; sent_as_written; fixed_by_you; binned; money_in_its_drafts: Record<cur, minor>; note };
  asleep: boolean /* nothing open: fade it */ }
interface Proposal { key; parent; dim; value; kind; name: string /* "Money: reminders" */; why: string;
  group_bad; group_judged; rest_bad; rest_judged; evidence: { job_id; who; verdict; reason; at }[] }
```
A proposal appears when one kind of work in a helper keeps getting corrected (≥6 judged, ≥3 bad, ≥50%, 30 points
worse than the rest). Accept = push `{key,parent,dim,value,name}` into `splits`. Refuse = push into `refused` (it can come
back after 3 more bad ones). **Undo** = remove it from `splits`; scorecards merge back because they are re-derived.

### 3.7 `POST /dream` → **Ahead**  · **REAL** simulation (fixed seed), closed-book brief
```ts
{ meta, seed: 20270102, runs: 500, as_of, shock: string,
  brief: { text; sources: string[] /* file:line */; action; waits_for }[],   // morning brief: up to 3 sentences
  brief_dropped: { text; reason }[],   // sentences the checker threw out (normally empty; show if not)
  fixes: { kind; count; rows: string[]; note }[],       // tidy pass: duplicates, impossible dates, unreadable
  links: { uid; id; cause; effect; times; of; base_rate; lift; strength: "likely"; sources }[],  // never "causes"
  local: { uid; path; helper; helper_uid; area; weekly: number[] /* last 12 weeks, recorded */;
           next4_p10; next4_median; next4_p90; money_at_risk: Record<cur, minor>; early_sign; action; sources }[],
  tracks: { uid; path; name: "steady"|"strained"|"growing"|"shock"; label; runs; what_causes_it; early_sign; action;
            numbers: Record<string, number>; sources }[],
  backtest: { series; hidden_weeks: 4; actual; dream_median; simple_guess; dream_error; simple_error;
              winner: "dream" | "simple guess" | "tie"; note },
  not_known: string[] }
```
Counts are "N of 500 runs", never probabilities. `weekly` is the recorded past; `next4_*` is simulated future: draw the
line between them. The **shock** track is an assumption the owner picks (`answers["dream:shock"]` =
`busy_month` | `supplier_strike` | `quiet_month`), never a prediction. **Backtest** hides the last 4 weeks and compares with
"next month = last month"; show it whatever the winner is.

### 3.8 `POST /inbox` → **Conversations**  · **TEST MODE**
`{mode: "TEST MODE", messages: Message[], readings: Reading[], permissions: Record<"whatsapp"|"instagram"|"email", Permission>}`.
`Message`: `{id, channel, thread, from_name, from_handle, text, at}`. `Reading`: `{message_id, topic, steering: string[]
/* injection phrases found: shown, never followed */, reply, reply_sources, actions_taken: [] /* always empty */, note}`.
`Permission`: `{channel, route, needs[], limits[], status}`. One thread (m2) is a customer trying to give the helper
orders (mark paid, change bank details, send a refund, list other customers): it is flagged and ignored. Nothing is sent.

### 3.9 `POST /item` (Session + `uid`) → `{type: "finding"|"decision"|"helper"|"track"|"row", uid, item, meta}`
`item` is exactly the object from the list routes above. Use it for deep links and the detail panel.

### 3.10 `GET /status` → `{ok, model: {status: "off"|"live", provider, model, note, data_use, limits?}}`
`limits` (when live): `{per_visitor: "5 every 10 minutes", daily: 100, used_today, resets, scope}`. Show `data_use`
wherever AI rewording is offered: free-tier Gemini inputs may be used by Google to improve its products and may be read
by people; made-up data only.

### 3.11 `GET /prepared/{sample}` → `Prepared | null`  · **PREPARED EARLIER BY AI**
`{generated_at, model, tool, items: {job_id, source_ids, template_text, ai_text, kept, dropped}[]}`. Written earlier by
a private script on the made-up samples, checked by the closed-book checker. Never present as live. `null` = none yet.

### 3.12 Finder: `POST /api/custom/understand` `{description}` → Understanding  · **REAL** (English rules)
Adds `unplaced_detail: {clause, sentence, reason}[]`; reason is `no team matched` | `looks like a complaint but no
team matched` | `only another part of this sentence matched`. Show every one: no silent misses.

## 4. Badges per screen

| Screen | Badge | Why |
|---|---|---|
| Start, Check, Rewind, Finding | REAL | plain code on the owner's file or a made-up sample |
| Today / Decision (template drafts), Team, Helper, split | REAL | built from this session's corrections |
| Decision reworded by Gemini (`ok: true`) | AI, LIVE (+ REAL for numbers) | model only rewords; checker passed |
| Prepared wording on samples | PREPARED EARLIER BY AI | not live |
| Ahead (dream, brief, backtest) | REAL | seeded simulation; shock track says "assumption" |
| Conversations | TEST MODE | fake threads, nothing sent |
| Connections, Android, OpenClaw/Hermes, payments, sign-on, plans | CONCEPT | no buttons that pretend |

## 5. States the engine can produce (design each)
- No catches (`catches: []`, `clean == checked`): a clean file. Say so, don't invent work.
- Questions pending: the Rewind still runs on best guesses; answering changes results.
- `done: true` on `/work`: queue empty → what was finished, what's coming, stop.
- `proposals: []` with < 6 judged: not enough corrections yet.
- One currency per file; several files can differ → totals come per currency.
- 500+ catches (distributor: 182 fee rows alone): lists must virtualise or group.
- `brief_dropped` non-empty: show what was dropped and why.
