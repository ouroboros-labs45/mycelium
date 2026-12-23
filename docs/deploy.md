# Deploying Mycelium

> **Status: NOTHING is deployed.**
> Everything in this repo (`Dockerfile`, `scripts/deploy.sh`, `fly.toml`, `render.yaml`) is local-only or an unapplied template. No image has been pushed to any registry and no public URL exists.

## Quick start (local Docker)

Run the full stack (FastAPI backend + built Vite React UI + bundled driver cache) in a local container bound to `127.0.0.1` only:

```bash
# Default: local Docker with the Biryani demo company
./scripts/deploy.sh

# Explicit target and seed company (biryani | umrah)
./scripts/deploy.sh local biryani
./scripts/deploy.sh local umrah
```

Open `http://127.0.0.1:8765` (from a Mac over SSH: `ssh -L 8765:127.0.0.1:8765 bramble`), then trigger the scripted narrative:

```bash
curl -fsS http://127.0.0.1:8765/api/health
curl -fsS -X POST http://127.0.0.1:8765/api/demo/story
```

### Raw Docker commands

```bash
docker build -t mycelium:local .
docker run -d --name mycelium \
  -p 127.0.0.1:8765:8765 \
  -v mycelium-data:/data \
  -e MYCELIUM_SEED=biryani \
  -e MYCELIUM_LLM=stub \
  mycelium:local
```

> **Note for hosts without a Docker bridge NAT chain (e.g. OCI VMs after firewall reload):** set `MYCELIUM_DOCKER_HOST_NET=1 ./scripts/deploy.sh local biryani` (which uses `--network=host` while still pinning `MYCELIUM_HOST=127.0.0.1`).

### Dry-run cloud commands (print only, zero network calls)

```bash
./scripts/deploy.sh fly biryani
./scripts/deploy.sh render biryani
```

### Container environment variables

| Variable | Default in container | Notes |
| --- | --- | --- |
| `MYCELIUM_HOST` | `0.0.0.0` | Defaults to `127.0.0.1` outside Docker; `0.0.0.0` is set only inside the image. |
| `MYCELIUM_PORT` | `8765` | Also falls back to `PORT` if a host injects it. |
| `MYCELIUM_DB` | `/data/mycelium.db` | SQLite path; mount a persistent volume at `/data`. |
| `MYCELIUM_DRIVER_CACHE` | `/app/backend/data/drivers` | Bundled real-driver cache baked into the image. |
| `MYCELIUM_SEED` | `biryani` | `biryani` or `umrah`. |
| `MYCELIUM_LLM` | `stub` | `stub` by default (`agy` CLI is not installed in the container). Set to `gemini` (or `auto`) with `GEMINI_API_KEY` if desired. `cached` replays real agy text from `MYCELIUM_LLM_CACHE` (copy `backend/var/llm_cache.json` onto the volume) and uses the stub on a miss; it never calls a backend. |
| `GEMINI_API_KEY` | *(unset)* | Optional. Inject via host secret store, never in the image or git. |

---

## Hosting options & trade-offs

The Dockerfile is multi-arch (`linux/arm64` and `linux/amd64`), uses `node:22-slim` → `python:3.12-slim`, and runs as a non-root user.

