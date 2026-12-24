"""Licensed foley-only mix for the 7.0 s hero.mp4 pull-back shot.
Zero synthesized or generated audio.
Sources:
  - brand/audio/foley/foley-paper-01-slide.wav (Mixkit Sound Effects Free License)
  - brand/audio/foley/foley-ui-tick-01-typewriter-soft.wav (Mixkit Sound Effects Free License)
"""
from __future__ import annotations
import array
import subprocess
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
FFMPEG = "/home/herd/work/projects/two-voices/film/remotion/node_modules/@remotion/compositor-linux-arm64-gnu/ffmpeg"
PAPER = REPO / "brand/audio/foley/foley-paper-01-slide.wav"
TICK = REPO / "brand/audio/foley/foley-ui-tick-01-typewriter-soft.wav"
OUT = HERE / ".hero-mix.wav"

SR, CH, DUR = 48000, 2, 7.0
TOTAL_FRAMES = int(DUR * SR)


def decode(path: Path, dur_s: float | None = None) -> array.array:
    cmd = [FFMPEG, "-v", "error", "-threads", "2", "-i", str(path)]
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


def add_clip(buf: list[float], src: array.array, at_s: float, gain: float) -> None:
    d0 = int(at_s * SR)
    n = len(src) // CH
    fi, fo = max(1, int(0.004 * SR)), max(1, int(0.015 * SR))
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
    paper = decode(PAPER, 0.9)
    tick = decode(TICK, 0.16)
    # Soft paper slide right as the crane lifts off the ₹29.80 slip
    add_clip(buf, paper, 0.15, 0.42)
    # 14 soft physical ticks synced to the 14 hand-drawn ink circles (2.45 s + i * 0.25 s)
    for i in range(14):
        add_clip(buf, tick, 2.45 + i * 0.25, 0.48 if i % 2 == 0 else 0.36)
    out = array.array("h", (max(-32767, min(32767, int(v))) for v in buf))
    with wave.open(str(OUT), "wb") as wf:
        wf.setnchannels(CH)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(out.tobytes())
    print(f"Wrote {OUT.name} ({DUR:.1f}s)")


if __name__ == "__main__":
    main()
