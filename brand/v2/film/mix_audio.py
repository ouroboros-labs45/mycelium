"""Assemble the 84.0 s rough timed animatic audio track strictly from real licensed recordings
in brand/audio/ plus real digital silence. Zero synthesized or generated audio.

Follows all lead & co-director audio rules:
  - 0:00.0–0:03.8: TRUE SILENCE ("It was only ₹29.80.")
  - 0:03.8–0:15.0: Receipts-city pull-back — licensed paper slide + 14 soft clicks synced to circles
  - 0:15.0–0:40.0: Three Clocks (each with one locked licensed sound that never changes):
      * Clock I  (Minute, left):   foley-ui-tick-03-switch-tap.wav
      * Clock II (Week, center):   foley-paper-01-slide.wav
      * Clock III (Season, right): foley-ui-tick-01-typewriter-soft.wav
  - 0:40.0–0:41.6: TRUE SILENCE (1.6 s silence starting on the last cut before the thumb lands)
  - 0:41.60:       Real trackpad tap (foley-click-02-trackpad-single.mp3, CC0 1.0)
  - 0:41.8–0:49.5: TRUE SILENCE (no licensed shutter rolling-down sound in brand/audio/foley/,
                   so silence holds cleanly through shutter roll-down, outbox dispatch, and findings)
  - 0:49.5–1:21.5: Deep Urban (Eugenio Mininni, Mixkit Free) ENTERS UNDER THE SPLIT (track 0:00.0),
                   layers woodblock at 0:57.0, hits main drop at 1:04.5, fades to silence by 1:21.5.
  - 1:21.5–1:24.0: TRUE SILENCE on Logo B hold.
"""
from __future__ import annotations
import array
import subprocess
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
FFMPEG = "/home/herd/work/projects/two-voices/film/remotion/node_modules/@remotion/compositor-linux-arm64-gnu/ffmpeg"

MUSIC  = REPO / "brand/audio/music-hype/music-hype-01-deep-urban.mp3"
SWITCH = REPO / "brand/audio/foley/foley-ui-tick-03-switch-tap.wav"
PAPER  = REPO / "brand/audio/foley/foley-paper-01-slide.wav"
TICK   = REPO / "brand/audio/foley/foley-ui-tick-01-typewriter-soft.wav"
TAP    = REPO / "brand/audio/foley/foley-click-02-trackpad-single.mp3"
OUT    = HERE / ".animatic-mix.wav"

SR, CH, DUR = 48000, 2, 84.0
TOTAL_FRAMES = int(DUR * SR)


def decode(path: Path, start_s: float = 0.0, dur_s: float | None = None) -> array.array:
    cmd = [FFMPEG, "-v", "error", "-threads", "2"]
    if start_s > 0:
        cmd += ["-ss", f"{start_s:.3f}"]
    cmd += ["-i", str(path)]
    if dur_s is not None:
        cmd += ["-t", f"{dur_s:.3f}"]
    cmd += ["-ac", str(CH), "-ar", str(SR), "-f", "wav", "-"]
    raw = subprocess.check_output(cmd)
    idx = raw.find(b"data")
    pcm = raw[idx + 8:]
    pcm = pcm[: (len(pcm) // 4) * 4]
    a = array.array("h")
    a.frombytes(pcm)
    return a


def mix_clip(buf: list[float], src: array.array, dest_s: float, gain: float = 1.0,
             fi_s: float = 0.006, fo_s: float = 0.015) -> None:
    d0 = int(dest_s * SR)
    n = len(src) // CH
    fi, fo = max(1, int(fi_s * SR)), max(1, int(fo_s * SR))
    for f in range(n):
        di = d0 + f
        if 0 <= di < TOTAL_FRAMES:
            env = gain
            if f < fi:
                env *= f / fi
            if n - 1 - f < fo:
                env *= (n - 1 - f) / fo
            buf[di * 2] += src[f * 2] * env
            buf[di * 2 + 1] += src[f * 2 + 1] * env


def main() -> None:
    for p in (MUSIC, SWITCH, PAPER, TICK, TAP):
        if not p.is_file():
            raise FileNotFoundError(f"Missing licensed audio: {p}")

    buf = [0.0] * (TOTAL_FRAMES * CH)
    sw = decode(SWITCH, 0.0, 0.35)
    pp = decode(PAPER, 0.0, 0.70)
    tk = decode(TICK, 0.0, 0.16)
    tp = decode(TAP, 0.0, 0.45)

    # Act I (3.8-15.0 s): receipts-city pull-back + 14 soft clicks synced to hand-drawn circles
    mix_clip(buf, pp, 3.95, gain=0.40)
    for i in range(14):
        mix_clip(buf, tk, 3.8 + 2.45 + i * 0.25, gain=0.42 if i % 2 == 0 else 0.30)

    # Act II (15.0-40.0 s): Three Clocks — one locked licensed sound per clock!
    # 0-9 s intro (3 s each)
    mix_clip(buf, sw, 15.05, gain=0.55)  # Tonight (Minute)
    mix_clip(buf, pp, 18.05, gain=0.48)  # This week (Week)
    mix_clip(buf, tk, 21.05, gain=0.55)  # This season (Season)
    mix_clip(buf, tk, 22.10, gain=0.38)

    # 9-19 s shrinking cross-cuts (24.0-34.0 s), exact same order & locked sound
    cuts = [
        (24.0, sw, 0.58), (26.0, pp, 0.48), (27.8, tk, 0.58),
        (29.4, sw, 0.62), (30.6, pp, 0.50), (31.6, tk, 0.62),
        (32.4, sw, 0.66), (33.0, pp, 0.52), (33.5, tk, 0.68),
    ]
    for ts, clip, g in cuts:
        mix_clip(buf, clip, ts + 0.02, gain=g)

    # 19-25 s alignment (34.0-40.0 s): all three sounds lock once in unison at alignment
    mix_clip(buf, sw, 34.05, gain=0.45)
    mix_clip(buf, pp, 34.10, gain=0.35)
    mix_clip(buf, tk, 37.20, gain=0.45)

    # 40.0-41.6 s: TRUE SILENCE (1.6 s before thumb lands)
    # 41.60 s: Isolated real trackpad tap (CC0 1.0)
    mix_clip(buf, tp, 41.58, gain=1.05, fi_s=0.002, fo_s=0.02)

    # 41.8-49.5 s: TRUE SILENCE (no licensed shutter foley; silence holds through shutter + outbox + findings)

    # 49.5-81.5 s (32.0 s): Deep Urban ENTERS UNDER THE SPLIT (track 0:00.0 -> main drop at 1:04.5 -> fade to silence 1:21.5)
    music_seg = decode(MUSIC, start_s=0.0, dur_s=32.0)
    mix_clip(buf, music_seg, dest_s=49.5, gain=0.84, fi_s=0.08, fo_s=3.8)

    out = array.array("h", (max(-32767, min(32767, int(v))) for v in buf))
    with wave.open(str(OUT), "wb") as wf:
        wf.setnchannels(CH)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(out.tobytes())
    print(f"Wrote {OUT.name} ({DUR:.1f}s, {SR}Hz stereo)")


if __name__ == "__main__":
    main()
