"""Identity checkpoint pages -> HTML (render to PNG with brand/tools/shot.mjs).
    .venv-brand/bin/python brand/v2/checkpoint/build.py
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "logo"))
from marks import mark_svg  # noqa: E402

HEAD = '<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="cp.css">'

PAIRINGS = [
    dict(
        n="01", name="Field poster", verdict="Loudest. Most personality, most ad-like.",
        display="Bricolage Grotesque", dvar='"opsz" 96, "wdth" 82', dw=760, dtrack="-0.04em",
        text="Hanken Grotesk", mono="JetBrains Mono",
        lic="Bricolage Grotesque (OFL, Mathieu Triay) · Hanken Grotesk (OFL, Hanken Design) · JetBrains Mono (OFL, JetBrains)",
        why=["Ink-trapped, slightly squashed display with real character: it can carry a joke on a billboard.",
             "Hanken is a calm, clean text face; JetBrains Mono is the most legible coding mono there is.",
             "Risk: three unrelated families, and Bricolage is getting popular on landing pages."],
    ),
    dict(
        n="02", name="Instrument", verdict="Most precise. One family + its sibling mono.",
        display="Mona Sans", dvar='"wdth" 125', dw=820, dtrack="-0.03em",
        text="Mona Sans", tvar='"wdth" 100', mono="Monaspace Neon",
        lic="Mona Sans (OFL, GitHub) · Monaspace Neon (OFL, GitHub)",
        why=["Width axis 75–125: expanded heavy for headlines, normal for UI. One family does both jobs.",
             "Monaspace Neon is drawn as Mona's sibling: same skeleton, so numbers and labels sit together.",
             "Risk: it is GitHub's house face. Expanded weights at display size are the only place it shows."],
    ),
    dict(
        n="03", name="Natural history", verdict="Warmest. The nature-documentary voice.",
        display="Fraunces", dvar='"opsz" 144, "SOFT" 100, "WONK" 1', dw=560, dtrack="-0.025em",
        text="Schibsted Grotesk", mono="IBM Plex Mono",
        lic="Fraunces (OFL, Undercase Type) · Schibsted Grotesk (OFL, Schibsted) · IBM Plex Mono (OFL, IBM)",
        why=["A soft, wonky old-style display: field-guide plates, Attenborough narration, a fungus with manners.",
             "Schibsted is a newsroom grotesk built for dense screens; Plex Mono is sober and tabular.",
             "Risk: a serif display drifts back toward the look Minhaj just rejected."],
    ),
]

UI_ROWS = [
    ("payout.dispute", "hyd-tolichowki", "₹1,115.20", "chanterelle", "waits for owner"),
    ("payout.reconcile", "hyd-gachibowli", "—", "foxfire", "auto"),
    ("prep.set_quantities", "hyd-banjara", "596 portions", "chanterelle", "suggest"),
    ("credit.chase", "family · udhaar", "₹4,200.00", "agaric", "red line: never"),
    ("memory.read", "ratings → payouts", "139 / 139", "blewit", "evidence"),
]


def type_page(p):
    tvar = p.get("tvar", "normal")
    rows = "".join(
        f'<div class="row"><span class="k">{a}</span><span class="b">{b}</span><span class="num">{c}</span>'
        f'<span class="st"><i style="background:var(--{s})"></i>{t}</span></div>' for a, b, c, s, t in UI_ROWS)
    why = "".join(f"<li>{w}</li>" for w in p["why"])
    mark = mark_svg("thread", "var(--loam-8)", "var(--foxfire)", size=56)
    return HEAD + f"""
<style>
body {{ width:1600px; height:1000px; background:var(--loam-0); color:var(--loam-8); padding:56px 64px;
  font-family:"{p['text']}"; font-variation-settings:{tvar}; display:grid; grid-template-columns: 1fr 480px; grid-template-rows:auto 1fr auto; column-gap:72px; }}
