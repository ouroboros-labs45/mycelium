#!/usr/bin/env bash
# concat picture + endcard, mix music+fx to -14 LUFS, write out/mycelium-film-72s.mp4
set -euo pipefail
M="$(cd "$(dirname "$0")" && pwd)"; REPO="$(cd "$M/../../../.." && pwd)"
FF=/home/herd/work/projects/two-voices/film/remotion/node_modules/@remotion/compositor-linux-arm64-gnu/ffmpeg
mkdir -p "$REPO/out"
printf "file '%s'\nfile '%s'\n" "$M/picture.mp4" "$M/endcard.mp4" > "$M/.concat.txt"
nice -n 19 "$FF" -y -v error -f concat -safe 0 -i "$M/.concat.txt" -i "$M/music.wav" -i "$M/fx.wav" \
  -filter_complex "[1:a][2:a]amix=inputs=2:duration=longest:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[a]" \
  -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 256k -ar 48000 -t 72 -movflags +faststart \
  "$REPO/out/mycelium-film-72s.mp4" -threads 2
rm -f "$M/.concat.txt"; echo "mix done -> out/mycelium-film-72s.mp4"
