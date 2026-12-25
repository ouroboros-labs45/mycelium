"""Build the Mycelium logo SVGs from Instrument Serif outlines (OFL), so the logo needs no font.
   .venv-brand/bin/python brand/tools/wordmark.py   ->  brand/logo/*.svg
The tittle of the i is replaced by the spore cell (the brand's one living dot)."""
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.transformPen import TransformPen

ROOT = Path(__file__).resolve().parents[1]
font = TTFont(ROOT / "fonts/InstrumentSerif-Regular.ttf")
gs, cmap, hmtx = font.getGlyphSet(), font.getBestCmap(), font["hmtx"]
UPM = 1000
TRACK = -12  # units; slight tightening (display tracking -0.02em ~ -20)

# tittle position from the 'i' glyph: its smaller contour
rec = RecordingPen(); gs[cmap[ord("i")]].draw(rec)
contours, cur = [], []
for op, args in rec.value:
    cur.append((op, args))
    if op in ("closePath", "endPath"): contours.append(cur); cur = []
def cbounds(c):
    bp = BoundsPen(gs); [getattr(bp, op)(*args) for op, args in c]; return bp.bounds
tb = min((cbounds(c) for c in contours), key=lambda b: (b[2]-b[0])*(b[3]-b[1]))
tcx, tcy, tr = (tb[0]+tb[2])/2, (tb[1]+tb[3])/2, (tb[2]-tb[0])/2

word = "mycelium"
x, paths, cell = 0, [], None
for i, ch in enumerate(word):
    gname = cmap[0x131] if (ch == "i" and i == 5) else cmap[ord(ch)]
    pen = SVGPathPen(gs)
    gs[gname].draw(TransformPen(pen, (1, 0, 0, -1, x, 0)))  # flip y
    paths.append(pen.getCommands())
    if ch == "i" and i == 5:
        cell = (x + tcx, -tcy, tr * 1.32)
    x += hmtx[gname][0] + TRACK
width = x - TRACK
asc, desc = 760, 230  # visual box for lowercase with descender (y)
d = " ".join(paths)

def svg(fg, accent, glow=False, pad=40):
    vb = f"{-pad} {-asc-pad} {width+2*pad:.0f} {asc+desc+2*pad}"
    g = (f'<circle cx="{cell[0]:.1f}" cy="{cell[1]:.1f}" r="{cell[2]*2.2:.1f}" fill="{accent}" opacity="0.18"/>' if glow else "")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" role="img" aria-label="mycelium">'
            f'<path d="{d}" fill="{fg}"/>{g}<circle cx="{cell[0]:.1f}" cy="{cell[1]:.1f}" r="{cell[2]:.1f}" fill="{accent}"/></svg>\n')

# Mark "the m that roots": one monoline m; its first foot is the spore cell (where it started), the others are cells it grew.
MARK = ('<path d="M9 36 V22 C9 15 23 15 23 22 V36 M23 22 C23 15 37 15 37 22 V36" fill="none" stroke="{fg}" '
        'stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>'
        '<circle cx="9" cy="37" r="4.6" fill="{accent}"/><circle cx="23" cy="37" r="3" fill="{fg}"/><circle cx="37" cy="37" r="3" fill="{fg}"/>')
MARK_SMALL = ('<path d="M9 35 V22 C9 14 23 14 23 22 V35 M23 22 C23 14 37 14 37 22 V35" fill="none" stroke="{fg}" '
              'stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/><circle cx="9" cy="37" r="6.2" fill="{accent}"/>')
def mark(fg, accent, small=False, bg=None):
    body = (MARK_SMALL if small else MARK).format(fg=fg, accent=accent)
    rect = f'<rect x="-4" y="-4" width="56" height="56" rx="12" fill="{bg}"/>' if bg else ""
    vb = "-4 -4 56 56" if bg else ("2 9 44 36" if small else "3 12 41 31")
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" role="img" aria-label="mycelium mark">{rect}{body}</svg>\n'

def lockup(fg, accent):
    # mark scaled to x-height-ish, then wordmark
    s = 24.0; mw = (41.6 - 4.4) * s; gap = 190
    body = (MARK.format(fg=fg, accent=accent))
    vbw = mw + gap + width + 80
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-40 {-asc-40} {vbw:.0f} {asc+desc+80}" role="img" aria-label="mycelium">'
            f'<g transform="translate({-4.4*s:.0f} {-40*s:.0f}) scale({s})">{body}</g>'
            f'<g transform="translate({mw+gap:.0f} 0)"><path d="{d}" fill="{fg}"/>'
            f'<circle cx="{cell[0]:.1f}" cy="{cell[1]:.1f}" r="{cell[2]:.1f}" fill="{accent}"/></g></svg>\n')

out = ROOT / "logo"; out.mkdir(exist_ok=True)
SPORE, BONE, INK, SPORE_L = "#C6F25E", "#ECE8DF", "#151713", "#7FA61C"
files = {
    "wordmark-dark.svg": svg(BONE, SPORE), "wordmark-light.svg": svg(INK, SPORE_L),
    "wordmark-mono-ink.svg": svg(INK, INK), "wordmark-mono-bone.svg": svg(BONE, BONE),
    "mark-dark.svg": mark(BONE, SPORE), "mark-light.svg": mark(INK, SPORE_L),
    "mark-small-dark.svg": mark(BONE, SPORE, small=True), "mark-small-light.svg": mark(INK, SPORE_L, small=True),
    "app-icon.svg": mark(BONE, SPORE, small=True, bg="#111310"), "favicon.svg": mark(BONE, SPORE, small=True, bg="#111310"),
    "lockup-dark.svg": lockup(BONE, SPORE), "lockup-light.svg": lockup(INK, SPORE_L),
}
for n, s in files.items(): (out / n).write_text(s)
(out / "wordmark-path.txt").write_text(f"{d}\n# cell {cell}\n# width {width}\n")
print("wrote", len(files), "files; width", width, "cell", cell)
