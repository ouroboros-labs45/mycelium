# Mycelium — Setup & Verification Guide

Mycelium runs as a single self-contained process (FastAPI API + built React glass-box UI + SQLite database + offline local driver cache) on `linux/arm64` and `linux/amd64`. No external API keys are required for the default setup.

---

## 1. Quick Start (One Command via Docker)

Requires Docker and `curl`. The deploy script builds the multi-stage image (`node:22-slim` → `python:3.12-slim`) and binds strictly to `127.0.0.1:8765` with a named persistent volume.

```bash
# Seed 1: Dum & Co. Biryani (SYNTHETIC Hyderabad cloud kitchen + Dubai outlet)
./scripts/deploy.sh local biryani
# -> http://127.0.0.1:8765

# Seed 2: Noor Umrah Tours (SYNTHETIC Hyderabad <-> Saudi operator)
./scripts/deploy.sh local umrah
# -> http://127.0.0.1:8765 (or pass MYCELIUM_PORT=8766 to run alongside biryani)
```

If running on a remote Linux host, forward the port locally:

```bash
ssh -L 8765:127.0.0.1:8765 <your-host>
```

Open `http://127.0.0.1:8765`. On first boot the container runs the demo story by itself (11 steps, ~11 s on Biryani; 8 steps, ~15 s on Umrah), so the story has normally already run when you open it. Without Docker (section 3), click **Run the story**.

---


## Public deployment (judge link)

Both demo companies run in public-demo mode (rate limits, `POST /api/demo/reset`, cached LLM only, story auto-runs on first boot):

```bash
./scripts/deploy.sh public     # docker compose: biryani on 127.0.0.1:8765, umrah on 127.0.0.1:8766
./scripts/deploy.sh tunnel     # prints Cloudflare Tunnel steps (Oracle VM option)
./scripts/deploy.sh fly        # prints flyctl steps (Fly.io option; fly.toml is pre-set for public mode)
```

Nothing is exposed to the internet by these scripts on their own; the tunnel and Fly steps are printed for a human to run.

## 2. Raw Docker Build & Run Alternative

```bash
docker build -t mycelium:local .

docker run -d --name mycelium \
  -p 127.0.0.1:8765:8765 \
  -v mycelium-data:/data \
  -e MYCELIUM_SEED=biryani \
  -e MYCELIUM_LLM=cached \
  -e MYCELIUM_AUTO_STORY=1 \
  mycelium:local
```

For hosts without a Docker bridge NAT chain (e.g., certain cloud VMs after firewall reload), run with host networking while keeping localhost binding:

```bash
MYCELIUM_DOCKER_HOST_NET=1 ./scripts/deploy.sh local biryani
```

The Docker image bundles `backend/data/llm_cache.seed.json` (pre-warmed real `agy` narrative outputs) and copies it to `/data/llm_cache.json` on first boot so `MYCELIUM_LLM=cached` replays real text with zero network or CLI calls (falling back to `stub` on any cache miss). Set `-e MYCELIUM_LLM=stub` if you want pure deterministic stub text instead.

---

## 3. Local Development Setup (Without Docker)

Prerequisites: **Python 3.12** (`>= 3.11`) and **Node 22**.

```bash
# 1. Create virtualenv and install backend (+ pytest/httpx dev tools)
python3.12 -m venv .venv
.venv/bin/pip install -e 'backend[dev]'

# 2. Build the Vite + React glass-box UI (FastAPI serves ui/dist at /)
(cd ui && npm ci && npm run build)

# 3. Start both example companies with cached model responses
cd backend
MYCELIUM_PUBLIC=1 MYCELIUM_AUTO_STORY=1 MYCELIUM_LLM=cached MYCELIUM_DB=var/demo.db ../.venv/bin/python -m mycelium.api.run
```

At http://127.0.0.1:8765 create a team from your work. Open `?view=classic` to review the receipt and save a simulated draft.
Use `?view=film` to pick a business and `?view=onboard` to preview sample CSV rows.

Optional UI hot-reload server (proxies `/api` to `127.0.0.1:8765`):

```bash
cd ui && npm run dev   # http://127.0.0.1:5173
```

---

## 4. Environment Variables