| Option | Cost | Arch | Persistent SQLite | Sleep / Cold start | Pros | Cons / Caveats |
| --- | --- | --- | --- | --- | --- | --- |
| **(a) Oracle VM (this box) + Cloudflare Tunnel or Tailscale Funnel** | $0 | `linux/arm64` (native) | Local disk / Docker volume | Always on (0s cold start) | Free, zero cold starts, huge RAM/CPU headroom, no external host setup. | **Exposes this box to the internet** — needs **Minhaj's explicit OK**, and all tunnel/network/firewall changes belong to **`herd-vm`** (never configure from this repo). |
| **(b) Fly.io (Free / Hobby)** | $5/mo free usage credit (card required); ~$2–4/mo for 1× `shared-cpu-1x` + 1 GB volume ($0.15/GB-mo) | `linux/amd64` (remote builder handles cross-arch from arm64) | Yes — Fly Volumes (`[[mounts]]` at `/data`, up to 5 GB on free plan) | Auto-stop (`auto_stop_machines = "stop"`) wakes in ~1–3s on HTTP hit | Clean `fly.toml` template ready, persistent SQLite volume, fast wake, close regions (`bom` Mumbai, `sin` Singapore). | Requires a card for the $5/mo allowance (without card: 7-day trial, 5m auto-stop); must pass `--ha=false` to stay on 1 machine; exceeding $5/mo bills pay-as-you-go. |
| **(c) Render (Free Web Service)** | $0 (750 free hrs/mo) | `linux/amd64` | **No** on free tier (ephemeral disk wiped on spin-down/redeploy). Persistent disk requires paid `starter` plan ($7/mo + disk). | Spins down after 15m idle → **~1 min cold start** | Zero-cost Blueprint (`render.yaml`), no card required for free web services, simple GitHub deploy. | Ephemeral disk means the DB resets after idle spin-down and the demo story must be re-run. **Mitigation:** add an auto-seed-on-boot env flag (e.g. `MYCELIUM_AUTO_STORY=1` on startup when DB is empty) before using Render free tier for live judging. |
| **(d) Railway / Koyeb** | **Railway:** Free $5/mo credit (0.5 GB RAM, 1 vCPU, 1× 0.5 GB volume, sleeps after idle); Hobby $5/mo always-on.<br>**Koyeb:** Free 1 web service (512 MB RAM, **0.1 vCPU**, 2 GB ephemeral disk, scales to 0 after 1h); paid Eco ~$2.7–5.4/mo. | `linux/amd64` | **Railway:** Yes (0.5 GB volume on free).<br>**Koyeb:** Ephemeral on free tier (volumes on paid). | **Railway:** Sleeps on free (~few sec wake); always-on on Hobby.<br>**Koyeb:** 1–5s cold start after 1h idle. | Railway gives a small persistent volume + Dockerfile auto-detect on free; Koyeb has fast wake and a 1h idle window. | Railway free usage can run out under heavy traffic; Koyeb free tier is heavily CPU-throttled (`0.1 vCPU`) and typically requires card verification / pre-auth hold. |

**Recommendation for a hackathon / judge link (once approved):**
- If Minhaj approves exposing a demo via `herd-vm` (e.g., Cloudflare Tunnel pointing at `127.0.0.1:8765`), option **(a)** is the most reliable (always on, zero cold start, persistent SQLite).
- If the demo must stay completely off this box, **Fly.io** (option **(b)** with `fly.toml` + `--ha=false`) is the cleanest fit because it supports a persistent SQLite volume and fast ~1–3s wake.

---

## Data & secrets

- **SQLite persistence:** All state (cells, autonomy dials, decision ledger, hivemind memories, events, calibration) lives in a single SQLite file at `MYCELIUM_DB=/data/mycelium.db`. Mount a persistent volume at `/data`.
- **LLM cache:** `MYCELIUM_LLM_CACHE=/data/llm_cache.json`, so cached LLM completions survive restarts on the volume.
- **Bundled driver cache:** Real local driver series (`backend/data/drivers/`) are copied into the image and read via `MYCELIUM_DRIVER_CACHE=/app/backend/data/drivers`, so the container works offline without live weather/mandi fetches.
- **No secrets in the image:** `.dockerignore` excludes `.env*`, `*.enc.env`, `.git`, `.venv`, and `*.db`. Never pass secrets via `ARG`/`ENV` in `Dockerfile`, `fly.toml`, or `render.yaml`.
- **Optional Gemini key:** Leave `MYCELIUM_LLM=stub` for a $0, zero-key, deterministic demo. If enabling Gemini free tier, set `GEMINI_API_KEY` through the host's secret store (`fly secrets set`, Render Environment Secrets, or Railway Variables) and set `MYCELIUM_LLM=gemini`.

---

## Before going public checklist

Do not publish a public URL until every item below is checked:

- [ ] **Minhaj's explicit OK** on hosting choice, public URL, and timing (and if using this VM, delegate any Cloudflare Tunnel / Tailscale Funnel setup to `herd-vm`).
- [ ] **Repo stays private** (verify GitHub visibility and never leak credentials or internal docs).
- [ ] **Synthetic data label** is clearly visible in the UI (confirm every company seed / narrative view marks operational data as synthetic while distinguishing real public drivers).
- [ ] **Rate limiting** on mutation endpoints (`/api/tasks`, `/api/demo/story`, `/api/demo/seed-week`, `/api/decisions/*/approve|reject`, `/api/cells/*/dial`) and especially any LLM-backed endpoints if `GEMINI_API_KEY` is enabled.
- [ ] **Demo reset button / clean state plan** so a judge or visitor who mutates dials or approvals can reset the sandbox cleanly (or auto-reset between sessions).
- [ ] **No secrets baked into image** — double-check `docker history` and env vars before pushing or deploying anywhere.

## Public-demo mode (Zyrelyx judge link, added 23 Dec)

