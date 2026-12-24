"""Checkpoint pages 2: palette (dark/light: swatches, UI, poster) and logo directions.
    .venv-brand/bin/python brand/v2/checkpoint/pages2.py
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "logo"))
from marks import mark_svg, grid_svg, DIRECTIONS  # noqa: E402

HEAD = '<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="cp.css">'
BASE = """
body { font-family:"Mona Sans"; font-stretch:100%; }
.mono { font-family:"Monaspace Neon"; }
.disp { font-family:"Mona Sans"; font-stretch:125%; font-weight:800; letter-spacing:-0.03em; }
.eyebrow { font-family:"Monaspace Neon"; font-size:12px; letter-spacing:.08em; text-transform:uppercase; }
"""

THEMES = {
    "dark": dict(
        bg="--loam-0", panel="--loam-1", raised="--loam-2", sel="--loam-3", line="--loam-4",
        faint="--loam-5", sec="--loam-6", body="--loam-7", pri="--loam-8",
        acc="--foxfire", amber="--chanterelle", red="--agaric", lilac="--blewit",
        neutrals=[("loam-0", "#0d0c0a", "page"), ("loam-1", "#141310", "panel"), ("loam-2", "#1b1a16", "raised"),
                  ("loam-3", "#25231e", "selected"), ("loam-4", "#34312a", "border"), ("loam-5", "#57534a", "faint"),
                  ("loam-6", "#8a8478", "secondary"), ("loam-7", "#bdb7aa", "body"), ("loam-8", "#ece7dc", "hypha")],
        signals=[("foxfire", "#8ef0a7", "the one accent: live, acting, yours"),
                 ("chanterelle", "#f2ae4b", "a human decides"), ("agaric", "#f0634b", "red line, blocked"),
                 ("blewit", "#b4a4f2", "memory, evidence")],
        title="Underground · dark (loam)",
    ),
    "light": dict(
        bg="--paper-0", panel="--paper-1", raised="--paper-2", sel="--paper-3", line="--paper-3",
        faint="--ink-5", sec="--ink-6", body="--ink-7", pri="--ink-8",
        acc="--foxfire-ink", amber="--chanterelle-ink", red="--agaric-ink", lilac="--blewit-ink",
        neutrals=[("paper-0", "#f3efe6", "page"), ("paper-1", "#faf8f3", "panel"), ("paper-2", "#ebe6db", "raised"),
                  ("paper-3", "#e0dacd", "border"), ("ink-5", "#a39c8e", "faint"), ("ink-6", "#6e685c", "secondary"),
                  ("ink-7", "#3f3b33", "body"), ("ink-8", "#171612", "ink")],
        signals=[("foxfire-ink", "#157a43", "accent on paper"), ("chanterelle-ink", "#a8620a", "a human decides"),
                 ("agaric-ink", "#c3371f", "red line, blocked"), ("blewit-ink", "#6a4fc4", "memory, evidence")],
        title="Underground · light (spore print)",
    ),
}

ROWS = [  # real capability names + dial states (seed company.json); amounts from the app's ledger or '—'
    ("23:53", "payout.raise_dispute", "Zomato 0256", "₹686.00", "amber", "Waiting on owner"),
    ("23:53", "payout.reconcile", "Gachibowli", "—", "acc", "Auto · executed"),
    ("23:40", "prep.set_quantities", "Banjara Hills", "—", "faint", "Suggest · shadow"),
    ("23:35", "udhaar.send_reminder", "Family client", "—", "red", "Blocked · red line"),
    ("23:20", "ratings.report", "Customer", "—", "lilac", "Memory shared"),
]


def palette_page(theme):
    t = THEMES[theme]
    v = lambda k: f"var({t[k]})"  # noqa: E731
    sw = "".join(
        f'<div class="sw"><i style="background:{h}"></i><b>{n}</b><span class="mono">{h}</span><em>{r}</em></div>'
        for n, h, r in t["neutrals"])
    sig = "".join(
        f'<div class="sig"><i style="background:{h}"></i><div><b>{n}</b> <span class="mono">{h}</span><br><em>{r}</em></div></div>'
        for n, h, r in t["signals"])
    rows = "".join(
        f'<tr{" class=sel" if i == 0 else ""}><td class="mono f">{a}</td><td class="mono">{b}</td><td>{c}</td>'
        f'<td class="mono r">{d}</td><td><span class="st"><i style="background:{v(s)}"></i>{e}</span></td></tr>'
        for i, (a, b, c, d, s, e) in enumerate(ROWS))
    # sparkline: thin line, no fill
    pts = [30, 24, 34, 20, 14, 26, 12, 6, 14, 8, 4, 12, 6, 2]
    pts = [p * 2 + 8 for p in pts]
    poly = " ".join(f"{i * 26},{p}" for i, p in enumerate(pts))
    base = " ".join(f"{i * 26},{min(p + 10 + (i % 3) * 3, 92)}" for i, p in enumerate(pts))
    mark_dark = mark_svg("thread", v("pri"), v("acc"), size=28)
    poster = poster_html(theme, v)
    return HEAD + f"""<style>{BASE}
