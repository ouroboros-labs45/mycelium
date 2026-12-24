# Mycelium Promo Film — On-Screen Data & API Source Ledger

Every number shown in `treatment.md`, `hero.mp4`, the 16 storyboard frames (`frames/shot-01.png`–`shot-16.png`, `storyboard.png`), and `animatic.mp4` was verified via read-only `GET` requests against the running demo backend at `http://127.0.0.1:8765` on **2026-12-24** (`company.id = co_dum_pukht_demo`, `company.name = "Dum & Co. Biryani (SYNTHETIC demo company)"`, `company.synthetic = true`, `sim_time = 2026-12-21T01:00:00+05:30`).

All frames with numbers show `Example data.`. Where raw backend JSON names delivery platforms (`zomato`, `swiggy`), the film displays **"the delivery app"** on screen and in captions.

---

## Verified 4-Shop Payout Breakdown (`GET /api/decisions`, `decision_type == "payout.reconcile"`)

Payouts are checked for the **4 Hyderabad outlets only** (`branch:dubai-karama` is not reconciled in `payout.reconcile`). Errors occur in **3 of the 4 shops** (`branch:hyd-kondapur` has **0** errors):

| Branch (`partition_id`) | Delivery-App Orders (`platform != "direct"`) | All Orders (`window_orders`, incl. direct) | Payout Lines Checked | Wrong Orders (`findings`) | Drafted Claims (`INR`) | Status in Film |
|---|---:|---:|---:|---:|---:|---|
| `branch:hyd-tolichowki` | **`1,274`** | `1,786` | `1,218` (`587 + 631`) | **`6`** (`1 + 5`) | `₹841.50` (`₹29.80 + ₹811.70`) | 6 circled (starts on `#0206` ₹29.80) |
| `branch:hyd-gachibowli` | **`1,542`** | `2,130` | `1,477` (`712 + 765`) | **`6`** (`2 + 4`) | `₹1,873.58` (`₹758.38 + ₹1,115.20`) | 6 circled |
| `branch:hyd-banjara` | **`1,316`** | `1,756` | `1,259` (`589 + 670`) | **`2`** (`0 + 2`) | `₹1,292.20` (`₹0 + ₹1,292.20`) | 2 circled |
| `branch:hyd-kondapur` | **`1,396`** | `1,912` | `1,337` (`648 + 689`) | **`0`** (`0 + 0`) | `₹0.00` | **Dark-clean** — 0 circles |
| **Total (4 Hyderabad shops)** | **`5,528`** | `7,584` (`2,056` direct) | **`5,291`** | **`14`** | `₹4,007.28` *(removed from film per PM Addendum 2)* | **`5,528 orders. 14 wrong.`** |

*Order `#0206` (`ZOM-TOL-261218-0206`, verified via `generate_orders(Random("orders:7:2026-12-14"), date(2026,12,14), branches)` and `GET /api/decisions/dec_5e719c98deff4c4695fe`): gross `₹596.00`, packaging `₹15.00`, contracted commission `22%` (`₹131.12`), charged commission `27%` (`₹160.92`), expected payout `₹461.24`, paid `₹431.44`, gap `₹29.80`.*

---

## Shot-by-Shot Verification Table