- `MYCELIUM_PUBLIC=1`: any live LLM mode is downgraded to `cached` (no model spend); mutating `/api/*` calls are rate limited (30 per 60 s per visitor IP, read from `cf-connecting-ip` / `fly-client-ip` / `x-forwarded-for`); story/reset/seed-week/calibrate share a 120 s global cooldown; `POST /api/demo/reset` wipes the DB and re-runs the story. Code: `backend/mycelium/api/public.py`, tests `backend/tests/test_public_mode.py`.
- `MYCELIUM_AUTO_STORY=1`: an empty DB runs the demo story on boot (about 15 s with the cache).
- The image ships `backend/data/llm_cache.seed.json` (350 real agy outputs) and copies it to `MYCELIUM_LLM_CACHE` on first boot.
- Ready targets: `scripts/deploy.sh public` (docker compose, both companies, localhost ports), `scripts/deploy.sh tunnel` (prints Cloudflare Tunnel steps for the Oracle VM), `scripts/deploy.sh fly` (prints flyctl steps; `fly.toml` is set to public mode with `min_machines_running = 1`).
- Not verified in Docker on this VM: my user can't reach the Docker socket. The same boot was smoke-tested natively (public + auto story: 100 decisions in 16 s, second story call → 429, agy downgraded to cached).

## Running the judge link on the Oracle VM (native, no Docker; set up 24 Dec)

The VM also runs bramble, so the demo runs as capped systemd **user** units and dies before bramble feels it.
The URL is never written into git: it lives in `out/public-url.txt` (gitignored), and only the PM gets it.

Start (from `backend/`):
```bash
mkdir -p var/public
systemd-run --user --unit=mycelium-public-biryani -p MemoryMax=1G -p MemorySwapMax=0 -p CPUQuota=100% \
  --working-directory="$PWD" -E MYCELIUM_PUBLIC=1 -E MYCELIUM_AUTO_STORY=1 -E MYCELIUM_LLM=cached \
  -E MYCELIUM_SEED=biryani -E MYCELIUM_DB="$PWD/var/public/biryani.db" \
  -E MYCELIUM_LLM_CACHE="$PWD/var/public/llm_cache.json" -E MYCELIUM_HOST=127.0.0.1 -E MYCELIUM_PORT=8780 \
  "$PWD/../.venv/bin/python" -m mycelium.api.run
systemd-run --user --unit=mycelium-tunnel -p MemoryMax=256M -p CPUQuota=50% \
  ~/.local/bin/cloudflared tunnel --no-autoupdate --url http://127.0.0.1:8780
journalctl --user -u mycelium-tunnel | grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' | tail -1
```
A new quick-tunnel name can take **2–5 minutes** to resolve in DNS (NXDOMAIN until then). That's normal, so wait before restarting.
`cloudflared` is the official arm64 release binary in `~/.local/bin` (no root).

Stop (one line):
```bash
systemctl --user stop mycelium-tunnel mycelium-public-biryani
```
Stopping only the tunnel takes the public URL down; the app stays on 127.0.0.1:8780.

Status / health: `systemctl --user status mycelium-public-biryani mycelium-tunnel`, `curl -s 127.0.0.1:8780/api/health`.

What is reachable: the glass-box UI and the demo API. In public mode `/docs`, `/redoc` and `/openapi.json` are off. Mutating calls (approve/reject/dial/tasks/demo) are rate-limited per visitor IP. Story, reset, seed-week and calibrate share a 120 s cooldown. The LLM mode is forced to `cached` (`/api/llm/status` shows `"mode":"cached","backends":[]`). There are no keys anywhere in the process environment.

Swap to a real domain later (named tunnel, stable URL):
1. Minhaj buys the domain and adds it to a Cloudflare account. Zero Trust → Networks → Tunnels → Create → copy the token into sops as `CLOUDFLARE_TUNNEL_TOKEN`.
2. Add a public hostname in the dashboard: `mycelium.<domain>` → `http://127.0.0.1:8780`.
3. `systemctl --user stop mycelium-tunnel` then
   `systemd-run --user --unit=mycelium-tunnel -p MemoryMax=256M -p CPUQuota=50% ~/.local/bin/cloudflared tunnel --no-autoupdate run --token "$CLOUDFLARE_TUNNEL_TOKEN"`
   (the token comes from direnv/sops, never from the command history or git).
4. Update the link in the Devpost and README drafts. The old trycloudflare URL dies on its own.

Umrah (second company): the same pair of units with `MYCELIUM_SEED=umrah`, port 8781, DB `var/public/umrah.db`, and a second tunnel unit `mycelium-tunnel-umrah`.