body {{ width:1600px; height:1000px; background:{v('bg')}; color:{v('pri')}; padding:48px 56px; display:grid;
  grid-template-columns: 300px 1fr 400px; grid-template-rows: auto 1fr; gap:0 48px; }}
header {{ grid-column:1/-1; display:flex; justify-content:space-between; align-items:baseline; border-bottom:1px solid {v('line')}; padding-bottom:18px; margin-bottom:32px; }}
header h1 {{ font-size:26px; font-weight:600; letter-spacing:-.01em; }}
header h1 span {{ color:{v('sec')}; font-weight:400; }}
.eyebrow {{ color:{v('sec')}; }}
.sw {{ display:grid; grid-template-columns: 44px 1fr auto; grid-template-rows:auto auto; column-gap:12px; align-items:center; padding:6px 0; }}
.sw i {{ grid-row:1/3; width:44px; height:36px; border-radius:6px; box-shadow: inset 0 0 0 1px rgba(127,120,100,.25); }}
.sw b {{ font-size:13px; font-weight:600; }} .sw span {{ font-size:11px; color:{v('sec')}; text-align:right; }}
.sw em {{ font-style:normal; font-size:12px; color:{v('sec')}; }}
.sig {{ display:flex; gap:12px; align-items:flex-start; padding:7px 0; font-size:13px; }}
.sig i {{ width:10px; height:10px; border-radius:5px; margin-top:4px; flex:none; }}
.sig span {{ font-size:11px; color:{v('sec')}; }} .sig em {{ font-style:normal; color:{v('sec')}; font-size:12px; }}
.app {{ border:1px solid {v('line')}; border-radius:8px; background:{v('panel')}; overflow:hidden; align-self:start; }}
.bar {{ display:flex; align-items:center; gap:12px; height:48px; padding:0 16px; border-bottom:1px solid {v('line')}; font-size:13px; }}
.bar b {{ font-weight:600; }} .bar .sp {{ flex:1; }} .bar .dim {{ color:{v('sec')}; }}
.tabs {{ display:flex; gap:22px; padding:0 16px; border-bottom:1px solid {v('line')}; font-size:13px; }}
.tabs span {{ padding:12px 0 11px; color:{v('sec')}; }} .tabs .on {{ color:{v('pri')}; box-shadow: inset 0 -2px 0 {v('acc')}; }}
.kpis {{ display:grid; grid-template-columns:repeat(3,1fr); border-bottom:1px solid {v('line')}; }}
.kpi {{ padding:16px; border-right:1px solid {v('line')}; }} .kpi:last-child {{ border-right:0; }}
.kpi .l {{ font-size:12px; color:{v('sec')}; }} .kpi .n {{ font-size:26px; font-weight:600; letter-spacing:-.02em; margin-top:6px; font-variant-numeric:tabular-nums; }}
.kpi .d {{ font-size:12px; color:{v('sec')}; margin-top:2px; }}
table {{ width:100%; border-collapse:collapse; font-size:13px; }}
th {{ text-align:left; font-weight:500; font-size:12px; color:{v('sec')}; padding:10px 16px; border-bottom:1px solid {v('line')}; }}
td {{ white-space:nowrap; padding:0 16px; height:40px; border-bottom:1px solid {v('raised')}; color:{v('body')}; }}
tr.sel td {{ background:{v('sel')}; color:{v('pri')}; }}
td.mono {{ font-size:12px; color:{v('pri')}; }} td.f {{ color:{v('sec')}; }} .r {{ text-align:right; font-variant-numeric:tabular-nums; }}
.st {{ display:inline-flex; align-items:center; gap:8px; }} .st i {{ width:6px; height:6px; border-radius:3px; }}
.foot {{ display:flex; gap:12px; padding:14px 16px; align-items:center; }}
.btn {{ height:32px; padding:0 14px; border-radius:6px; font-size:13px; font-weight:500; display:inline-flex; align-items:center; }}
.p {{ background:{v('pri')}; color:{v('bg')}; }} .s {{ border:1px solid {v('line')}; color:{v('pri')}; }} .g {{ color:{v('sec')}; }}
.chart {{ padding:4px 16px 16px; }}
</style>
<header><h1>Palette <span>— {t['title']}</span></h1><div class="eyebrow">the hidden network beneath a business</div></header>
<section>
  <div class="eyebrow" style="margin-bottom:10px">Neutrals</div>{sw}
  <div class="eyebrow" style="margin:22px 0 6px">Signals · dots and text only</div>{sig}
