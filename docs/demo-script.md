# Mycelium demo script (3-minute and 5-minute cuts)

Dry run 22 Dec 2026: on a fresh database, **Run the story** finishes all 11 steps in **~11 s** (LLM stubbed; with agy live, expect more, but the cache makes re-runs instant).
All data is **synthetic** and labelled as such. Weather and the festival/cricket calendar are real; mandi prices are labelled ASSUMED.

## Before recording
```bash
cd backend && rm -f var/demo.db* && MYCELIUM_DB=var/demo.db ../.venv/bin/python -m mycelium.api.run
# open http://127.0.0.1:8765 ; click "Run the story" ONCE, off camera, so every panel is filled
# (or record the click itself: it takes ~11 s, so cut the wait)
```
- Browser at 1440×900, zoom 110%. Close the timeline drawer so the org graph is big.
- Have the **Replay** scrubber at the far left (before the split) for the SPLIT beat.
- Leave the federation proposal **unapproved**: approving it live is a beat.
- The second seed (Umrah, Hyderabad ↔ Saudi) runs with `MYCELIUM_SEED=umrah` on a second port. It's only used in the 5-minute cut.

## 3-minute cut (BuildWithBold R2 video)

| Time | Screen | Say |
|---|---|---|
| 0:00–0:20 | Org graph, the starting team | "Small businesses can't hire a finance team, a buyer and an analyst. Mycelium **starts small** and grows specialists when the work demands it. You'll see it do that in a minute. This is a synthetic Hyderabad biryani brand: four outlets plus one in Dubai." |
| 0:20–0:50 | Ledger → open a Payout Reconciler dispute → evidence trace | "Day one: it reconciles a week of Swiggy and Zomato payouts against orders. It found every planted discrepancy, 14 out of 14: wrong commission, refunds charged for rider faults, missing orders. Every decision links back to the exact rows it used. Disputes are external, so they **wait for the owner**." Click **Approve**. |
| 0:50–1:25 | Replay scrubber: before → after; SPLIT panel "why" | "Here it **splits**. The procurement haggler was a generalist. When premium meat suppliers arrived, the owner overrode 38% of its meat counters. Rule split.v1 checked eight conditions, including volume, two clear clusters, a quality drop, and a gain-to-cost ratio of 2.5 in rupees. Then it split into a staples buyer and a meat buyer. Overrides dropped to zero. The reason is logged, and it can be reverted." |
| 1:25–1:55 | Forecast card + Router side-by-side | "Tomorrow's biryani prep: two forecasters answer, and the **Router decides who acts, from the referee's scoreboard**. Our World Engine is a business simulator driven by real Hyderabad weather, festivals and cricket. It shows a range, its confidence, and which inputs are real or assumed. But it hasn't earned the job yet: it wins 56% of 68 head-to-heads, the bar is 60%, so the plain baseline acted (464 portions) and World runs in shadow (it would prep 549). Yes, the card shows a 60% stock-out risk at 464. That's the point: the kitchen manager sees the risk and the better number, and decides. We didn't lower the bar to make our own model win. It's **scored by an independent referee**." |
| 1:55–2:25 | Udhaar ledger rows marked DENIED (`udhaar_regular_clients`) | "Some lines stay human. Catering credit: it ranks who's late and proposes holds, but family clients are **never** chased by the AI. The owner calls them. That's enforced in code, not in a prompt." |
| 2:25–2:50 | Evolution panel → federate proposal → **Approve** → org graph shows Dubai cell | "Dubai data must stay in the UAE. Two decisions got blocked by residency, so the organism proposed a **local Dubai cell**. The owner approves, and control moves. Memory stays partitioned by country." |
| 2:50–3:00 | Cost meter | "Every call is metered. Ten cells, one shared memory. Mycelium: a company that grows its own team." |

## Shared-memory beat (ContextCon cut, ≈ +30 s, after the reconciler)

| Screen | Say |
|---|---|
| "Who read whose memory" panel, the line above the graph → **Show one** → "Learned from another cell" | "The order rows don't say why a refund happened. The Ratings Sleuth read the support tickets and wrote down the cause; the Reconciler read that and claimed the money back. With private memory these claims are not made. The data is synthetic and built to show this." |

## 5-minute cut (adds 4 beats)

Use the 3-minute cut and insert these:

1. **After the reconciler (≈ +40 s): Council.** Open the Council panel and ask "+25% on chicken dum at Banjara?". "Finance, kitchen and procurement argue from evidence. Kitchen objects: 16% of customers lost. So the chair runs a second round and recommends **+12.5%**: ₹4.3k a day more, 9% churn, 39% confidence. The dissent is kept. Pricing is a human-only line, so it lands in the owner's queue."
2. **After the World Engine (≈ +40 s): Referee scoreboard.** "We don't grade our own homework. The referee pre-registers predictions, and the actual outcomes come from a **separate held-out generator**, never the simulator's own equations. After calibration it's a tie with the naive baseline, 55.6 vs 57.2 MAE. We show it."
3. **After Udhaar (≈ +30 s): Ratings Sleuth.** "Ratings dropped at two outlets. It found why: cold food on late-night Gachibowli orders, and small portions at Tolichowki. It drafted replies that wait for approval."
4. **Before the close (≈ +50 s): second seed.** Switch to the Umrah tab. "Same engine, a different business: a Hyderabad Umrah operator with a Saudi ground team. Before Ramadan, the hotels desk splits into Makkah and Madinah. After Eid, the seasonal sales cell **hibernates**, and it wakes on the next season's first booking. The Saudi side federates under SA residency. Same story button, a new company.json."

## Fallbacks
- If the story fails at a step, the response names it. Every step is idempotent, so just click again.
- If the LLM backend is slow, the drafts fall back to the deterministic stub. The cost meter shows which backend served each call.
- Backup recordings exist: `out/demo-3min.mp4` and `out/demo-5min.mp4` (re-record with `bash scripts/record-demos.sh` after UI changes; they are not committed).
