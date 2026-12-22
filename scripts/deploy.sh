#!/usr/bin/env bash
# Build and run Mycelium locally in Docker, or print (never execute) Fly.io / Render deploy commands.
# Usage: scripts/deploy.sh [local|fly|render] [biryani|umrah]

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

usage() {
  cat <<'EOF'
Usage: scripts/deploy.sh [local|fly|render] [biryani|umrah]

Modes:
  local   (default) Build the Docker image and run it on 127.0.0.1:8765 with a named volume.
  fly     Dry run only: print the exact flyctl commands using fly.toml and exit (no network calls).
  render  Dry run only: print the Render Blueprint steps using render.yaml and exit (no network calls).

Seeds:
  biryani (default) Dum & Co. Biryani synthetic demo company
  umrah             Umrah travel synthetic demo company

Optional env vars (local mode):
  MYCELIUM_PORT     Host port to bind on 127.0.0.1 (default: 8765)
  MYCELIUM_LLM      LLM backend mode inside container (default: stub)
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
    LLM_MODE="${MYCELIUM_LLM:-stub}"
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
    echo "Run the demo story:  curl -X POST http://127.0.0.1:${PORT}/api/demo/story"
    echo "View logs:           ${DOCKER[*]} logs -f ${CONTAINER}"
    echo "Stop & remove:       ${DOCKER[*]} rm -f ${CONTAINER}"
    echo "Delete volume data:  ${DOCKER[*]} volume rm ${VOLUME}"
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
fly secrets set MYCELIUM_SEED=${SEED} MYCELIUM_LLM=stub
# Optional (to enable Gemini free tier instead of stub):
# fly secrets set MYCELIUM_LLM=gemini GEMINI_API_KEY="<your-key>"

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
    echo "error: unknown target '$TARGET' (expected 'local', 'fly', or 'render')" >&2
    usage >&2
    exit 1
    ;;
esac
