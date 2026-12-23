#!/usr/bin/env bash
# Re-record the backup demo videos (out/demo-3min.mp4, out/demo-5min.mp4) against fresh throwaway backends.
# Ports 8767 (biryani) / 8768 (umrah); the live demos on 8765/8766 are untouched. One recording at a time.
# Usage: scripts/record-demos.sh [--no-captions] [3min] [5min]   (--no-captions: no burned-in caption)
set -euo pipefail
FLAGS=(); CUTS=()
for a in "$@"; do case "$a" in --no-captions) FLAGS+=("$a");; *) CUTS+=("$a");; esac; done
[ ${#CUTS[@]} -gt 0 ] || CUTS=(3min 5min)
cd "$(dirname "$0")/.."
(cd ui && npm run build >/dev/null)
start() {  # seed port db
  rm -f "backend/var/$3"*
  ( cd backend && exec env MYCELIUM_LLM=cached MYCELIUM_SEED="$1" MYCELIUM_PORT="$2" MYCELIUM_DB="var/$3" \
      ../.venv/bin/python -m mycelium.api.run ) >/dev/null 2>&1 &
  echo $! > "backend/var/$3.pid"
  for _ in $(seq 40); do curl -sf "127.0.0.1:$2/api/health" >/dev/null && return; sleep 0.5; done; echo "backend $1 did not start" >&2; exit 1
}
stop() { kill "$(cat "backend/var/$1.pid")" 2>/dev/null || true; sleep 1; rm -f "backend/var/$1"*; }
for cut in "${CUTS[@]}"; do
  start biryani 8767 rec.db; start umrah 8768 rec-umrah.db
  (cd ui && node scripts/record-demo.mjs "$cut" ${FLAGS[@]+"${FLAGS[@]}"})
  stop rec.db; stop rec-umrah.db
done
ls -la out/demo-*.mp4
