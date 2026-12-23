#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

find_ffmpeg() {
  if [[ -n "${FFMPEG:-}" && -x "${FFMPEG}" ]]; then
    echo "${FFMPEG}"
    return 0
  fi
  if command -v ffmpeg >/dev/null 2>&1; then
    command -v ffmpeg
    return 0
  fi
  local candidates=(
    "${DIR}/../video/node_modules/@remotion/compositor-linux-arm64-gnu/ffmpeg"
    "${DIR}/../video/node_modules/@remotion/compositor-linux-x64-gnu/ffmpeg"
    "/home/herd/work/projects/two-voices/film/remotion/node_modules/@remotion/compositor-linux-arm64-gnu/ffmpeg"
  )
  local c
  for c in "${candidates[@]}"; do
    if [[ -x "$c" ]]; then
      echo "$c"
      return 0
    fi
  done
  echo "error: ffmpeg not found (set FFMPEG=/path/to/ffmpeg)" >&2
  return 1
}

FFMPEG_BIN="$(find_ffmpeg)"

fetch_file() {
  local rel="$1"
  local url="$2"
  local dest="${DIR}/${rel}"

  if [[ -s "${dest}" ]]; then
    return 0
  fi

  mkdir -p "$(dirname "${dest}")"
  local tmpdir
  tmpdir="$(mktemp -d "${DIR}/.fetch-tmp.XXXXXX")"
  local tmpfile="${tmpdir}/download"

  if ! curl -fsSL "${url}" -o "${tmpfile}"; then
    rm -rf "${tmpdir}"
    echo "error: failed to download ${url}" >&2
    return 1
  fi

  if [[ ! -s "${tmpfile}" ]]; then
    rm -rf "${tmpdir}"
    echo "error: empty download for ${rel} from ${url}" >&2
    return 1
  fi

  chmod 0644 "${tmpfile}"
  mv "${tmpfile}" "${dest}"
  rm -rf "${tmpdir}"
}

build_preview() {
  local src_rel="$1"
  local out_rel="$2"
  local start_sec="$3"
  local src="${DIR}/${src_rel}"
  local out="${DIR}/${out_rel}"

  if [[ -s "${out}" ]]; then
    return 0
  fi

  if [[ ! -s "${src}" ]]; then
    echo "error: missing source audio ${src_rel}" >&2
    return 1
  fi

  mkdir -p "$(dirname "${out}")"
  local tmpdir
  tmpdir="$(mktemp -d "${DIR}/.preview-tmp.XXXXXX")"
  local tmpfile="${tmpdir}/preview.mp3"

  if ! "${FFMPEG_BIN}" -v error -y -ss "${start_sec}" -t 30 -i "${src}" -c:a copy "${tmpfile}"; then
    rm -rf "${tmpdir}"
    echo "error: ffmpeg failed building ${out_rel}" >&2
    return 1
  fi

  if [[ ! -s "${tmpfile}" ]]; then
    rm -rf "${tmpdir}"
    echo "error: empty preview ${out_rel}" >&2
    return 1
  fi

  chmod 0644 "${tmpfile}"
  mv "${tmpfile}" "${out}"
  rm -rf "${tmpdir}"
}

# --- Music: 30 s Hype Film ---
fetch_file "music-hype/music-hype-01-deep-urban.mp3"            "https://assets.mixkit.co/music/623/623.mp3"
fetch_file "music-hype/music-hype-02-hazy-after-hours.mp3"      "https://assets.mixkit.co/music/132/132.mp3"
fetch_file "music-hype/music-hype-03-golden-storm.mp3"          "https://assets.mixkit.co/music/470/470.mp3"

# --- Music: 60-90 s Product Film ---
fetch_file "music-product/music-product-01-drawing-the-sky.mp3" "https://assets.mixkit.co/music/606/606.mp3"
fetch_file "music-product/music-product-02-driving-ambition.mp3" "https://assets.mixkit.co/music/32/32.mp3"
fetch_file "music-product/music-product-03-moon-walk.mp3"       "https://assets.mixkit.co/music/609/609.mp3"

# --- Music: Demo Cut (< 5 min bed) ---
fetch_file "music-demo/music-demo-01-vastness.mp3"              "https://assets.mixkit.co/music/184/184.mp3"
fetch_file "music-demo/music-demo-02-opalescent.mp3"            "https://assets.mixkit.co/music/593/593.mp3"
fetch_file "music-demo/music-demo-03-lo-fi-04.mp3"              "https://assets.mixkit.co/music/766/766.mp3"

