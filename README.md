# Mycelium

**[Try the live demo](https://mycelium-liard-seven.vercel.app/) and say what keeps going wrong at work.** Tap **Bakery** to see it: three problems in the owner’s own words, which one to look at first, and a first job for each. Approve the jobs you want and tick them off as you finish. [Demo instructions, comparison results and pilot boundaries](docs/product-review.md).

An AI organism that joins a business as one cell, splits into specialists (axis 1) and has owner-set autonomy
dials per cell and capability (axis 2), with one shared hivemind memory partitioned for data residency
(India / UAE / Saudi). Decisions are tested in a World Engine fed real local signals and scored by an independent
Referee. Everything is visible in a "glass box" UI.

Split children start at `SUGGEST`; only the owner turns a dial up. Two owner rejections with reasons, on the same cell and capability within 7 days, lower
it one level, never below `SUGGEST`; cell types built to split (procurement, Umrah hotels) are exempt for now.
Raising a dial automatically is designed, not yet live.

Demo company: **Dum & Co. Biryani** — a SYNTHETIC Hyderabad cloud-kitchen brand with one Dubai outlet,
driven by real local signals (weather, iftar times, festivals, cricket). Mandi prices are ASSUMED until a data.gov.in key is added.
Second seed on the same engine: **Noor Umrah Tours**, a SYNTHETIC Hyderabad ↔ Saudi Umrah operator.

- Interfaces: [docs/interfaces-v0.md](docs/interfaces-v0.md) (code: `backend/mycelium/contracts/`)
- Third-party code and data: [CREDITS.md](CREDITS.md)

## Dev
```bash
python3 -m venv .venv && .venv/bin/pip install -e 'backend[dev]'
cd backend && ../.venv/bin/python -m pytest -q
```

## Run the packaged demo

From the extracted release folder with Python 3.12, use the bundled frontend.

```sh
python3 -m venv .venv
.venv/bin/pip install -e backend
.venv/bin/python scripts/run_demo.py
```

Open http://127.0.0.1:8765 after startup. Use fictional data. See [business understanding](docs/product-review.md#business-understanding) for optional local language matching and evaluation results.

## Quickstart (both seeds)
Needs Python 3.12 and Node 22. Company data is SYNTHETIC; the real local signals come from a cached driver snapshot.
```bash
python3 -m venv .venv && .venv/bin/pip install -e 'backend[dev]'
(cd ui && npm ci && npm run build)                       # FastAPI serves ui/dist at /

cd backend
MYCELIUM_PUBLIC=1 MYCELIUM_AUTO_STORY=1 MYCELIUM_LLM=cached MYCELIUM_DB=var/demo.db ../.venv/bin/python -m mycelium.api.run
```
Open http://127.0.0.1:8765 after startup. Both businesses run in separate databases.
Use `?view=classic` for the receipt, `?view=fees` for a browser-only commission check, `?view=film` for both examples, and `?view=onboard` for fictional records.
The receipt saves to a simulated outbox. No payment or message leaves the demo.
Set `MYCELIUM_BUSINESSES=single` only for a headless single-seed API.

- Or headless: `curl -XPOST 127.0.0.1:8765/api/demo/story`.
- The story is idempotent: clicking it again (or after a restart) skips the steps already done. A second click while it's still running gets a 409.
- To start over, stop the server and delete the DB file (`rm backend/var/demo.db*`).
- State lives in SQLite, so a restart keeps the cells, dials, ledger, events, evidence and evolution records.
- Env: `MYCELIUM_SEED` biryani|umrah · `MYCELIUM_DB` · `MYCELIUM_PORT` (default 8765) · `MYCELIUM_LLM` auto|agy|gemini|stub (default auto: headless agy → Gemini free tier if `GEMINI_API_KEY` is set → deterministic stub; the LLM only writes narrative and drafts, never numbers).
- API errors are always JSON `{detail}` (or `{error, detail, path}`); unexpected errors return a reference id, never a stack trace.
- UI dev server: `cd ui && npm run dev` (127.0.0.1:5173, proxies /api). Docker and deploy options: [docs/deploy.md](docs/deploy.md). Demo video script: [docs/demo-script.md](docs/demo-script.md).

Paste a list you already keep: on the homepage, open **Got a list with dates?**. Unpaid bills show who to chase first, with the reminder written. A job tracker shows where the days go and what is stuck. Due dates for each step show where delays start. Method and limits: [docs/product-review.md](docs/product-review.md#how-one-problem-feeds-another).

## Layout
- `backend/mycelium/contracts/`: signed-off v0 interfaces (pydantic + Protocols)
- `store/`: SQLite Hivemind (residency partitions), event log, decision + cost ledgers
- `runtime/`, `cells/`: Organism, PolicyGuard gate, Orchestrator, Payout Reconciler, Prep Forecaster
- `synth/`: SYNTHETIC orders + Swiggy/Zomato payouts with a hidden answer key (the reconciler never reads it)
- `drivers/`, `world/`: real local signals, ASSUMED mandi prices + the segment-demand World Engine v0
- `groundtruth/`: held-out outcome generator for the Referee (must not import `world`, enforced by a test)
- `api/`: FastAPI; `ui/`: Vite + React glass box
