"""Render the dashboard target for the implementer: brand/v2/ui-mock.html (dark) and ui-mock-light.html.

Reuses the checkpoint screens (brand/v2/checkpoint/ui.py) but rewrites every colour and font to the
semantic tokens in brand/v2/tokens.css, so the mock proves the tokens are complete: the light file is
the same markup with data-theme="light" and nothing else.

    .venv-brand/bin/python brand/v2/mock.py
    cd brand && node tools/shot.mjs v2/ui-mock.html v2/ui-mock.png --w 1440 --h 900 --wait 500
"""
import importlib.util
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("cp_ui", HERE / "checkpoint" / "ui.py")
ui = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ui)  # the checkpoint screens (not the repo's ui/ app)

# the base reset the app's styles.css carries (ui-spec.md §9); cp.css held it for the checkpoint
BASE = ("*{box-sizing:border-box;margin:0}"
        "body{-webkit-font-smoothing:antialiased;text-rendering:geometricPrecision}")

# order matters: the specific (border / fill) cases first, then the generic primitive → role mapping
MAP = [
    (r"solid var\(--loam-2\)", "solid var(--color-border-subtle)"),
    (r"(solid|dashed) var\(--loam-3\)", r"\1 var(--color-border)"),
    (r"(solid|dashed) var\(--loam-4\)", r"\1 var(--color-border-strong)"),
    (r"background:var\(--loam-8\)", "background:var(--color-primary-bg)"),
    (r"color:var\(--loam-0\)", "color:var(--color-primary-fg)"),
    (r"var\(--loam-0\)", "var(--color-bg)"),
    (r"var\(--loam-1\)", "var(--color-panel)"),
    (r"var\(--loam-2\)", "var(--color-raised)"),
    (r"var\(--loam-3\)", "var(--color-selected)"),
    (r"var\(--loam-4\)", "var(--color-border-strong)"),
    (r"var\(--loam-5\)", "var(--color-text-faint)"),
    (r"var\(--loam-6\)", "var(--color-text-secondary)"),
    (r"var\(--loam-7\)", "var(--color-text-body)"),
    (r"var\(--loam-8\)", "var(--color-text)"),
    (r"var\(--foxfire\)", "var(--color-accent)"),
    (r"var\(--chanterelle\)", "var(--color-wait)"),
    (r"var\(--agaric\)", "var(--color-redline)"),
    (r"var\(--blewit\)", "var(--color-memory)"),
    (r'font-family:\s*"Mona Sans"', "font-family:var(--font-sans)"),
    (r'font-family:\s*"Monaspace Neon"', "font-family:var(--font-mono)"),
    (r'<link rel="stylesheet" href="cp.css">',
     '<link rel="stylesheet" href="tokens.css"><style>' + BASE + '</style>'),
]


# the mock follows the spec's information architecture (ui-spec.md §8), not the checkpoint's draft tabs
IA = [
    ('<span class="">Evolution</span>', ""),
    ('<span class="on">Evolution</span>', ""),
    ('<span class="">Forecast</span>', '<span class="">Forecast</span><span class="">Council</span>'),
    ('<span class="btn g">Replay</span><span class="btn s">Export why</span>',
     '<a class="btn g">Replay</a><a class="btn g">Load synthetic week</a>'
     '<a class="btn s">Run the story</a><a class="btn p">Run weekly reconciliation</a>'),
]


def tokenise(html: str, theme: str) -> str:
    for a, b in IA:
        html = html.replace(a, b)
    for a, b in MAP:
        html = re.sub(a, b, html)
    left = re.findall(r"var\(--(?:loam|paper|ink|foxfire|chanterelle|agaric|blewit)[\w-]*\)|#[0-9a-fA-F]{6}\b", html)
    assert not left, f"primitive colours left in mock: {sorted(set(left))[:8]}"
    if theme == "light":
        html = html.replace("<!doctype html>", '<!doctype html><html data-theme="light">', 1)
    return html


def main():
    screens = {"": ui.screen_dashboard, "-org": ui.screen_org, "-detail": ui.screen_detail}
    for suffix, f in screens.items():
        (HERE / f"ui-mock{suffix}.html").write_text(tokenise(f(), "dark"))
    (HERE / "ui-mock-light.html").write_text(tokenise(ui.screen_dashboard(), "light"))
    print("ok")


if __name__ == "__main__":
    main()
