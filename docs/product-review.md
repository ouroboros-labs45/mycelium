# Mycelium release and evidence

## What to demonstrate

Tap **Bakery**. One sentence becomes three quoted problems, a link the owner stated (late flour, so no stock) and a first job for each. Untick one, press **Set up my 2 teams**, then **Decide now**. Approve a job and it moves to a to-do list. Mark it done and write what you found. Nothing sends a message, moves stock or collects a payment.

1. On the same page, open **Got a list with dates?** and tap **Try unpaid bills**. It totals what is overdue, says who to chase first and writes the reminder. The owner copies and sends it. **Try a job tracker** needs no due dates. It works out the order of the work, the stage where most days pass and which jobs are stuck today. **Try supplier orders** reads the owner's own headings and shows that one supplier was on time once in six orders, usually four days late. **Try jobs with steps** shows where a delay first enters.
2. Under More options, paste three `work` rows to route tasks to named teams. Add a request for a new team using Edit. Add a structured invoice alongside it to activate the receivables helper. The owner chooses which suggested requests become work. Structured records activate their own tools independently.
3. For the original restaurant example, open `?view=classic`. Compare what the kitchen expected with what it received. Open the draft and contract terms, then save it to the simulated outbox. No platform message or credit occurs.
4. Open **Check a CSV**. Load the four-row example and compare. The overcharge is ₹5, the lower fee is ₹5 and one row is unmatched. Export the review. This calculation happens in the browser, independent of the server demo.
5. For an import, open `?view=onboard`. Paste `invoice, A, "42,000", 2026-11-01`. Review ₹42,000 and its date before saving. A missing date blocks the import. Use fictional data. This route uses a temporary server sandbox and browser storage.
6. Open `?view=film` for the two industries or `?tab=decisions` for evidence, owner decisions, replay and the forecast promotion gate.

## How work is routed

Each line of `work, Team, Requested action, YYYY-MM-DD` creates a review request. The date is optional. Quote fields containing commas. Desk names are case-insensitive. An unseen team grows a new desk and later requests reuse it. Approval records a decision without running arbitrary actions. Additional record types dispatch independently to built-in handlers. An organization can mix these handlers and custom queues.

The workspace uses a simulated calendar starting 21 December 2026. The template link intentionally excludes documents and requests. A local export includes those records. Custom desks are review queues, not autonomous subject-matter experts. Existing financial specialists still use INR, supported units and regional rules.

## Business understanding

An English description of up to 2,400 characters goes to `POST /api/custom/understand`. The analysis endpoint has no write step. It returns source excerpts, quantities, complaints it could not place and a proposed set of jobs. Counts are mentions in the owner's text. They may be historical or refer to different locations. Suggested measures are definitions and have no measured baseline until someone checks the records.

