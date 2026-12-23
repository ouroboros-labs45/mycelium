#!/usr/bin/env bash
# Build and run Mycelium locally in Docker, or print (never execute) Fly.io / Render deploy commands.
# Usage: scripts/deploy.sh [local|fly|render] [biryani|umrah]

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

usage() {
  cat <<'EOF'
Usage: scripts/deploy.sh [local|public|tunnel|fly|render] [biryani|umrah]

Modes:
  local   (default) Build the Docker image and run it on 127.0.0.1:8765 with a named volume.
  public  Both demo companies in public-demo mode via docker compose (biryani 127.0.0.1:8765, umrah :8766).
  tunnel  Dry run only: print the Cloudflare Tunnel steps for the Oracle VM (herd-vm runs them, with Minhaj's OK).
  fly    Dry run only: print the exact flyctl commands using fly.toml and exit (no network calls).
  render  Dry run only: print the Render Blueprint steps using render.yaml and exit (no network calls).

Seeds:
  biryani (default) Dum & Co. Biryani synthetic demo company
  umrah             Umrah travel synthetic demo company

Optional env vars (local mode):
  MYCELIUM_PORT     Host port to bind on 127.0.0.1 (default: 8765)
  MYCELIUM_LLM      LLM backend mode inside container (default: cached = shipped real-LLM cache, no key)
  MYCELIUM_PUBLIC   1 = rate limits + POST /api/demo/reset (default: 0 locally)
  GEMINI_API_KEY    Passed through to the container if set (never printed)
EOF
}

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  usage
  exit 0
fi

TARGET="${1:-local}"
SEED="${2:-biryani}"

case "$SEED" in
  biryani|umrah) ;;
  *)
    echo "error: unknown seed '$SEED' (expected 'biryani' or 'umrah')" >&2
    usage >&2
    exit 1
    ;;
esac

case "$TARGET" in
  local)
    if docker info >/dev/null 2>&1; then
      DOCKER=(docker)
    elif sudo -n docker info >/dev/null 2>&1; then
      DOCKER=(sudo docker)
    else
      echo "error: cannot talk to the Docker daemon (check docker service / group permissions)" >&2
      exit 1
    fi

    PORT="${MYCELIUM_PORT:-8765}"
    LLM_MODE="${MYCELIUM_LLM:-cached}"
    IMAGE="mycelium:local"
    CONTAINER="mycelium-${SEED}"
    VOLUME="mycelium-data-${SEED}"

    echo "==> Building ${IMAGE} from ${ROOT} ..."
    BUILD_ARGS=(build -t "${IMAGE}")
    if [[ "${MYCELIUM_DOCKER_HOST_NET:-0}" == "1" ]]; then
      BUILD_ARGS+=(--network=host)
    fi
    "${DOCKER[@]}" "${BUILD_ARGS[@]}" "${ROOT}"

    echo "==> Starting ${CONTAINER} on http://127.0.0.1:${PORT} (seed=${SEED}, llm=${LLM_MODE}, volume=${VOLUME}) ..."
    "${DOCKER[@]}" rm -f "${CONTAINER}" >/dev/null 2>&1 || true

    RUN_ARGS=(
      run -d
      --name "${CONTAINER}"
      --restart unless-stopped
      -v "${VOLUME}:/data"
      -e "MYCELIUM_SEED=${SEED}"
      -e "MYCELIUM_LLM=${LLM_MODE}"
      -e "MYCELIUM_AUTO_STORY=${MYCELIUM_AUTO_STORY:-1}"
      -e "MYCELIUM_PUBLIC=${MYCELIUM_PUBLIC:-0}"
    )
    if [[ "${MYCELIUM_DOCKER_HOST_NET:-0}" == "1" ]]; then
      RUN_ARGS+=(--network=host -e "MYCELIUM_HOST=127.0.0.1" -e "MYCELIUM_PORT=${PORT}")
    else
      RUN_ARGS+=(-p "127.0.0.1:${PORT}:8765")
    fi
    if [[ -n "${GEMINI_API_KEY:-}" ]]; then
      RUN_ARGS+=(-e "GEMINI_API_KEY")
    fi

    "${DOCKER[@]}" "${RUN_ARGS[@]}" "${IMAGE}" >/dev/null

    echo "==> Waiting for /api/health ..."
    for _ in $(seq 1 20); do
      if curl -fsS "http://127.0.0.1:${PORT}/api/health" >/dev/null 2>&1; then
        break
      fi
      sleep 0.5
    done

    curl -fsS "http://127.0.0.1:${PORT}/api/health"
    echo ""
    echo ""
    echo "Mycelium is running locally (localhost only): http://127.0.0.1:${PORT}"
    echo "The demo story runs by itself on first boot (~30 s). Check: curl http://127.0.0.1:${PORT}/api/decisions?limit=3"
    echo "View logs:           ${DOCKER[*]} logs -f ${CONTAINER}"
    echo "Stop & remove:       ${DOCKER[*]} rm -f ${CONTAINER}"
    echo "Delete volume data:  ${DOCKER[*]} volume rm ${VOLUME}"
    ;;

  public)
    if docker info >/dev/null 2>&1; then DC=(docker compose); else DC=(sudo docker compose); fi
    "${DC[@]}" -f "${ROOT}/docker-compose.yml" up -d --build
    for p in 8765 8766; do
      for _ in $(seq 1 60); do curl -fsS "http://127.0.0.1:${p}/api/health" >/dev/null 2>&1 && break; sleep 1; done
      echo "127.0.0.1:${p} -> $(curl -fsS "http://127.0.0.1:${p}/api/health" || echo DOWN)"
    done
    echo "Both companies are up on localhost only. To publish them, see: scripts/deploy.sh tunnel"
    ;;

  tunnel)
    cat <<'EOF'
