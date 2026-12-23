"""Mycelium mark directions, constructed on a 24-unit grid (1 unit = 1/24 of the mark's box).
Every coordinate is an integer or a half unit, so each mark can be redrawn with a ruler and compass.

    .venv-brand/bin/python brand/v2/logo/marks.py      # writes brand/v2/logo/directions/*.svg

Directions
  A  SPLIT    a cell dividing: one disc cut into two halves that slide apart (gap 2u, offset 4u).
  B  THREAD   one hypha that fills its ground: a Hilbert curve (order 2) on a 4x4 lattice, drawn
              as one continuous stroke with quarter-circle turns, starting from a spore.
  C  COLONY   one seed and the ground it colonised: a disc plus three quarter-discs, on a 2x2 grid,
              all fanning away from the seed corner.
"""
from __future__ import annotations
from pathlib import Path

U = 24  # grid units per side

# ---------------------------------------------------------------- A  SPLIT
def split_paths(gap: float = 2, offset: float = 4, r: float = 10):
    """Two half-discs of radius r. Flat edges are vertical, `gap` apart, centred on x=12.
    The right half (the daughter) sits `offset` units higher than the left (the parent)."""
    xl, xr = 12 - gap / 2, 12 + gap / 2
    # vertical centring: total height = 2r + offset, so top of right half at (24 - (2r+offset))/2
    top = (U - (2 * r + offset)) / 2
    cyr = top + r
    cyl = cyr + offset
    left = f"M{xl:g} {cyl - r:g}A{r:g} {r:g} 0 0 0 {xl:g} {cyl + r:g}Z"
    right = f"M{xr:g} {cyr - r:g}A{r:g} {r:g} 0 0 1 {xr:g} {cyr + r:g}Z"
    return {"parent": left, "daughter": right}


# ---------------------------------------------------------------- B  THREAD
def hilbert(order: int):
    """Lattice points of a Hilbert curve, (0,0) at bottom-left, ends at bottom-right."""
    n = 2 ** order
    pts = []
    for d in range(n * n):
        x = y = 0
        t, s = d, 1
        while s < n:
            rx = 1 & (t // 2)
            ry = 1 & (t ^ rx)
            if ry == 0:
                if rx == 1:
                    x, y = s - 1 - x, s - 1 - y
                x, y = y, x
            x += s * rx
            y += s * ry
            t //= 4
            s *= 2
        pts.append((x, y))
    return pts


def thread_centerline(order: int = 2, pitch: float = 6, margin: float = 3, corner: float = 3):
    """Centre-line path of the Hilbert thread with quarter-circle corners of radius `corner`."""
    pts = [(margin + x * pitch, U - margin - y * pitch) for x, y in hilbert(order)]
    d = [f"M{pts[0][0]:g} {pts[0][1]:g}"]
    for i in range(1, len(pts) - 1):
        (ax, ay), (bx, by), (cx, cy) = pts[i - 1], pts[i], pts[i + 1]
        v1 = ((bx - ax) / pitch, (by - ay) / pitch)
        v2 = ((cx - bx) / pitch, (cy - by) / pitch)
        if v1 == v2:
            continue
        p = (bx - v1[0] * corner, by - v1[1] * corner)
        q = (bx + v2[0] * corner, by + v2[1] * corner)
        cross = v1[0] * v2[1] - v1[1] * v2[0]
        sweep = 1 if cross > 0 else 0
        d.append(f"L{p[0]:g} {p[1]:g}A{corner:g} {corner:g} 0 0 {sweep} {q[0]:g} {q[1]:g}")
    d.append(f"L{pts[-1][0]:g} {pts[-1][1]:g}")
    return "".join(d), pts


# ---------------------------------------------------------------- C  COLONY
def colony_paths(gutter: float = 2):
    q = (U - gutter) / 2  # quadrant side, 11u
    o = q + gutter        # far quadrant origin, 13u
    seed = f"M{q/2:g} {o:g}A{q/2:g} {q/2:g} 0 1 1 {q/2:g} {U:g}A{q/2:g} {q/2:g} 0 1 1 {q/2:g} {o:g}Z"
    tl = f"M0 {q:g}V0A{q:g} {q:g} 0 0 1 {q:g} {q:g}Z"
    tr = f"M{o:g} {q:g}V0A{q:g} {q:g} 0 0 1 {U:g} {q:g}Z"
    br = f"M{o:g} {U:g}V{o:g}A{q:g} {q:g} 0 0 1 {U:g} {U:g}Z"
    return {"seed": seed, "grown": tl + tr + br}


# ---------------------------------------------------------------- SVG builders
def svg_wrap(body: str, bg: str | None = None, pad: float = 0, radius: float = 0, size: float | None = None, label="mycelium"):
    vb = f"{-pad:g} {-pad:g} {U + 2 * pad:g} {U + 2 * pad:g}"
    rect = f'<rect x="{-pad:g}" y="{-pad:g}" width="{U + 2 * pad:g}" height="{U + 2 * pad:g}" rx="{radius:g}" fill="{bg}"/>' if bg else ""
    dim = f' width="{size:g}" height="{size:g}"' if size else ""
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}"{dim} role="img" aria-label="{label}">{rect}{body}</svg>'


