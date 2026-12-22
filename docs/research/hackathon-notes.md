# Hackathon notes: what judges ask for, where we are weak, what to build next

Researched 22 Dec 2026. Confidence is marked, because the official ContextCon page would not load its tabs to a plain
fetch. **Someone with a HackerEarth login should read the Judging Criteria and Submission Guide tabs.**

## ContextCon (Meko)

| Fact | Source | Confidence |
|---|---|---|
| Deadline 18 Jan 2027 12:29 PM IST (17 Jan about 11 PM PT). Aim for the 17th. | [Internshala](https://internshala.com/competitions/contextcon-ai-hackathon/) | listing site |
| Public repo with setup steps and a demo video under 5 minutes are required; architecture and Meko notes optional | Internshala | listing site |
| 8 themes: coding agents, customer support, fraud detection, marketing, financial planning, medical records, auditability, token efficiency | Internshala | listing site |
| Prizes $4,000 / $2,500 / $1,500, plus **$1,000 Best Use of Shared Memory** and $1,000 People's Choice | Internshala | listing site |
| "Use of Meko" 30%: depth of memory, knowledge, datapacks and the self-learning loop | [HackerEarth](https://www.hackerearth.com/community/challenges/hackathon/contextcon-remember-everything/), seen only through a search summary | **unverified** |
| Impact 25%, innovation 15% | a participant's repo | **unverified** |

### Theme
**Auditability.** Evidence traces, who-read-whose-memory, pre-registered predictions and code-level human-touch lines
already exist. Not token efficiency: sharing memory saves us no tokens (272.6 vs 273.1 per decision).

### Where we are weak on "Use of Meko"
| Meko feature | Today |
|---|---|
| Memories, one datapack per residency | used |
| Search | 4 searches in the whole story; 316 listings come from our sidecar |
| Recall without the sidecar | 136 of 139 planted discrepancies (3 of 12 weeks had a miss) |
| Self-learning loop | rejection reasons become memory and come back with the next proposal; found by a local index, **not by a Meko search** |
| Knowledge base | holds the platform terms; disputes quote the clause its search picks (10 of 10 on the demo week) |
| Conversations, memory extractor, artifacts | not used |

### Ideas, in the order I would do them
1. **Platform terms in the knowledge base.** (built) Put the Swiggy/Zomato commission terms in as a document; a dispute draft
   cites the clause it relies on. Visible Meko use a judge understands at once. Needs a check of what Meko Local's
   knowledge base API offers.
2. **A learning loop that changes behaviour, safely.** Two rejections for the same reason on an `AUTO` capability drop
   it back to `APPROVE`. It only ever makes the organism more careful.
3. **"Why did it do that?" in one click.** From a decision: evidence, which cell wrote each item, the policy lines and
   the prediction, as one exportable record. This is the Auditability pitch.
4. **Meko Cloud run.** The same benchmark against Cloud, if judges expect it. Its search takes no filters, so results
   need checking. Someone has to create the key and keep it out of chat and the repo.

### Do not claim
- Meko alone gives the recall (say "Meko search plus our sidecar").
- A token saving.
- That we beat an LLM: the baseline is a stub.
- Real-world accuracy: the data is synthetic and built so that sharing matters.

## BuildWithBold round 1 (29-30 Dec): still open
- Team name and the three team entries in `docs/bwb-r1.md` are placeholders. Only the team can fill them.
- Backup videos are recorded (`scripts/record-demos.sh`; re-record after the new memory panel).

## Beyond the hackathons
- **One real export.** A single restaurant's Swiggy or Zomato settlement sheet, anonymised, would say more than any
  number of synthetic weeks. Ask before using it, and keep it out of the repo.
- **A real LLM behind the baseline**, so "World vs LLM" means what it says.
