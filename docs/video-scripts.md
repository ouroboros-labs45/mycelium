# Mycelium: video scripts, one per event

Built from `docs/pitch-story.md` and `docs/demo-script.md`. Every number is in `docs/contextcon-evidence.md` or `docs/bwb-r1.md`. Say "synthetic" out loud at least once in every video.

**What each shot needs**
- **[HAVE]**: already in a backup recording. Cut it from `out/demo-3min.mp4` or `out/demo-5min.mp4`; the beat name is given.
- **[REC]**: a new screen recording of the running app. About 1 minute of work each: run the story, click, record.
- **[VOICE]**: Minhaj's voice-over.
- **[FACE]**: Minhaj on camera.
- **[SLIDE]**: a still or a diagram. Pip makes these from the pitch story.

**Backup beats we have:**
- 3-minute cut: intro, ledger, split, forecast (with the router), human, federate, cost.
- 5-minute cut adds: council, whatif, referee, umrah.

**Not recorded yet** (each is one [REC]):
- the "Who read whose memory" panel and its Show one
- a Zomato dispute's "Learned from another cell" and "Terms relied on" blocks
- the Export why page
- the autonomy dial stepping back down after two rejections (reclaim)

---

## 1. KitBreeze: 90-second LinkedIn pitch

Casual, hook first, Minhaj talking to the camera. Vertical 9:16 or square. Burn the captions in; LinkedIn plays muted.

| Time | Shot | Say |
|---|---|---|
| 0:00–0:07 | [FACE] | "A delivery payout can deduct a refund that was the rider's fault. Who checks every line?" |
| 0:07–0:20 | [FACE] | "We built a synthetic Hyderabad biryani brand to test this: four outlets there and one in Dubai. Picture nobody there having time to check every statement." |
| 0:20–0:40 | [HAVE] ledger, then [REC] dispute with "Learned from another cell" · [VOICE] | "So we built Mycelium. It starts small, and grows specialists when the work demands it. Here it reconciles a week of payouts, finds the bad deductions, and drafts the dispute. Each claim links to the exact orders and the clause it relies on." |
| 0:40–0:58 | [HAVE] split · [VOICE] | "When a job gets too big, it splits. The buyer became a meat specialist and a staples specialist, and it logged why." |
| 0:58–1:12 | [HAVE] human · [VOICE] | "Some things stay human. It never chases a family client for money. That's in code, not in a prompt. Say no twice and it hands control back to you." |
| 1:12–1:30 | [FACE] | "It starts small, grows the team your business needs, and shows its working. We're building it for KitBreeze. Comment if you run a cloud kitchen; I'd love to test it on real statements." |

Before posting:
- Check the KitBreeze rules: hashtags, tags and length.
- Don't mention prize money.
- Minhaj posts it himself; we never post for him.

---

## 2. ContextCon (Meko): under 5 minutes

Theme: what shared memory changes, shown with evidence. Three parts: Meko usage, the 115 → 139 result, and one decision explained from its trace in 2 minutes. Screen and voice-over; the face is optional.

| Time | Shot | Say |
|---|---|---|
| 0:00–0:20 | [FACE] or [SLIDE] title | "Most agent teams give each agent its own memory. We asked what one shared memory actually changes, and measured it." |
| 0:20–0:50 | [HAVE] intro (org graph) · [VOICE] | "Mycelium is an AI organism for a business: cells that split and hand over control, sharing one memory. The memory is partitioned by country, India and UAE. The seed is a synthetic Hyderabad biryani brand." |
| 0:50–1:30 | [SLIDE] architecture: cells → Hivemind interface → Meko, with our sidecar · [VOICE] | "The memory runs on Meko. Every cell writes there, and text searches go to Meko's semantic search. The platform terms are a Meko knowledge base, and disputes quote the clause they rely on: Meko picked the right clause 10 times out of 10. Where Meko has no 'newest N of a kind' call, our sidecar fills in, and we report exactly how much it filled." |
| 1:30–2:30 | [SLIDE] evidence table (from contextcon-evidence.md) · [VOICE] | "The test: same inputs, run once with each cell's memory private and once shared, on SQLite and on Meko, 12 synthetic weeks. Private memory: 115 of 139 planted discrepancies caught. Shared: 139 of 139, on both backends. On the demo week that's four more orders across three claims, INR 2,641, and it costs 0.17% more tokens, not less. We don't claim a saving." |
| 2:30–4:30 | [REC] the 2-minute trace: "Who read whose memory" → Show one → open the dispute → "Learned from another cell" → evidence list → "Terms relied on" → Export why · [VOICE] | "One decision, explained from its trace. This Zomato dispute claims INR 686 back for order 0256. The order rows don't say why it was refunded. The Ratings Sleuth read the support tickets and wrote down the cause: rider issue. The Reconciler read that memory (here's its id and author) and claimed the money back. The clause it relies on came from the Meko knowledge base. Export why turns the whole trace into one page a person can read. With private memory, this claim is never made." |
| 4:30–4:55 | [FACE] or [SLIDE] | "Honest limits: the data is synthetic, the gap is built in by design to test the reuse path, and token costs are estimates. Code and evidence are in the repo." |

