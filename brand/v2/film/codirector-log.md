# Co-Director Notes Log (`brand/v2/film/`)

Every external co-director note was verified against the live demo API (`http://127.0.0.1:8765`, read-only GETs) and `brand/audio/SOURCES.md` before inclusion.

| # | Idea / Note | Status | One-Line Reason |
|---|---|---|---|
| 1 | Scale `"7,584 orders. 14 wrong."`; payouts checked for 4 Hyderabad shops only, errors in 3 of them (Dubai not payout-checked) | **USED** | Verified live via `GET /api/decisions` (`1,786 + 2,130 + 1,756 + 1,912 = 7,584` orders; `6 + 6 + 2 + 0 = 14` findings across Tolichowki, Gachibowli, Banjara; Kondapur clean with 0; Dubai not reconciled). |
| 2 | Hero shot: continuous pull-back over receipts laid out like a city at night, one light per order, 14 slightly chanterelle, hand-drawn circle around each | **USED** | Built and rendered as standalone 7.0 s 1080p final-look `hero.mp4` using Three.js r170 instanced 7,584 lights + custom GLSL anamorphic bloom/tilt-shift shader + projected hand-drawn ink circles, plus Shot 02 in storyboard/animatic. |
| 3 | Three clocks: locked object, screen position & sound (`0–9 s` intro with `"Tonight."`/`"This week."`/`"This season."`; `9–19 s` shrinking cuts, same order, no captions; `19–25 s` merge into horizontal line → Approve button) | **USED** | Adopted verbatim as Act II (`0:15.0–0:40.0`, exact 25 s) with left/center/right fixed thirds and locked licensed foley per clock. |
| 4 | Tone: funny heist treatment of ₹29.80; no slow dread past ~15 s | **USED** | Restructured pacing so Act I finishes at `0:15.0` and Act II launches into crisp rhythmic heist cuts with dry visual wit. |
| 5 | After tap, show drafted claim LEAVING to outbox, never money arriving | **USED** | Shot 10 shows `DISPATCHED → OUTBOX` (simulated delivery-app outbox) with zero incoming-cash framing, matching real backend behaviour. |
| 6 | Network lights a thread only when a worker finds something, never spreading shop-by-shop on its own | **USED** | Replaced shop-by-shop crawl with finding-triggered threads on the 3 error shops only (Kondapur stays dark with 0 findings). |
| 7 | Silence starts ~1.5 s before thumb lands; first sound after tap is shutter rolling down (licensed only, else keep silence); music enters under the split | **USED (silence for shutter)** | Silence starts at `0:40.0` (`1.6 s` before `0:41.6` CC0 tap); no licensed shutter sound exists in `brand/audio/foley/`, so real silence holds while the shutter rolls down visually, and *Deep Urban* enters cleanly under the Bargainer split (`0:49.5`). |
| 8 | Lines: open `"It was only ₹29.80."`, pull-back `"It's always only."`, keep end lines as is | **USED** | Added `"It's always only."` over the receipts-city pull-back while keeping the exact opening and closing lines. |
| 9 | 15 s teaser structure (`0–3` open, `3–8` pull-back + `"7,584 orders. 14 wrong."`, `8–11` circles + story-mode screen, `11–13` thumb/silence/shutter, `13–15` `"It starts small."` + logo; `"Example data."` on every number) | **USED** | Adopted verbatim in `treatment.md` §6 with `Example data.` enforced on every numeric beat. |
| 10 | Renaming "The Bargainer" | **SKIPPED** | PM chose "The Bargainer" as the plain-English title in story mode; keeping the exact name ensures film-to-product continuity. |

## Round 2: storyboard fact/clarity check (friend-a, 24 Dec)
| # | Idea | Decision | Reason |
|---|---|---|---|
| 1 | 7,584 → 5,528 app orders | USED | Lead verified via the synth generator: 2,056 of the 7,584 are direct orders that are never payout-checked |
| 2 | "16 receipts" → "16 pieces of evidence" | USED | Evidence is statement + order files + refund notes + report, not receipts |
| 3 | ₹4,007.28 is "claims", never losses | USED | Honesty rule; planted losses are ₹3,992.56 |
| 4 | Shot 01: line alone; move 27%/22% to shot 05 | USED | One idea per shot; the statement line is where the % belongs |
| 5 | Shot 12: units ("29 meat jobs, 24 staples jobs"); "Both start by only suggesting." | USED | Bare numbers confused our fresh viewer too |
| 6 | Shot 06: season clock = team changing shape, not a lit thread | USED | Our fresh viewer also lost "This season"; it now sets up the split |
| 7 | Shots 13–15: one highlight + one caption each; cut the UAE boundary if needed | USED | Fresh viewer called them placeholders; keeping 2 screens if time is tight |

## Round 3 (final text check, 24 Dec)
- USED: shot 10 caption → "The drafted claim goes to a simulated outbox." (nothing is connected to a delivery app)
- USED: shot 05 "This season." → "This month." (the split follows three weeks of quotes)
- NOTED: "The Bargainer" — story mode uses this name; the hood view says "Procurement Haggler". Flag for task 8 / Minhaj to unify before a combined demo.
- NOTED: order #0206 was placed 13:45 on 18 Dec; the "Tonight" shot shows the owner's close-of-day review, not the order time. OK.
- All numbers verified by friend-a against seed 7, build 9e173e1.