# --- Foley: Real Recordings ---
fetch_file "foley/foley-keyboard-01-short-hard-typing.wav"      "https://assets.mixkit.co/active_storage/sfx/2538/2538.wav"
fetch_file "foley/foley-keyboard-02-long-desktop-typing.wav"    "https://assets.mixkit.co/active_storage/sfx/1386/1386.wav"
fetch_file "foley/foley-keyboard-03-long-quick-typing.mp3"      "https://bigsoundbank.com/UPLOAD/mp3/1734.mp3"

fetch_file "foley/foley-click-01-mouse-single.mp3"              "https://bigsoundbank.com/UPLOAD/mp3/1742.mp3"
fetch_file "foley/foley-click-02-trackpad-single.mp3"           "https://bigsoundbank.com/UPLOAD/mp3/1738.mp3"
fetch_file "foley/foley-click-03-mouse-double.wav"              "https://assets.mixkit.co/active_storage/sfx/275/275.wav"

fetch_file "foley/foley-whoosh-01-short-swish.mp3"              "https://bigsoundbank.com/UPLOAD/mp3/0128.mp3"
fetch_file "foley/foley-whoosh-02-medium-short-wind.wav"        "https://assets.mixkit.co/active_storage/sfx/1461/1461.wav"
fetch_file "foley/foley-whoosh-03-medium-air.wav"               "https://assets.mixkit.co/active_storage/sfx/1489/1489.wav"
fetch_file "foley/foley-whoosh-04-long-windy.wav"               "https://assets.mixkit.co/active_storage/sfx/1474/1474.wav"

fetch_file "foley/foley-impact-01-deep-epic-hit.wav"            "https://assets.mixkit.co/active_storage/sfx/2908/2908.wav"
fetch_file "foley/foley-impact-02-whoosh-deep-hit.mp3"          "https://assets.mixkit.co/active_storage/sfx/1143/1143.mp3"

fetch_file "foley/foley-riser-01-trailer-swell.wav"             "https://assets.mixkit.co/active_storage/sfx/790/790.wav"

fetch_file "foley/foley-paper-01-slide.wav"                     "https://assets.mixkit.co/active_storage/sfx/1530/1530.wav"
fetch_file "foley/foley-paper-02-page-flip.wav"                 "https://assets.mixkit.co/active_storage/sfx/1104/1104.wav"
fetch_file "foley/foley-paper-03-turned-page.mp3"               "https://bigsoundbank.com/UPLOAD/mp3/0164.mp3"

fetch_file "foley/foley-ui-tick-01-typewriter-soft.wav"         "https://assets.mixkit.co/active_storage/sfx/1125/1125.wav"
fetch_file "foley/foley-ui-tick-02-wood-tap.mp3"                "https://bigsoundbank.com/UPLOAD/mp3/1588.mp3"
fetch_file "foley/foley-ui-tick-03-switch-tap.wav"              "https://assets.mixkit.co/active_storage/sfx/2585/2585.wav"

# --- Shortlist: 30 s Previews ---
build_preview "music-hype/music-hype-01-deep-urban.mp3"          "shortlist/hype-01-deep-urban-30s.mp3"          0
build_preview "music-hype/music-hype-02-hazy-after-hours.mp3"    "shortlist/hype-02-hazy-after-hours-30s.mp3"    0
build_preview "music-hype/music-hype-03-golden-storm.mp3"        "shortlist/hype-03-golden-storm-30s.mp3"        30
build_preview "music-product/music-product-01-drawing-the-sky.mp3"  "shortlist/product-01-drawing-the-sky-30s.mp3"  48
build_preview "music-product/music-product-02-driving-ambition.mp3" "shortlist/product-02-driving-ambition-30s.mp3" 22
build_preview "music-product/music-product-03-moon-walk.mp3"     "shortlist/product-03-moon-walk-30s.mp3"        54
build_preview "music-demo/music-demo-01-vastness.mp3"            "shortlist/demo-01-vastness-30s.mp3"            30
build_preview "music-demo/music-demo-02-opalescent.mp3"          "shortlist/demo-02-opalescent-30s.mp3"          52
build_preview "music-demo/music-demo-03-lo-fi-04.mp3"            "shortlist/demo-03-lo-fi-04-30s.mp3"            30