Notes:
- The organiser's criteria haven't been checked yet: a search summary says Meko use is 30% of the score and judges want "a baseline vs Meko, 10+ runs, explain a decision in 2 minutes". Someone with a login should check the Judging Criteria tab before recording.
- Don't call the rejection reminder Meko self-learning. It uses our index, not a Meko search.

---

## 3. Dubai Create AI Agents: demo video, 2–3 minutes (Business category)

Framing: a business owner's problem, measurable money, data protection (the rules require it), and what it would take to run in Dubai.

| Time | Shot | Say |
|---|---|---|
| 0:00–0:20 | [FACE] | "Small food brands across India and the Gulf lose money in payouts, waste and supplier prices, and can't afford a team to catch it. Mycelium is an AI team that grows inside the business." |
| 0:20–0:50 | [HAVE] ledger + [REC] dispute with "Learned from another cell" · [VOICE] | "It starts small. Week one: it reconciles Swiggy and Zomato payouts against orders and catches every planted error in our synthetic week, including refunds that were the rider's fault. External actions wait for the owner." |
| 0:50–1:15 | [HAVE] split · [VOICE] | "When a job outgrows one cell, it splits, and the reason is logged and can be undone." |
| 1:15–1:40 | [HAVE] human + [REC] reclaim (the dial steps back down) · [VOICE] | "The owner stays in charge. Each job has a dial: suggest, approve, auto. Some lines are never automated. And if the owner rejects twice with a reason, the AI gives that control back by itself." |
| 1:40–2:10 | [HAVE] federate · [VOICE] | "The Dubai outlet's data stays in the UAE. When a decision would have crossed borders, the organism proposed its own Dubai cell with a UAE memory partition. The owner approved it." |
| 2:10–2:35 | [HAVE] umrah · [VOICE] | "Same engine, different business: a Hyderabad Umrah operator with a Saudi team. It grew a different shape: it splits before Ramadan and hibernates after Eid." |
| 2:35–2:55 | [FACE] | "Next: a pilot on real statements with one outlet. Mycelium grows the team a business needs, shows its working, and gives control back when you say no." |

Notes:
- The rules say original work, not already on the market, protecting personal and company data. Say it's built from scratch for this.
- The grant needs a Dubai company or trade licence at payout. That's for Minhaj to decide; don't mention it in the video.

---

## 4. Zyrelyx: up to 3 minutes, architecture-heavy (architecture is 35% of the score)

Mostly diagrams with short app clips as proof. Voice-over; the face is optional at the start.

| Time | Shot | Say |
|---|---|---|
| 0:00–0:15 | [FACE] or [SLIDE] title | "Mycelium: a self-organising AI organism for a business. Here's how it's built." |
| 0:15–0:50 | [SLIDE] the architecture diagram from docs/bwb-r1.md (cells, Orchestrator, Hivemind, PolicyGuard, World Engine, Router, Referee) · [VOICE] | "Every worker is a cell behind one typed contract. Cells propose DecisionRecords. A PolicyGuard checks each one against the company's autonomy dial and its human-only lines before anything runs. Memory is one Hivemind interface. SQLite or Meko sit behind it, and partitions enforce data residency." |
| 0:50–1:20 | [SLIDE] evolution rules (split.v1's 8 conditions, hysteresis, worker cap and token-cost check, merge/retire, reclaim.v1) + [HAVE] split · [VOICE] | "The organisation changes shape through rules, not vibes. Split needs volume, two clear clusters, a quality drop and at least a 1.5× gain over cost, with hysteresis so it doesn't flap. Every change is an evolution record: reason, evidence ids and a metric snapshot. That's what the glass box replays." |
| 1:20–1:55 | [SLIDE] World Engine + Router + Referee + [HAVE] forecast, referee · [VOICE] | "Decisions with consequences go to a World Engine: a demand simulator driven by real weather, festivals and cricket. A Router picks the model or the simulator per decision type. An independent Referee scores both against a held-out generator that can't import the simulator, which a test enforces. Right now the simulator wins 56% of days against a 60% bar, so it stays in shadow." |
| 1:55–2:25 | [REC] Export why + "Who read whose memory" · [VOICE] | "Everything is traceable. Every decision links to the memories it read, and Export why renders the trace. Shared memory caught 139 of 139 planted discrepancies against 115 with private memory, for 0.17% more tokens." |
| 2:25–2:50 | [SLIDE] stack + tests: Python/FastAPI, SQLite/Meko, Vite/React, 244 tests, Docker · [VOICE] | "Python and FastAPI, React for the glass box, 244 tests, one Docker image. Same engine, two companies, different shapes, only the company file changes." |
| 2:50–3:00 | [SLIDE] end card | "Mycelium. Synthetic demo data; the code is all original." |

Notes:
- Zyrelyx's originality rules: every library is listed in CREDITS.md. Show that file for a second if time allows.
- The deadline is 31 Dec, 8:45 PM. It's a bonus event, so only do it if R2 is on track.

---

## Recording checklist
1. Fresh database, run the story once off camera, browser at 1440×900.
2. Record the four missing [REC] clips in one session: memory panel, dispute blocks, Export why, reclaim.
3. Minhaj records [FACE]/[VOICE] lines from this doc. Then edit: the [HAVE] beats come from the backup mp4s.
4. Re-run `bash scripts/record-demos.sh` if the UI changes before the final cut.