</section>
<section class="app">
  <div class="bar">{mark_dark}<b>Dum &amp; Co. Biryani</b><span class="dim">/ 5 outlets · Hyderabad 4, Dubai 1</span><span class="sp"></span>
    <span class="dim mono" style="font-size:12px">SYNTHETIC · 22 Dec</span></div>
  <div class="tabs"><span class="on">Decisions</span><span>Org</span><span>Memory</span><span>Evolution</span></div>
  <div class="kpis">
    <div class="kpi"><div class="l">Short payouts found</div><div class="n">139 / 139</div><div class="d">synthetic, 12 wks · 115 private</div></div>
    <div class="kpi"><div class="l">Drafted disputes</div><div class="n">₹2,641</div><div class="d">demo week, synthetic</div></div>
    <div class="kpi"><div class="l">Token overhead</div><div class="n">+0.17%</div><div class="d">tokens to share memory</div></div>
  </div>
  <table><tr><th>Time</th><th>Capability</th><th>Cell</th><th class="r">Amount</th><th>Status</th></tr>{rows}</table>
  <div class="chart"><div class="eyebrow" style="margin:14px 0 8px">Forecast error · world vs baseline · illustrative shape</div>
    <svg width="100%" height="96" viewBox="0 0 338 96" preserveAspectRatio="none">
      <polyline points="{base}" fill="none" stroke="{v('faint')}" stroke-width="1.25" vector-effect="non-scaling-stroke"/>
      <polyline points="{poly}" fill="none" stroke="{v('acc')}" stroke-width="1.5" vector-effect="non-scaling-stroke"/></svg></div>
  <div class="foot"><span class="btn p">Approve dispute</span><span class="btn s">Edit</span><span class="btn g">Reject</span></div>
