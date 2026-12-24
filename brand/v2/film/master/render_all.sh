#!/usr/bin/env bash
# Full 1080p/24fps master. Run: nohup setsid bash master/render_all.sh > master/render.log 2>&1 &
set -uo pipefail
M="$(cd "$(dirname "$0")" && pwd)"; FILM="$(dirname "$M")"; cd "$FILM"
FF=/home/herd/work/projects/two-voices/film/remotion/node_modules/@remotion/compositor-linux-arm64-gnu/ffmpeg
log(){ echo "[$(date +%T)] $*"; }
disk(){ local g; g=$(df --output=avail -BG / | tail -1 | tr -dc 0-9); log "disk $1: ${g}G"; [ "$g" -ge 25 ] || { log "ABORT: <25G free at $1"; exit 3; }; }
step(){ log ">>> $1"; shift; "$@" || { log "FAILED: $*"; exit 1; }; }
mkdir -p .tmp master
disk start
disk hero;     step "hero (hero.html, 9.5s)" nice -n 19 node render_hero.mjs
disk partA;    step "shot 01"        nice -n 19 node master/render_film.mjs 0 3.5 .tmp/partA.mp4
disk partC;    step "shots 03-14"    nice -n 19 node master/render_film.mjs 13 63.5 .tmp/partC.mp4
disk endcard;  step "endcard 15-16"  nice -n 19 node master/render_film.mjs 63.5 72 master/endcard.mp4 --endcard
printf "file '%s'\nfile '%s'\nfile '%s'\n" "$FILM/.tmp/partA.mp4" "$FILM/hero.mp4" "$FILM/.tmp/partC.mp4" > .tmp/concat.txt
step "concat picture" nice -n 19 "$FF" -y -v error -f concat -safe 0 -i .tmp/concat.txt -c copy -an -movflags +faststart master/picture.mp4
rm -f .tmp/partA.mp4 .tmp/partC.mp4 .tmp/concat.txt
disk audio;    step "audio split" nice -n 19 python3 master/make_audio.py
step "mix" nice -n 19 bash master/mix.sh
step "check" bash master/check_frames.sh
log "ALL DONE"