| Variable | Default (Local / Docker) | Purpose |
| --- | --- | --- |
| `MYCELIUM_SEED` | `biryani` / `biryani` | Company seed to load: `biryani` (*Dum & Co. Biryani*) or `umrah` (*Noor Umrah Tours*). |
| `MYCELIUM_DB` | `backend/var/mycelium.db` / `/data/mycelium.db` | SQLite file path for cells, dials, Hivemind, ledgers, events, and calibration. |
| `MYCELIUM_HOST` | `127.0.0.1` / `0.0.0.0` | Bind address (`127.0.0.1` by default outside Docker). |
| `MYCELIUM_PORT` | `8765` / `8765` | HTTP port; falls back to `PORT` if injected by a cloud host. |
| `MYCELIUM_LLM` | `auto` / `cached` | `auto` (`agy` → Gemini → stub), `agy`, `gemini`, `cached` (disk cache only, seeded from `backend/data/llm_cache.seed.json` in Docker, stub on miss), or `stub` (pure deterministic). |
| `MYCELIUM_LLM_CACHE` | `backend/var/llm_cache.json` / `/data/llm_cache.json` | Path to the SHA-256 JSON disk cache for LLM completions. |
| `MYCELIUM_DRIVER_CACHE` | `backend/data/drivers` / `/app/backend/data/drivers` | Directory holding offline-cached real weather, calendar, and cricket driver series. |
| `MYCELIUM_UI_DIST` | `ui/dist` / `/app/ui/dist` | Built frontend directory served by FastAPI at `/`. |
| `MYCELIUM_AUTO_STORY` | `0` / `1` | When `1`, runs the demo story automatically on boot if the database is empty (also helpful on ephemeral-disk hosts). |
| `MYCELIUM_PUBLIC` | `0` / `0` | When `1`, enables public-demo mode: downgrades any live LLM mode to `cached`, applies rate limits on mutating `/api/*` endpoints (30/60s per client IP; 120s global cooldown on heavy demo actions), and enables `POST /api/demo/reset`. |
| `GEMINI_API_KEY` | *(unset)* | Optional Google AI Studio key for Gemini free tier (`gemini-flash-latest`). Pass via runtime secrets, never bake into images. |
| `MYCELIUM_HIVEMIND` | `sqlite` | Hivemind backend: `sqlite` (default) or `meko` (uses `MEKO_URL` default `http://127.0.0.1:7777`, `MEKO_TOKEN`, and `MEKO_SIDECAR`). |
| `MYCELIUM_MEMORY` | `shared` | Set to `isolated` to reproduce the single-cell ablation arm from `docs/contextcon-evidence.md`. |
| `MYCELIUM_FISSION` | *(unset)* | Set to `1` to enable the v0.2 memory-fission routes (`/api/fission/*`). When unset they return 404, except `/api/fission/status`, which answers `"enabled": false`. |
| `DATA_GOV_IN_KEY` | *(unset)* | Optional `data.gov.in` key for refreshing real Agmarknet mandi prices via `python -m mycelium.drivers.fetch`. Without it, prices remain `ASSUMED`. |

---

## 5. Verification Steps

Run these against a live instance on `http://127.0.0.1:8765`:

```bash
# 1. Health check (expect {"ok": true, "company": "co_dum_pukht_demo", "sim_time": ...})
curl -fsS http://127.0.0.1:8765/api/health

# 2. Docker: the 11-step Biryani story runs by itself on first boot; wait ~20 s, then go to step 3.
#    Without Docker, run it once (~11 s in stub/cached mode):
curl -fsS -X POST http://127.0.0.1:8765/api/demo/story

# 3. Count the decisions the API returns (expect 191 for a fresh Biryani story; add ?status=rejected to see the 11 rejected ones)
curl -fsS "http://127.0.0.1:8765/api/decisions" | python3 -c "import sys,json; print(len(json.load(sys.stdin)))"

# 4. Inspect cross-cell memory reads (expect Ratings Sleuth -> Payout Reconciler, Payout Reconciler -> Council)
curl -fsS http://127.0.0.1:8765/api/memory-reads

# 5. Export the full Markdown audit trace ("Export why") for the first decision
DEC_ID=$(curl -fsS "http://127.0.0.1:8765/api/decisions?limit=1" | python3 -c "import sys,json; print(json.load(sys.stdin)[0]['id'])")
curl -fsS "http://127.0.0.1:8765/api/decisions/${DEC_ID}/why"
```

Run the automated test suite (requires `.venv` with `backend[dev]` installed; pins `MYCELIUM_LLM=stub` automatically):

```bash
cd backend && ../.venv/bin/python -m pytest -q
# (or with virtualenv activated: cd backend && python -m pytest -q)
```

Expected result: **300 passed, 4 skipped** (the 4 live-Meko integration tests skip automatically unless a local Meko server and `MEKO_TOKEN` are present).

---

## 6. Troubleshooting

- **Port 8765 already in use:** Pass a free port: `MYCELIUM_PORT=8766 ./scripts/deploy.sh local biryani` (or `MYCELIUM_PORT=8766` in local dev).
- **`409 Conflict` from `POST /api/demo/story`:** Another story run is currently executing (`story_lock`). Wait ~15 seconds and retry; completed steps are skipped idempotently.
- **Reset to a clean database:**
  - Local dev: stop the server and run `rm -f backend/var/demo.db*`.
  - Docker: `docker rm -f mycelium-biryani && docker volume rm mycelium-data-biryani`, then re-run `./scripts/deploy.sh local biryani`.
- **Root URL `/` returns 404 in local dev:** The frontend has not been built yet. Run `(cd ui && npm ci && npm run build)` and restart `mycelium.api.run`, or check `MYCELIUM_UI_DIST`.
- **Docker build or port binding fails on a host without bridge NAT:** Prefix the script with `MYCELIUM_DOCKER_HOST_NET=1 ./scripts/deploy.sh local biryani`.
- **Slow LLM replies or unexpected fallback:** Check `curl -fsS http://127.0.0.1:8765/api/llm/status`. Outside Docker, `MYCELIUM_LLM=auto` tries local `agy` first (up to 60s timeout) before Gemini and `StubLLM`. Set `MYCELIUM_LLM=stub` for instant deterministic runs or `MYCELIUM_LLM=cached` with a pre-warmed `llm_cache.json`.
- **Dry-run cloud deploy templates:** `./scripts/deploy.sh fly biryani` and `./scripts/deploy.sh render biryani` print ready-to-run commands for `fly.toml` and `render.yaml` with zero network calls. See [docs/deploy.md](../../docs/deploy.md) for hosting trade-offs and the pre-public checklist.
