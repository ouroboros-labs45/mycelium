#!/usr/bin/env bash
# QA: blackdetect + freezedetect (>5.5s, except hero hold 3.5-13.0) + frame count (72s*24=1728). -> master/check.log
M="$(cd "$(dirname "$0")" && pwd)"; REPO="$(cd "$M/../../../.." && pwd)"
FF=/home/herd/work/projects/two-voices/film/remotion/node_modules/@remotion/compositor-linux-arm64-gnu/ffmpeg
F="${1:-$REPO/out/mycelium-film-72s.mp4}"; L="$M/check.log"; : > "$L"
{
echo "== check $(date -Is) $F"
n=$(nice -n 19 "$FF" -i "$F" -map 0:v -c copy -f null - 2>&1 | grep -o 'frame= *[0-9]*' | tail -1 | grep -o '[0-9]*$')
echo "frames: $n expected 1728 -> $([ "$n" = 1728 ] && echo PASS || echo FAIL)"
echo "-- blackdetect"; nice -n 19 "$FF" -i "$F" -vf blackdetect=d=0.5:pix_th=0.05 -an -f null - 2>&1 | grep black_start || echo none
echo "-- freezedetect (d=5.5)"
nice -n 19 "$FF" -i "$F" -vf freezedetect=n=-60dB:d=5.5 -an -f null - 2>&1 | grep -E 'freeze_(start|end|duration)' | tee "$M/.freeze.tmp"
awk -F': ' '/freeze_start/{s=$2} /freeze_end/{ if (!(s>=3.4 && $2<=13.1)) {print "FREEZE FAIL outside hero hold: " s " - " $2; bad=1} } END{ if(!bad) print "freeze: PASS (none outside hero hold)"}' "$M/.freeze.tmp"
rm -f "$M/.freeze.tmp"
} >> "$L" 2>&1
cat "$L"