| Shot | Time | On-Screen Number / Fact | API Endpoint (`GET`) | Exact Field / Derivation | Live Value from `127.0.0.1:8765` | On-Screen Wording |
|---|---|---|---|---|---|---|
| **01** | `0:00.0–0:03.8` | `₹29.80` (real drafted payout dispute) | `GET /api/decisions` (`id = dec_5e719c98deff4c4695fe`) | `proposed_action.amount.amount`, `currency`, `approval_status` | `"29.80"`, `"INR"`, `"pending"` (`branch:hyd-tolichowki`) | `It was only ₹29.80.` |
| **01** | `0:00.0–0:03.8` | `27%` vs `22%` commission | `GET /api/decisions/dec_5e719c98deff4c4695fe` | `decision.proposed_action.draft` | `"commission charged at 27% instead of the contracted 22% (claim INR 29.80)"` | `Commission billed at 27% instead of 22%.` |
| **02** *(Hero)* | `0:03.8–0:10.8` | `7,584` orders; `14` wrong; `4` Hyderabad shops (`3` with errors, `1` clean) | `GET /api/decisions` (8 `payout.reconcile` records) | Sum of unique `window_orders` per branch (`1,786 + 2,130 + 1,756 + 1,912`); sum of `actual_outcome.values.findings` (`6 + 6 + 2 + 0`) | **`7,584`** orders; **`14`** wrong across **3** of **4** Hyderabad shops (Tolichowki 6, Gachibowli 6, Banjara 2, Kondapur 0) | `It's always only.` / `7,584 orders. 14 wrong.` |
| **03** | `0:10.8–0:15.0` | `₹4,007.28` across `5` drafted disputes (`₹29.80`, `₹758.38`, `₹811.70`, `₹1,115.20`, `₹1,292.20`); `5,291` payout lines | `GET /api/decisions` (`payout.dispute` & `payout.reconcile`) | Sum of `proposed_action.amount.amount` across 5 disputes; sum of `len(stmt['lines'])` across 8 statements | **`₹4,007.28`** (`5` pending disputes), **`5,291`** payout lines, Kondapur `₹0.00` | `₹4,007.28 · 5 claims · 3 shops` |
| **04** | `0:15.0–0:18.0` | `5` pending payout claims waiting on `APPROVE` (`1`) | `GET /api/decisions` + `GET /api/org` | Count of `payout.dispute` with `approval_status == "pending"`; `cell_payout_reconciler.autonomy["payout.raise_dispute"]` | `5` pending disputes (`26` total pending); autonomy `1` (`APPROVE`) | `Tonight.` (Clock I — Minute, left third) |
| **05** | `0:18.0–0:21.0` | `5,291` payout lines; `16` evidence receipts; `0` tokens | `GET /api/decisions/dec_5e719c98deff4c4695fe` + `GET /api/costs` | `len(decision.evidence_memory_ids)`, `len(evidence)`, `cell_payout_reconciler.tokens` | `5,291` lines, **`16`** receipts, **`0`** tokens (`13` decisions) | `This week.` (Clock II — Week, center) |
| **06** | `0:21.0–0:24.0` | `53` tasks; `38%` meat overrides; `30` cross-cell reads | `GET /api/evolution` (`evo_fa6ab34595834d05affc`) + `GET /api/memory-reads` | `checks[tasks_in_window].value`, `checks[quality_drop_worst_cluster].value`, `totals.cross_cell_reads` | `53.0`, `0.379` (`38%` in `reason`), `30` cross-cell reads (of `11,576`) | `This season.` (Clock III — Season, right third) |
| **07** | `0:24.0–0:34.0` | Same verified figures across accelerating 3-clock cuts | Same as Shots 04–06 | Same | Same | *(no captions during 9–19 s cross-cut)* |
| **08** | `0:34.0–0:40.0` | `Approve · ₹29.80 · 16 receipts` | `GET /api/decisions/dec_5e719c98deff4c4695fe` | `proposed_action.amount.amount`, `len(evidence)` | `"29.80"`, `16` | `Approve` |
| **09** | `0:40.0–0:43.2` | `PENDING → APPROVED` (illustrative owner tap) | `GET /api/decisions/dec_5e719c98deff4c4695fe` | `approval_status = "pending"`, `external_facing = true`, `reversible = true` | Read-only demo untouched; illustrates `APPROVE` gate | `Approved` (`Tap. Approved.`) |
| **10** | `0:43.2–0:46.2` | Drafted claim leaves to simulated outbox | `GET /api/decisions/dec_5e719c98deff4c4695fe` | `proposed_action.kind = "payout.raise_dispute"`, `proposed_action.draft` (`"Draft (not sent unless executed)"`) | Outbox dispatch only — never money arriving | `DISPATCHED → OUTBOX` |
| **11** | `0:46.2–0:49.5` | Findings in 3 of 4 Hyderabad shops (`6`, `6`, `2`, `0`) | `GET /api/decisions` (`payout.reconcile`) | Per-branch `actual_outcome.values.findings` | Tolichowki `6`, Gachibowli `6`, Banjara `2`, Kondapur `0` | `14 findings · 3 of 4 kitchens` |
| **12** | `0:49.5–0:57.5` | The Bargainer splits: `Meat` (`29`) + `Staples` (`24`), both `SUGGEST` (`0`), gain/cost `2.51×` | `GET /api/evolution` (`evo_fa6ab34595834d05affc`) + `GET /api/org` + `GET /api/costs` | `result_cell_ids`, `cells[].autonomy`, `costs[id].decisions`, `checks[gain_per_cost].value` | `cell_a50577f26783403fb32e` (`29`, autonomy `0`), `cell_4e638cc015794cf0852d` (`24`, autonomy `0`), `gain_per_cost = 2.51` | `The Bargainer splits. Meat (29) · Staples (24)` |
| **13** | `0:57.5–1:03.0` | `₹29.80` · `16` evidence receipts (story mode tile 1) | `GET /api/decisions/dec_5e719c98deff4c4695fe` | `proposed_action.amount.amount`, `len(evidence)` | `"29.80"`, `16` | `SCREEN: story mode tile 1` |
| **14** | `1:03.0–1:08.5` | `10` active cells (`5` org branches incl. Dubai Karama), `2` UAE residency denials (story mode tile 2) | `GET /api/org` + `GET /api/evolution` (`evo_603f9672ee3849638951`) | `len(cells)`, `checks[residency_denials_in_window].value` | `10` active cells, `2.0` residency denials (`federate.v1`, `proposed`) | `SCREEN: story mode tile 2` |
| **15** | `1:08.5–1:14.0` | `4` family-client red-line blocks (story mode tile 3) | `GET /api/decisions` | `approval_status == "denied"` and `"udhaar_regular_clients"` in `policy.matched_line_ids` | `4` denied (`dec_197201c1779040b5b631`, `dec_d217ed5b378f486f896a`, `dec_213be13509ed47e798b4`, `dec_996dedfa5bf94ba0b496`) | `SCREEN: story mode tile 3` |
| **16** | `1:14.0–1:24.0` | Logo B (`Thread`) exact geometry | `brand/v2/logo/marks.py` | Order-2 Hilbert curve, `r=3`, spore `(3, 21)` | Exact SVG path | `It starts small.` / `It grows specialists when the work demands it.` + Logo B |

---

## Correction 2026-12-24 (co-director check, verified by lead)

- **Shot 02 scale line is now `5,528 orders. 14 wrong.`** 7,584 is every order in the demo week (seed 7, week of 14 Dec), including 2,056 direct orders that never touch a delivery app. Only the delivery-app orders are payout-checked: swiggy 2,863 + zomato 2,665 = **5,528**. Verified by running `mycelium.synth.orders.generate_orders(Random("orders:7:2026-12-14"), 2026-12-14, hyderabad branches)` with the build venv. The hero must draw 5,528 lights, not 7,584.
- **Shot 08:** "16 receipts" → **"16 pieces of evidence"** (`len(evidence_memory_ids) == 16`: 1 payout statement, 7 daily order files, 7 days of refund notes, 1 report).
- **Shot 03:** ₹4,007.28 is the amount *claimed* across 5 drafted claims. Always call them "claims", never money lost or owed (the planted losses total ₹3,992.56).
- **Fixed snapshot:** the film uses the seed-7 demo week (14 Dec), which is deterministic. A live reset reproduces the same values.
