# Mycelium: pitch story (draft for the Dubai pitch)

One page, in plain words. Every number comes from `docs/contextcon-evidence.md` or `docs/bwb-r1.md`. The demo data is synthetic, and we say so on stage.

## 1. The problem

Picture a Hyderabad biryani brand with four outlets and one in Dubai (ours is synthetic). It can lose money in places nobody has time to look:
- Delivery payouts can deduct refunds that were the rider's fault.
- Prep is guessed, and the leftovers get thrown away.
- Suppliers quote whatever they like.
- Credit customers pay late.
- The Dubai outlet has a different rulebook.

The owner can't hire an analyst for each of these. Today's AI tools are one chatbot that forgets everything and can't be trusted to act on its own.

## 2. The organism

**It starts small. It grows specialists when the work demands it.** The demo shows the first point below live:
- **It splits** when a job gets too big. The procurement cell becomes meat and staples specialists, and it logs why it split.
- **It hands over control one job at a time.** Each job has an autonomy dial: suggest → owner approves → auto. If the owner rejects twice with a reason, the dial goes back down by itself.
- **It never crosses the owner's red lines** ("human-touch lines"). They are enforced in code, not in a prompt.
- **All cells share one memory**, kept in separate partitions by country (India vs UAE data residency). Every decision links to the exact memories it used, and "Export why" turns that into a page anyone can read.
- **It tests big calls in a World Engine** before acting. The World Engine is a business simulator fed real Hyderabad and Dubai signals: weather, Ramadan and festivals, cricket fixtures. An independent Referee scores it against outcomes it never saw.

## 3. Two companies, three shapes

Same engine; only the company file changes.
- **Biryani brand (Hyderabad + Dubai):** the cells **split** (procurement → specialists), and Dubai **federates** with its own compliance cell and UAE data partition.
- **Umrah travel operator (Hyderabad ↔ Saudi):** before Ramadan the hotels desk splits into Makkah and Madinah. After Eid the seasonal sales cell **hibernates**, and it wakes on the next season's first booking. The Saudi team federates under Saudi residency.

The three shapes are split, federate and hibernate. Every change appears on a live org chart with its reason and evidence.

## 4. Honest results

- **Shared memory catches what silos miss.** Order data has no refund reasons; those live in the ratings cell's triage of support tickets. Only when the payout cell can read that memory does it see platform-fault refunds:
  - 12 weeks: **115/139 → 139/139** discrepancies caught.
  - 30 weeks: 295/365 → 365/365.
  - Demo week: INR 2,641 in claims found only through shared memory (INR 3,992.56 across all five drafted disputes), with each claim pointing back to the memory it came from.
- **It costs about the same.** Shared memory adds +0.17% estimated tokens (91 tokens over the whole story). The payout cell does plain arithmetic and uses no LLM at all.
- **The simulator is honest about itself.** It is 11–17% off on held-out demand. It beats a seasonal-naive baseline by only a little (MAE 55.6 vs 57.2 portions, 56% of paired days), which is under our 60% bar. So the system **does not** trust it yet, and the screen says so.
- **What we don't claim:**
  - The data is synthetic and the discrepancies are planted.
  - LLM costs are estimates from a stub, not a bill.
  - Mandi prices are labelled ASSUMED until we have a data.gov.in key.

## 5. Roadmap

- **Next:** live LLM calls with a real cost meter; the Referee scoring live decisions, so the router promotes the simulator only when it earns it.
- **Then:**
  - Real Swiggy/Zomato statement imports, starting with one pilot outlet.
  - Real mandi prices.
  - Meko Cloud as the shared memory.
- **Later:** the same organism for other multi-branch businesses (clinics, coaching chains). Only the company file changes.

**One line to end on:** "It doesn't replace your staff with one big bot. It grows the team your business needs, shows its working, and gives control back when you say no."
