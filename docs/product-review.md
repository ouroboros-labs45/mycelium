# Mycelium release and evidence

## What to demonstrate

1. Start at the root URL. Choose Repair workshop, preview three requests and create the team. Both inspection requests go to Repairs. The collection request goes to Dispatch. Open the dashboard to inspect each source and decision.
2. Add a request for a new team using Edit. Add a structured invoice alongside it to activate the receivables helper. The company description is a label. It does not select a fixed list of tools.
3. For the original restaurant example, open `?view=classic`. Compare what the kitchen expected with what it received. Open the draft and contract terms, then save it to the simulated outbox. No platform message or credit occurs.
4. Open **Check a CSV**. Load the four-row example and compare. The overcharge is ₹5, the lower fee is ₹5 and one row is unmatched. Export the review. This calculation happens in the browser, independent of the server demo.
5. For an import, open `?view=onboard`. Paste `invoice, A, "42,000", 2026-11-01`. Review ₹42,000 and its date before saving. A missing date blocks the import. Use fictional data. This route uses a temporary server sandbox and browser storage.
6. Open `?view=film` for the two industries or `?tab=decisions` for evidence, owner decisions, replay and the forecast promotion gate.

## How work is routed

Each line of `work, Team, Requested action, YYYY-MM-DD` creates a review request. The date is optional. Quote fields containing commas. Desk names are case-insensitive. An unseen team grows a new desk and later requests reuse it. Approval records a decision without running arbitrary actions. Additional record types dispatch independently to built-in handlers. An organization can mix these handlers and custom queues.

The workspace uses a simulated calendar starting 21 December 2026. The template link intentionally excludes documents and requests. A local export includes those records. Custom desks are review queues, not autonomous subject-matter experts. Existing financial specialists still use INR, supported units and regional rules.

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