</section>
{poster}
"""


def poster_html(theme, v):
    # poster: the one place the supporting earth colours appear (rust, ochre, lichen)
    dark = theme == "dark"
    sky, s1, s2, s3 = ("#1d1a14", "#b8532e", "#8c4024", "#3a3420") if dark else ("#efe8d8", "#c9a35a", "#b8532e", "#a3b08a")
    acc = "#8ef0a7" if dark else "#157a43"
    txt = "#ece7dc" if dark else "#171612"
    # hyphae: one spore at the ground line, orthogonal runs with r12 corners (same grammar as the mark)
    roots = ("M200 470 V520 Q200 532 188 532 H112 Q100 532 100 544 V640 Q100 652 88 652 H24 Q12 652 12 664 V800 "
             "M200 520 Q200 540 220 540 H296 Q308 540 308 552 V600 Q308 612 320 612 H400 "
             "M100 590 Q100 602 112 602 H168 Q180 602 180 614 V800 "
             "M308 600 V700 Q308 712 296 712 H252 Q240 712 240 724 V800 "
             "M308 680 Q308 692 320 692 H372 Q384 692 384 704 V800")
    return f"""<section style="align-self:stretch;border-radius:8px;overflow:hidden;position:relative;background:{sky};color:{txt};height:800px">
  <svg style="position:absolute;inset:0" width="400" height="800" viewBox="0 0 400 800">
    <rect y="470" width="400" height="120" fill="{s1}"/><rect y="590" width="400" height="110" fill="{s2}"/><rect y="700" width="400" height="100" fill="{s3}"/>
    <path d="{roots}" fill="none" stroke="{acc}" stroke-width="2" stroke-linecap="round"/>
    <circle cx="200" cy="470" r="7" fill="{acc}"/>
  </svg>
  <div style="position:relative;padding:32px">
    <div class="eyebrow" style="color:{txt};opacity:.6">Mycelium · poster study</div>
    <div class="disp" style="font-size:64px;line-height:.92;margin-top:28px">It grows<br>on you.</div>
    <div style="font-size:15px;line-height:22px;margin-top:24px;max-width:280px;opacity:.75">Above ground, a biryani shop with four outlets. Below it, one cell that learned to split.</div>
  </div>
  <div class="mono" style="position:absolute;left:32px;top:440px;font-size:11px;opacity:.6">rust · ochre · lichen: poster only</div>
</section>"""


LOGO_NOTES = {
    "split": ("A · Split", "A cell dividing. Two half-discs on a 24-unit grid; the daughter sits 4 units higher.",
              "Strong silhouette at 16 px. Weaker story: could be any 'two halves' brand."),
    "thread": ("B · Thread", "One spore, one continuous hypha. A Hilbert path (order 2) with r3 corners on a 6-unit pitch: it fills its space the way mycelium does, and reads as an m.",
               "Ownable and literally on-grid. Needs the 4-unit stroke to hold at 16 px."),
    "colony": ("C · Colony", "A seed quadrant and three grown quadrants fanning away from it: one node becoming a network.",
               "Most 'tech'. At 16 px it can read as a generic quarter-circle tile."),
}


def logo_page():
    cols = []
    for d in DIRECTIONS:
        name, idea, verdict = LOGO_NOTES[d]
        pick = d == "thread"
        tiles = (
            f'<div class="t" style="background:#faf8f3">{mark_svg(d, "#171612", size=72)}<em>mono</em></div>'
            f'<div class="t" style="background:#141310">{mark_svg(d, "#ece7dc", "#8ef0a7", size=72)}<em style="color:#8a8478">colour</em></div>'
            f'<div class="t" style="background:#157a43">{mark_svg(d, "#f3efe6", size=72)}<em style="color:#cfe8d6">inverse</em></div>')
        small = "".join(
            f'<div class="sm" style="background:{bg}">'
            f'{mark_svg(d, fg, ac, small=True, size=32)}{mark_svg(d, fg, ac, small=True, size=16)}</div>'
            for bg, fg, ac in [("#0d0c0a", "#ece7dc", "#8ef0a7"), ("#f3efe6", "#171612", None)])
        icon = mark_svg(d, "#ece7dc", "#8ef0a7", size=96, bg="#141310", pad=6, radius=8)
        cols.append(f"""<div class="col{' pick' if pick else ''}">
  <div class="hd"><b>{name}</b>{'<span class="tag"><i></i>recommended</span>' if pick else ''}</div>
  <div class="grid">{grid_svg(d, ink="#171612", line="#c9c2b3", accent="#157a43", px=300)}</div>
  <div class="tiles">{tiles}</div>
  <div class="row2"><div class="smw">{small}<em>32 px · 16 px, actual size</em></div><div class="ic">{icon}<em>app icon</em></div></div>
  <p>{idea}</p><p class="v">{verdict}</p></div>""")
    wm = mark_svg("thread", "#ece7dc", "#8ef0a7", size=44)
    return HEAD + f"""<style>{BASE}