def mark_svg(direction: str, fg: str, accent: str | None = None, small: bool = False, **kw):
    """accent=None -> one-colour mark."""
    a = accent or fg
    if direction == "split":
        p = split_paths(gap=3 if small else 2)
        body = f'<path d="{p["parent"]}" fill="{fg}"/><path d="{p["daughter"]}" fill="{a}"/>'
    elif direction == "thread":
        sw = 3.5 if small else 4
        d, pts = thread_centerline()
        sx, sy = pts[0]
        body = (f'<path d="{d}" fill="none" stroke="{fg}" stroke-width="{sw:g}" stroke-linecap="round" stroke-linejoin="round"/>'
                f'<circle cx="{sx:g}" cy="{sy:g}" r="3" fill="{a}"/>')
    elif direction == "colony":
        p = colony_paths(gutter=2.5 if small else 2)
        body = f'<path d="{p["grown"]}" fill="{fg}"/><path d="{p["seed"]}" fill="{a}"/>'
    else:
        raise ValueError(direction)
    return svg_wrap(body, **kw)


def grid_svg(direction: str, ink="#2b2a26", line="#cfc8b8", accent="#e0543a", px=480):
    """Construction drawing: 24u grid, key circles and dimensions, mark in outline."""
    s = []
    for i in range(U + 1):
        w = 0.06 if i % 6 else 0.12
        s.append(f'<line x1="{i}" y1="0" x2="{i}" y2="{U}" stroke="{line}" stroke-width="{w}"/>')
        s.append(f'<line x1="0" y1="{i}" x2="{U}" y2="{i}" stroke="{line}" stroke-width="{w}"/>')
    guide = f'stroke="{accent}" stroke-width="0.08" fill="none"'
    if direction == "split":
        p = split_paths()
        s.append(f'<circle cx="11" cy="15" r="10" {guide} stroke-dasharray="0.4 0.3"/><circle cx="13" cy="11" r="10" {guide} stroke-dasharray="0.4 0.3"/>')
        s.append(f'<path d="{p["parent"]}{p["daughter"]}" fill="{ink}" fill-opacity="0.12" stroke="{ink}" stroke-width="0.1"/>')
        s.append(f'<circle cx="11" cy="15" r="0.25" fill="{accent}"/><circle cx="13" cy="11" r="0.25" fill="{accent}"/>')
    elif direction == "thread":
        d, pts = thread_centerline()
        s.append(f'<path d="{d}" fill="none" stroke="{ink}" stroke-opacity="0.12" stroke-width="3" stroke-linecap="round"/>')
        s.append(f'<path d="{d}" {guide}/>')
        for x, y in pts:
            s.append(f'<circle cx="{x}" cy="{y}" r="0.25" fill="{accent}"/>')
    elif direction == "colony":
        p = colony_paths()
        s.append(f'<circle cx="0" cy="11" r="11" {guide} stroke-dasharray="0.4 0.3"/><circle cx="13" cy="11" r="11" {guide} stroke-dasharray="0.4 0.3"/><circle cx="13" cy="24" r="11" {guide} stroke-dasharray="0.4 0.3"/>')
        s.append(f'<path d="{p["grown"]}{p["seed"]}" fill="{ink}" fill-opacity="0.12" stroke="{ink}" stroke-width="0.1"/>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-1 -1 26 26" width="{px}" height="{px}">{"".join(s)}</svg>'


DIRECTIONS = ["split", "thread", "colony"]

if __name__ == "__main__":
    out = Path(__file__).parent / "directions"
    out.mkdir(exist_ok=True)
    for d in DIRECTIONS:
        (out / f"{d}-mono.svg").write_text(mark_svg(d, "#000") + "\n")
        (out / f"{d}-grid.svg").write_text(grid_svg(d) + "\n")
    print("wrote", out)
