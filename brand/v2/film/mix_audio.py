"""Assemble the 72.0 s animatic v2 audio track strictly from real licensed recordings
in brand/audio/ plus real digital silence. Zero synthesized or generated audio.

Timeline (72.0 s total):
  - 0:00.0–0:03.5: TRUE SILENCE ("It was only ₹29.80.")
  - 0:03.5–0:13.0: HERO SHOT (9.5 s) — TRUE SILENCE (no licensed pen/marker scratch in brand/audio/foley/)
  - 0:13.0–0:36.0: Three Clocks (each with one locked licensed sound):
      * Minute (left):   foley-ui-tick-03-switch-tap.wav
      * Week (center):   foley-paper-01-slide.wav
      * Season (right):  foley-ui-tick-01-typewriter-soft.wav
  - 0:36.0–0:37.8: TRUE SILENCE (1.8 s before thumb lands)
  - 0:37.80:       Real CC0 trackpad tap (foley-click-02-trackpad-single.mp3)
  - 0:38.0–0:48.5: TRUE SILENCE (no licensed shutter foley; silence holds through shutter, outbox, findings)
  - 0:48.5–1:10.5: Deep Urban (Eugenio Mininni, Mixkit Free) ENTERS UNDER THE SPLIT (from track 0:04.0 so
                   woodblock enters at 0:52.0 and main drop hits at 0:59.5 under real software), fading to
                   final silence at 1:10.5–1:12.0 on Logo B.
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

SR, CH, DUR = 48000, 2, 72.0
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
    buf = [0.0] * (TOTAL_FRAMES * CH)
    sw = decode(SWITCH, 0.0, 0.32)
    pp = decode(PAPER, 0.0, 0.65)
    tk = decode(TICK, 0.0, 0.16)
    tp = decode(TAP, 0.0, 0.45)

    # 13.0-22.0 s: Three Clocks intro (3 s each)
    mix_clip(buf, sw, 13.05, gain=0.55)  # Tonight
    mix_clip(buf, pp, 16.05, gain=0.48)  # This week
    mix_clip(buf, tk, 19.05, gain=0.55)  # This season
    mix_clip(buf, tk, 20.40, gain=0.40)

    # 22.0-31.5 s: Shrinking cross-cuts (locked sound per clock)
    cuts = [
        (22.0, sw, 0.58), (23.5, pp, 0.48), (24.9, tk, 0.58),
        (26.0, sw, 0.62), (27.0, pp, 0.50), (27.9, tk, 0.62),
        (28.7, sw, 0.65), (29.4, pp, 0.52), (30.0, tk, 0.66),
        (30.55, sw, 0.68), (31.05, pp, 0.54),
    ]
    for ts, clip, g in cuts:
        mix_clip(buf, clip, ts + 0.02, gain=g)

    # 31.5-36.0 s: Unison alignment -> Approve button
    mix_clip(buf, sw, 31.55, gain=0.46)
    mix_clip(buf, pp, 31.60, gain=0.36)
    mix_clip(buf, tk, 33.80, gain=0.46)

    # 36.0-37.8 s: TRUE SILENCE (1.8 s before tap)
    # 37.80 s: Real CC0 trackpad tap
    mix_clip(buf, tp, 37.78, gain=1.05, fi_s=0.002, fo_s=0.02)

    # 38.0-48.5 s: TRUE SILENCE (shutter roll-down, outbox dispatch, finding threads)

    # 48.5-70.5 s (22.0 s): Deep Urban ENTERS UNDER THE SPLIT (from track 0:04.0 -> woodblock 0:52.0 -> main drop 0:59.5 -> fade out by 1:10.5)
    music_seg = decode(MUSIC, start_s=4.0, dur_s=22.0)
    mix_clip(buf, music_seg, dest_s=48.5, gain=0.84, fi_s=0.08, fo_s=3.2)

    out = array.array("h", (max(-32767, min(32767, int(v))) for v in buf))
    with wave.open(str(OUT), "wb") as wf:
        wf.setnchannels(CH)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(out.tobytes())
    print(f"Wrote {OUT.name} ({DUR:.1f}s, {SR}Hz stereo)")


if __name__ == "__main__":
    main()