body {{ width:1600px; height:1060px; background:#0d0c0a; color:#ece7dc; padding:44px 56px; }}
header {{ display:flex; justify-content:space-between; align-items:baseline; border-bottom:1px solid #34312a; padding-bottom:18px; margin-bottom:28px; }}
header h1 {{ font-size:26px; font-weight:600; }} header h1 span {{ color:#8a8478; font-weight:400; }}
.eyebrow {{ color:#8a8478; }}
.cols {{ display:grid; grid-template-columns:repeat(3,1fr); gap:28px; }}
.col {{ border:1px solid #34312a; border-radius:8px; padding:20px; background:#141310; }}
.col.pick {{ border-color:#8ef0a7; }}
.hd {{ display:flex; justify-content:space-between; align-items:center; margin-bottom:14px; font-size:16px; }}
.tag {{ font-size:12px; color:#8ef0a7; display:flex; align-items:center; gap:7px; }} .tag i {{ width:6px; height:6px; border-radius:3px; background:#8ef0a7; }}
.grid {{ background:#f3efe6; border-radius:6px; display:flex; justify-content:center; padding:12px 0; }}
.tiles {{ display:grid; grid-template-columns:repeat(3,1fr); gap:8px; margin-top:8px; }}
.t {{ border-radius:6px; height:112px; display:flex; flex-direction:column; align-items:center; justify-content:center; gap:6px; }}
.t em, .row2 em {{ font-style:normal; font-family:"Monaspace Neon"; font-size:11px; color:#6e685c; }}
.row2 {{ display:flex; gap:8px; margin-top:8px; }}
.smw {{ flex:1; display:flex; flex-direction:column; gap:6px; }}
.sm {{ border-radius:6px; height:48px; display:flex; align-items:center; gap:20px; padding:0 16px; }}
.row2 em {{ color:#8a8478; }}
.ic {{ display:flex; flex-direction:column; align-items:center; gap:6px; }}
p {{ font-size:13px; line-height:20px; color:#bdb7aa; margin-top:14px; }} p.v {{ color:#8a8478; margin-top:6px; }}
footer {{ display:flex; align-items:center; gap:18px; margin-top:28px; }}
footer .w {{ font-size:46px; }}
footer .note {{ margin-left:auto; max-width:620px; font-size:13px; line-height:20px; color:#8a8478; }}
</style>
<header><h1>Logo <span>— three directions on a 24-unit construction grid</span></h1><div class="eyebrow">built by script · brand/v2/logo/marks.py</div></header>
<div class="cols">{''.join(cols)}</div>
<footer>{wm}<span class="disp w">mycelium</span>
<div class="note">Pick: <b style="color:#ece7dc">B · Thread</b>. It is the only one that says what the product does (one thread that fills the business), it is a single path you can trace on graph paper, and it doubles as the m. The spore is the only colour. Professional trademark search still required before filing.</div></footer>
"""


def main():
    for th in THEMES:
        (HERE / f"palette-{th}.html").write_text(palette_page(th))
    (HERE / "logo.html").write_text(logo_page())
    print("ok")


if __name__ == "__main__":
    main()