# DRY RUN ONLY. This repo never runs these: exposing the VM is herd-vm's job and needs Minhaj's OK.
# First: scripts/deploy.sh public   (biryani on 127.0.0.1:8765, umrah on 127.0.0.1:8766)
#
# Option A1, named tunnel (stable hostname; needs a Cloudflare account and a domain on Cloudflare):
#   1. Dashboard -> Zero Trust -> Networks -> Tunnels -> Create tunnel (cloudflared) -> copy the token.
#   2. Keep the token in sops as CLOUDFLARE_TUNNEL_TOKEN (never in git); direnv loads it.
#   3. Public hostnames: mycelium.<domain> -> http://mycelium-biryani:8765
#                        umrah.<domain>    -> http://mycelium-umrah:8765
#   4. docker compose --profile tunnel up -d     # starts the cloudflared service in docker-compose.yml
#
# Option A2, quick tunnel (no account; random *.trycloudflare.com URL that changes on every restart):
#   docker run -d --name cf-biryani --network host cloudflare/cloudflared:latest \
#     tunnel --no-autoupdate --url http://127.0.0.1:8765
#   docker logs cf-biryani 2>&1 | grep trycloudflare.com
#
# Verify from outside:  curl -fsS https://<hostname>/api/health
# Take it down:          docker compose --profile tunnel stop cloudflared   (or: docker rm -f cf-biryani)
EOF
    ;;

  fly)
    cat <<EOF
# DRY RUN ONLY — no network calls made, nothing deployed.
# Prerequisites: install flyctl (https://fly.io/docs/flyctl/install/) and get Minhaj's OK before going public.
# Review fly.toml first (set a unique \`app\` name and confirm \`primary_region\`).

# 1. Authenticate with Fly.io
fly auth login

# 2. Initialize the app from fly.toml without deploying yet
fly launch --no-deploy --copy-config --config fly.toml

# 3. Create the persistent volume for SQLite (/data/mycelium.db)
fly volumes create mycelium_data --size 1 --region bom

# 4. Set runtime config / secrets via Fly's secret store (never bake keys into the image)
# fly.toml already sets MYCELIUM_LLM=cached, MYCELIUM_AUTO_STORY=1, MYCELIUM_PUBLIC=1 (no keys needed).
fly secrets set MYCELIUM_SEED=${SEED}
# Second company: copy fly.toml to fly.umrah.toml, change the app name, set MYCELIUM_SEED=umrah,
# then: fly deploy --config fly.umrah.toml --ha=false

# 5. Deploy a single machine (--ha=false keeps it to 1 machine + 1 volume for free/hobby allowance)
fly deploy --config fly.toml --ha=false

# 6. Verify health and optionally run the scripted story
# curl -fsS "https://<your-app>.fly.dev/api/health"
# curl -fsS -X POST "https://<your-app>.fly.dev/api/demo/story"
EOF
    ;;

  render)
    cat <<EOF
# DRY RUN ONLY — no network calls made, nothing deployed.
# Prerequisites: get Minhaj's OK before connecting a private repo or going public.
# Render free web services spin down after 15m idle (~1 min cold start) and have an ephemeral disk
# (SQLite resets on restart/spin-down; re-run POST /api/demo/story or upgrade to a paid plan + disk).

# Option A: Render Dashboard (Blueprint from render.yaml)
# 1. Open https://dashboard.render.com/blueprints -> "New Blueprint Instance"
# 2. Select this repository (keep it private) and choose render.yaml
# 3. In the service Environment tab, set:
#      MYCELIUM_SEED=${SEED}
#      MYCELIUM_LLM=stub
#    Optional (for Gemini free tier, stored as a Render secret — never in render.yaml):
#      MYCELIUM_LLM=gemini
#      GEMINI_API_KEY=<your-key>
# 4. Apply the Blueprint and verify:
#      curl -fsS "https://<your-service>.onrender.com/api/health"
#      curl -fsS -X POST "https://<your-service>.onrender.com/api/demo/story"

# Option B: Render CLI (if installed)
render login
render blueprints launch --file render.yaml
EOF
    ;;

  *)
    echo "error: unknown target '$TARGET' (expected 'local', 'public', 'tunnel', 'fly', or 'render')" >&2
    usage >&2
    exit 1
    ;;
esac
