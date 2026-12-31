# Mycelium release and evidence

## What to demonstrate

Start with **Furniture maker → Suggest a team**. Read the three quoted problems. Choose only Delivery, rename it Dispatch and add “Use the warehouse log” as the owner note. Create the team and open the dashboard. One request should be waiting. Open Business brief to show the measure and note. A suggestion does not send a message, move stock or collect a payment.

1. Return to the root URL. Choose Repair workshop, preview three requests and create the team. Both inspection requests go to Repairs. The collection request goes to Dispatch. Open the dashboard to inspect each source and decision.
2. Add a request for a new team using Edit. Add a structured invoice alongside it to activate the receivables helper. The owner chooses which suggested requests become work. Structured records activate their own tools independently.
3. For the original restaurant example, open `?view=classic`. Compare what the kitchen expected with what it received. Open the draft and contract terms, then save it to the simulated outbox. No platform message or credit occurs.
4. Open **Check a CSV**. Load the four-row example and compare. The overcharge is ₹5, the lower fee is ₹5 and one row is unmatched. Export the review. This calculation happens in the browser, independent of the server demo.
5. For an import, open `?view=onboard`. Paste `invoice, A, "42,000", 2026-11-01`. Review ₹42,000 and its date before saving. A missing date blocks the import. Use fictional data. This route uses a temporary server sandbox and browser storage.
6. Open `?view=film` for the two industries or `?tab=decisions` for evidence, owner decisions, replay and the forecast promotion gate.

## How work is routed

Each line of `work, Team, Requested action, YYYY-MM-DD` creates a review request. The date is optional. Quote fields containing commas. Desk names are case-insensitive. An unseen team grows a new desk and later requests reuse it. Approval records a decision without running arbitrary actions. Additional record types dispatch independently to built-in handlers. An organization can mix these handlers and custom queues.

The workspace uses a simulated calendar starting 21 December 2026. The template link intentionally excludes documents and requests. A local export includes those records. Custom desks are review queues, not autonomous subject-matter experts. Existing financial specialists still use INR, supported units and regional rules.

## Business understanding

An English description of up to 2,400 characters goes to `POST /api/custom/understand`. The analysis endpoint has no write step. It returns source excerpts, quantities, questions about gaps and a proposed set of requests. Counts are mentions in the owner's text. They may be historical or refer to different locations. Suggested measures are definitions and have no measured baseline until someone checks the records.

The engine looks for 12 common operational problems. When a new problem is stated explicitly, such as “We struggle with veneer colour matching”, the owner can rename a general Operations request. For anything else, add a team and request directly. Selected items become human-reviewed work with the source excerpt, measure and optional note attached. Original requests remain in the initial blueprint for replay. New paperwork can be added later. A copied template excludes the description, requests, notes and documents. Local exports contain them. Use synthetic or redacted data.

The design draws on the [W3C provenance model](https://www.w3.org/TR/prov-dm/) for retaining a source alongside a derived record and [Microsoft's human-AI interaction guidelines](https://www.microsoft.com/en-us/research/publication/guidelines-for-human-ai-interaction/) for correction and dismissal. The app does not claim standards conformance.

### How well does it interpret a description?

These 20 synthetic development cases include multiple problems, healthy operations and paraphrases. Exact means the proposed set of queues matches the expected set. The cases informed tuning and include the two model regression examples. They cannot estimate real-world accuracy.

| Mode | Exact sets | Correct labels out of 18 | Extra labels |
| --- | ---: | ---: | ---: |
| [Default English rules](research/brief-rules.json) | 16/20 | 14 | 0 |
| [Rules with optional MiniLM](research/brief-model.json) | 18/20 | 16 | 0 |

The optional model missed indirect descriptions of flour going in the bin and an inbox filling faster than staff could reply. An earlier model pass wrongly flagged early deliveries. The current pass requires a similarity of at least 0.62 and a margin of 0.10 over both the runner-up and a healthy example of the same process. These are heuristics. The next evaluation should use unseen descriptions from owners, label the desired work before showing suggestions and count corrections and missed requests.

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
| Worth checking | One of 17 common dependencies between two teams the owner mentioned | A question, with the record that would answer it |
| Dated records | `case,step,due,done` rows sent to `POST /api/custom/trace` | Where lateness entered finished cases |

The trace splits each case's final lateness between its steps. A day belongs to the last step that pushed the case past that day, so the parts add up exactly and days recovered later are not counted. It names a first step only when at least five cases ended late and the same step leads in 90% of 300 resamples. A handoff is marked “Follows” only when a [Newcombe score interval](https://www.site.uottawa.ca/~nat/Courses/csi5388/Newcombe.1998.pdf), widened for the number of handoffs tested, stays above zero with at least five late and five on-time cases. Open steps are counted but never bridged. Any invalid row stops the whole analysis.

**This is not proof of a cause.** One shared cause can make two steps late together. [Process-mining research](https://arxiv.org/abs/2102.13490v2) makes the same distinction between association and cause. The owner's next step is a review, then one change to test.

Reproduce with `PYTHONPATH=backend python scripts/evaluate_causes.py`. [Raw results](research/causes.json).

| Simulated logs (200 each) | Trace | Step late most often | First late step |
| --- | ---: | ---: | ---: |
| Delay carries forward | 200 | 68 | 199 |
| Early slips that are recovered | 200 | 41 | 42 |

With unrelated steps, 6 of 200 logs showed a false “Follows”. We wrote the simulator, and its second scenario suits this method. These numbers check the arithmetic. They say nothing about accuracy on real records.

## Public demo on several servers

Serverless copies share no storage. Two faults came from that. A decision listed by one server could be missing on another, so the example story now uses repeatable ids. “Run a week in your own copy” needed several requests to reach the same server, so it now runs in one. An approval still lives only on the server that received it. A shared database is the proper fix.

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