The engine looks for 16 common problems. Costs, finding customers, cash and paperwork are new. The first two top the [Fed's 2026 survey of employer firms](https://www.fedsmallbusiness.org/2026-report-on-employer-firms), and we had no team for either. A complaint it cannot place is shown back with one button that keeps the owner's words as a job. Silence would look like a clean bill of health. For anything else, add a team and request directly. Selected items become human-reviewed work with the source excerpt, measure and optional note attached. Original requests remain in the initial blueprint for replay. New paperwork can be added later. A copied template excludes the description, requests, notes and documents. Local exports contain them. Use synthetic or redacted data.

The design draws on the [W3C provenance model](https://www.w3.org/TR/prov-dm/) for retaining a source alongside a derived record and [Microsoft's human-AI interaction guidelines](https://www.microsoft.com/en-us/research/publication/guidelines-for-human-ai-interaction/) for correction and dismissal. The app does not claim standards conformance.

### How well does it understand real owners?

**It finds about half.** We scored it on comments that owners wrote for the [NFIB survey](https://www.nfib.com/news/monthly_report/sbet/), labelled before the engine saw them.

| Unseen owner comments | Before | Now |
| --- | ---: | ---: |
| First half, 77 with a problem | 0 found | 45 found, 5 wrong labels |
| Second half, 88 with a problem | not run | 46 found (52%), 1 wrong label |

One person labelled them. The comments come from US owners answering a survey, so another setting may score differently. We then tuned on the misses, which means the current rules have no clean test left. [Full record](research/owner-words.json).

The rules join who or what (a supplier, a parcel, a worker) to what goes wrong. A “not” between the two ends the match, so “suppliers are never late” raises nothing. What the owner sells (“we collect food waste”) is ignored.

### The older benchmark

These 20 synthetic development cases include multiple problems, healthy operations and paraphrases. Exact means the proposed set of queues matches the expected set. The cases informed tuning and include the two model regression examples. They cannot estimate real-world accuracy.

| Mode | Exact sets | Correct labels out of 18 | Extra labels |
| --- | ---: | ---: | ---: |
| [Default English rules](research/brief-rules.json) | 18/20 | 16 | 0 |
| [Rules with optional MiniLM](research/brief-model.json) | 18/20 | 16 | 0 |

The optional model missed indirect descriptions of flour going in the bin and an inbox filling faster than staff could reply. An earlier model pass wrongly flagged early deliveries. The current pass requires a similarity of at least 0.62 and a margin of 0.10 over both the runner-up and a healthy example of the same process. These are heuristics. The MiniLM row was measured with the older rules and has not been re-run. The next evaluation needs owners using the page themselves, with corrections and missed problems counted.

### Reproduce locally

The default install uses the rules. To add [MiniLM](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2), run these commands from the repository root after Quickstart. The installer fetches pinned files and checks their digests. The quantized CPU model was tested on Linux ARM64 with Python 3.12. No description goes to a model provider.

```sh
PYTHONPATH=backend .venv/bin/python scripts/evaluate_briefs.py
.venv/bin/pip install -e 'backend[understanding]'
export MYCELIUM_ENCODER="$HOME/.cache/mycelium/minilm"
.venv/bin/python scripts/install_encoder.py "$MYCELIUM_ENCODER"
PYTHONPATH=backend .venv/bin/python scripts/evaluate_briefs.py
.venv/bin/python -m pytest -q backend/tests/test_business.py
```

Start the backend in the same shell to use the model. The optional model only compares the first 12 unmatched sentences, truncated to 128 tokens each. Run `node ui/scripts/brief-check.mjs http://127.0.0.1:8765/` with `CHROME_PATH` pointing to Chromium on an isolated local demo to verify the owner flow.

## How one problem feeds another

After reading a description, the app lists how the named problems may connect. It keeps three kinds of evidence apart.

| Label | Where it comes from | What it means |
| --- | --- | --- |
| You said this | The owner's sentence joins two problems with a word such as “because” or “so” | The owner's view, quoted |
| Worth checking | One of 21 common dependencies between two teams the owner mentioned | A question, with the record that would answer it |
| Dated records | The owner's list, sent to `POST /api/custom/trace` | Who is late, how often, where lateness entered, and where the days go |

The list can come straight from a spreadsheet. Headings such as “Promised” and “Arrived” are recognised, unused columns are named, and a date like 03/04/2026 gets a question instead of a guess. One pair of dates per order gives on-time counts by supplier or customer and by month. Dates for each step, as rows or as column pairs, also allow the trace below. Names with fewer than three finished orders go last and are marked as too few to judge.

**Late and still open.** With one pair of dates per row, a blank finish date means it has not happened yet. The app totals what is past its date by customer or supplier, largest amount first, or longest wait first when there are no amounts. The reminder uses only the owner's own rows and nothing is sent. Amounts such as “₹18,400/-”, “Rs. 5,600.50” and “1,20,000” are read. “1,50” and mixed currencies stop the check, because a wrong total is worse than none. A blank amount makes the total “at least”. With steps, one job is open in several rows at once, so no total is given. The owner can keep the total and its date in the browser to compare with the next list. The list itself is not kept.

**No due dates at all.** Many owners only write down when things happened: ordered, made, delivered, paid. The app puts the stages in their usual order, whatever order the columns are in, and averages the days between them over jobs that reached every stage, so the parts add up to the total. It names a slow stage only with at least five finished jobs and the same leader in 90% of 300 resamples. A job is “waiting too long” when it has waited longer than nine in ten finished jobs did at the same point. Jobs whose dates run backwards are left out and counted. One row per event (ticket, stage, date) works too.

| Simulated trackers, 200 each | Named a slow stage when all were alike | One stage 4 days slower: right | Wrong | Declined |
| --- | ---: | ---: | ---: | ---: |
| 8 jobs | 19 | 185 | 0 | 15 |
| 20 jobs | 10 | 200 | 0 | 0 |
| 40 jobs | 7 | 200 | 0 | 0 |

We wrote this simulator too, with stages of 1 to 9 days. Averages use finished jobs only, so a slow job still open shows up in the waiting list, not in the average.

The trace splits each case's final lateness between its steps. A day belongs to the last step that pushed the case past that day, so the parts add up exactly and days recovered later are not counted. It names a first step only when at least five cases ended late and the same step leads in 90% of 300 resamples. A handoff is marked “Follows” only when a [Newcombe score interval](https://www.site.uottawa.ca/~nat/Courses/csi5388/Newcombe.1998.pdf), widened for the number of handoffs tested, stays above zero with at least five late and five on-time cases. Open steps are counted but never bridged. Any invalid row stops the whole analysis.

**This is not proof of a cause.** One shared cause can make two steps late together. [Process-mining research](https://arxiv.org/abs/2102.13490v2) makes the same distinction between association and cause. The owner's next step is a review, then one change to test.

Reproduce with `PYTHONPATH=backend python scripts/evaluate_causes.py`. [Raw results](research/causes.json).

| Simulated logs (200 each) | Trace | Step late most often | First late step |
| --- | ---: | ---: | ---: |
| Delay carries forward | 200 | 68 | 199 |
| Early slips that are recovered | 200 | 41 | 42 |

With unrelated steps, 6 of 200 logs showed a false “Follows”. We wrote the simulator, and its second scenario suits this method. These numbers check the arithmetic. They say nothing about accuracy on real records.

## Public demo on several servers

Serverless copies share no storage. Two faults came from that. A decision listed by one server could be missing on another, so the example story now uses repeatable ids. “Run a week in your own copy” needed several requests to reach the same server, so it now runs in one. An approval in the example companies still lives only on the server that received it, so the visitor's tab keeps the answer that server returned and shows it when another server has not heard it. Companies set up by a visitor send their answers with every request. A shared database is the proper fix.

Every refund claim in the restaurant example now needs the owner's yes in code, whatever its size or setting. Before, claims under ₹2,000 relied on a setting the owner could turn off.

## Two synthetic controls

Reproduce from the repository root with the backend environment activated.

```sh
PYTHONPATH=backend python scripts/compare_baselines.py
```

The [raw results](research/control-results.json) cover four simulated weeks per procurement seed (11, 41, 87), with 201 proposals each. Each seed introduces the same product mix. The three controls replay the quote comparison rule with a 28-day window and the same simulated owner's 92% floor. The adaptive arm runs the actual scenario including owner feedback and organizational changes.

| Buyer policy | Owner rejections out of 603 |
|---|---:|
| Item alone | 99 |
| Item and grade | 0 |
| Fixed specialists with grade | 0 |
| Adaptive teaching scenario starting without grade | 33 |

The buyer needs grade from the beginning. The data does not show an accuracy advantage for splitting. Imported quotes use grade immediately and do not use synthetic reference prices. The synthetic replay retains the intentionally weaker starting policy for teaching. These tests measure simulated rejections. They cannot establish realized prices, time saved, costs or labour productivity.

For payouts, seeds 7, 41 and 87 use the same generator and week. Match on kind, order ID and amount against the withheld answer key.

| Method | Correct / planted | False positives |
|---|---:|---:|
| Orders alone | 23/32 | 0 |
| Order-ID join to classified tickets | 32/32 | 0 |
| Shared memory | 32/32 | 0 |

Same evidence, same result. The reason to show memory here is provenance and reuse. Ticket templates and rates are synthetic. No claim of improved real-world accuracy, savings or superiority over a direct join follows.

## CSV scope

Provide two comma-separated files with headers `order_id,fee_base_inr` and `order_id,commission_inr`. Use a single contract, settlement period and percentage. One positive deduction per unique ID, no mixed tax, refund or adjustment rows. This is a commission check and does not reconcile bank deposits. Unmatched rows and lower fees remain visible. Exact integer paise are rounded half up per order. Documents stay in this tab on this route. Close it or clear the form to discard the working data.

## Pilot boundaries

No public demo should hold identifiable business records. The dashboard models an owner, and country partitions are logical. Before a live rollout, establish authenticated business membership, physical storage and retention controls, a durable ledger, reconciliation for credits and reversals, and a reviewed integration for each platform. Keep outbound actions disabled until duplicate submission, retries and verified credit matching are tested.

For a consented pilot, compare four closed settlement periods at each of three outlets with their current POS or spreadsheet process. Collect redacted files and freeze the logic before scoring unseen weeks. Have an independent reviewer label missed as well as flagged fees. Track false-claim rupees, missed rupees, unresolved rows, minutes spent, actual credited money, repeat usage and willingness to pay. Record a blank outcome until the operator verifies it.