.mono {{ font-family:"{p['mono']}"; }}
.disp {{ font-family:"{p['display']}"; font-variation-settings:{p['dvar']}; font-weight:{p['dw']}; letter-spacing:{p['dtrack']}; }}
header {{ grid-column:1/-1; display:flex; justify-content:space-between; align-items:baseline; border-bottom:1px solid var(--loam-4); padding-bottom:20px; margin-bottom:44px; }}
.eyebrow {{ font-family:"{p['mono']}"; font-size:12px; letter-spacing:.08em; text-transform:uppercase; color:var(--loam-6); }}
header h1 {{ font-size:28px; font-weight:600; letter-spacing:-.01em; }}
header h1 span {{ color:var(--loam-6); font-weight:400; }}
.hero {{ font-size:132px; line-height:.92; }}
.hero em {{ font-style:normal; color:var(--foxfire); }}
.sub {{ font-size:52px; line-height:1; margin-top:28px; color:var(--loam-7); }}
.alpha {{ font-size:30px; line-height:1.25; margin-top:40px; color:var(--loam-6); letter-spacing:0; }}
.side p {{ font-size:16px; line-height:25px; color:var(--loam-7); max-width:440px; }}
.side p + p {{ margin-top:12px; font-size:14px; line-height:21px; color:var(--loam-6); }}
.ui {{ margin-top:28px; border:1px solid var(--loam-4); border-radius:8px; background:var(--loam-1); }}
.ui .hd {{ display:flex; justify-content:space-between; padding:10px 14px; border-bottom:1px solid var(--loam-3); }}
.ui .hd b {{ font-size:13px; font-weight:600; }}
.row {{ display:grid; grid-template-columns: 1.25fr 1fr auto; grid-template-rows:auto auto; padding:9px 14px; border-top:1px solid var(--loam-2); font-size:13px; column-gap:12px; }}
.row:first-of-type {{ border-top:0; }}
.row .k {{ font-family:"{p['mono']}"; font-size:12px; color:var(--loam-8); }}
.row .b {{ color:var(--loam-6); }}
.row .num {{ font-family:"{p['mono']}"; font-size:12px; text-align:right; font-variant-numeric:tabular-nums; }}
.row .st {{ grid-column:1/-1; font-size:12px; color:var(--loam-6); margin-top:3px; display:flex; align-items:center; gap:7px; }}
.row .st i {{ width:6px; height:6px; border-radius:3px; display:inline-block; }}
.monos {{ margin-top:22px; font-family:"{p['mono']}"; font-size:12px; line-height:20px; color:var(--loam-6); }}
.monos b {{ color:var(--loam-8); font-weight:500; }}
footer {{ grid-column:1/-1; display:flex; gap:56px; align-items:flex-end; border-top:1px solid var(--loam-4); padding-top:24px; }}
.wm {{ display:flex; align-items:center; gap:14px; }}
.wm span {{ font-size:54px; line-height:1; }}
footer ul {{ font-size:14px; line-height:21px; color:var(--loam-7); padding-left:18px; max-width:860px; }}
footer ul li:last-child {{ color:var(--chanterelle); }}
</style>
<header><h1>{p['n']} · {p['name']} <span>— {p['verdict']}</span></h1>
<div class="eyebrow">{p['display']} / {p['text']} / {p['mono']}</div></header>
<main>
  <div class="eyebrow" style="margin-bottom:22px">Display · {p['display']}</div>
  <div class="disp hero">Your new hire<br>is a <em>fungus.</em></div>
  <div class="disp sub">Say no twice and it takes the hint.</div>
  <div class="disp alpha">Aa Bb Cc Gg Kk Mm Qq Rr Ss Yy &amp; 0123456789 ₹2,641</div>
</main>
<aside class="side">
  <div class="eyebrow" style="margin-bottom:14px">Text · {p['text']} 16/25 and 14/21</div>
  <p>Mycelium joins the business as one cell and grows to fit it. When a job gets too big it splits, and it logs why. Every decision links to the exact memories it used.</p>
  <p>The simulator is 11–17% off on held-out demand and wins 56% of paired days against a 60% bar, so it stays in shadow. Synthetic data.</p>
  <div class="ui"><div class="hd"><b>Decisions</b><span class="eyebrow">synthetic week</span></div>{rows}</div>
  <div class="monos">Mono · {p['mono']}<br><b>dec_01JG7K2M9Q</b> · 22 Dec 01:48:48 IST<br>tokens 91 · +0.17% · cost est. $0.0004<br>0O 1lI 5S 8B {{ }} → ≥ ≠</div>
</aside>
<footer><div class="wm">{mark}<span class="disp">mycelium</span></div><ul>{why}</ul>
<div class="eyebrow" style="margin-left:auto;max-width:260px;text-align:right;line-height:1.6">{p['lic']}</div></footer>
"""


def main():
    for i, p in enumerate(PAIRINGS, 1):
        (HERE / f"type-{i}.html").write_text(type_page(p))
    print("ok")


if __name__ == "__main__":
    main()
