"""Split the existing licensed audio edit into master/music.wav (Deep Urban) and master/fx.wav (tap/foley).
Reuses clip schedule + helpers from ../mix_audio.py. No generated audio; pen scratch = silence (none licensed in brand/audio/)."""
import array, importlib.util, wave
from pathlib import Path
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("mix_audio", HERE.parent / "mix_audio.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)

def write(buf, path):
    out = array.array("h", (max(-32767, min(32767, int(v))) for v in buf))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(m.CH); wf.setsampwidth(2); wf.setframerate(m.SR); wf.writeframes(out.tobytes())

fx = [0.0] * (m.TOTAL_FRAMES * m.CH)
mu = [0.0] * (m.TOTAL_FRAMES * m.CH)
sw, pp = m.decode(m.SWITCH, 0.0, 0.32), m.decode(m.PAPER, 0.0, 0.65)
tk, tp = m.decode(m.TICK, 0.0, 0.16), m.decode(m.TAP, 0.0, 0.45)
c = lambda src, t, g, **k: m.mix_clip(fx, src, t, gain=g, **k)
c(sw, 13.05, .55); c(pp, 16.05, .48); c(tk, 19.05, .55); c(tk, 20.40, .40)
for ts, clip, g in [(22.0, sw, .58), (23.5, pp, .48), (24.9, tk, .58), (26.0, sw, .62), (27.0, pp, .50), (27.9, tk, .62),
                    (28.7, sw, .65), (29.4, pp, .52), (30.0, tk, .66), (30.55, sw, .68), (31.05, pp, .54)]:
    c(clip, ts + 0.02, g)
c(sw, 31.55, .46); c(pp, 31.60, .36); c(tk, 33.80, .46)
c(tp, 37.78, 1.05, fi_s=0.002, fo_s=0.02)
m.mix_clip(mu, m.decode(m.MUSIC, start_s=4.0, dur_s=22.0), dest_s=48.5, gain=0.84, fi_s=0.08, fo_s=3.2)
write(fx, HERE / "fx.wav"); write(mu, HERE / "music.wav")
print("Wrote master/fx.wav, master/music.wav")
