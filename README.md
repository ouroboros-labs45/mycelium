# Mycelium

An AI organism that joins a business as one cell, splits into specialists (axis 1) and delegates or
reclaims control per capability (axis 2), with one shared hivemind memory partitioned for data residency
(India / UAE). Decisions are tested in a World Engine fed real local signals and scored by an independent
Referee. Everything is visible in a "glass box" UI.

Demo company: **Dum & Co. Biryani** — a SYNTHETIC Hyderabad cloud-kitchen brand with one Dubai outlet,
driven by real local signals (mandi prices, weather, iftar times, festivals, cricket).

- Interfaces: [docs/interfaces-v0.md](docs/interfaces-v0.md) (code: `backend/mycelium/contracts/`)
- Third-party code and data: [CREDITS.md](CREDITS.md)

## Dev
```bash
python3 -m venv .venv && .venv/bin/pip install -e 'backend[dev]'
cd backend && ../.venv/bin/python -m pytest -q
```

## Run the vertical slice (glass box)
```bash
(cd ui && npm ci && npm run build)            # FastAPI serves ui/dist at /
cd backend && MYCELIUM_DB=var/demo.db ../.venv/bin/python -m mycelium.api.run   # http://127.0.0.1:8765
```
Then in the page: **Load synthetic week** → **Run weekly reconciliation**. For a World Engine forecast:
`curl -XPOST 127.0.0.1:8765/api/tasks -H 'content-type: application/json' -d '{"kind":"prep.forecast","payload":{"outlet_id":"hyd-banjara"}}'`.
State lives in the SQLite file, so a restart keeps the cells, dials, ledger, events and evidence.
UI dev server: `cd ui && npm run dev` (127.0.0.1:5173, proxies /api).

## Layout
- `backend/mycelium/contracts/`: signed-off v0 interfaces (pydantic + Protocols)
- `store/`: SQLite Hivemind (residency partitions), event log, decision + cost ledgers
- `runtime/`, `cells/`: Organism, PolicyGuard gate, Orchestrator, Payout Reconciler, Prep Forecaster
- `synth/`: SYNTHETIC orders + Swiggy/Zomato payouts with a hidden answer key (the reconciler never reads it)
- `drivers/`, `world/`: real local signals + the segment-demand World Engine v0
- `groundtruth/`: held-out outcome generator for the Referee (must not import `world`, enforced by a test)
- `api/`: FastAPI; `ui/`: Vite + React glass box
