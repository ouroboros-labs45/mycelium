#!/usr/bin/env bash
# Render a markdown doc to a clean A4 PDF: scripts/render-pdf.sh docs/bwb-r1.md out/bwb-r1.pdf
# Markdown -> HTML via GitHub's GFM renderer (the repo is private on GitHub already), then Chromium prints it.
# [verify] placeholders are highlighted in yellow so they can't be missed.
set -euo pipefail
cd "$(dirname "$0")/.."
src=${1:-docs/bwb-r1.md}; dst=${2:-out/bwb-r1.pdf}; work=out/pdf; mkdir -p "$work" "$(dirname "$dst")"
gh api -X POST /markdown -f mode=gfm -F text=@"$src" > "$work/body.html"
python3 - "$work/body.html" "$work/page.html" "$(head -1 "$src" | sed 's/^# *//')" <<'PY'
import sys, html
body, out, title = open(sys.argv[1]).read(), sys.argv[2], sys.argv[3]
body = body.replace('[verify]', '<mark class="verify">[verify]</mark>')
css = '''body{font:11pt/1.5 -apple-system,"Segoe UI",Helvetica,Arial,sans-serif;color:#1f2328;max-width:760px;margin:0 auto}
h1{font-size:20pt;border-bottom:2px solid #0b6e4f;padding-bottom:4px}h2{font-size:14pt;color:#0b6e4f;margin-top:18px}h3{font-size:12pt}
table{border-collapse:collapse;width:100%;font-size:9.5pt;margin:8px 0}th,td{border:1px solid #d0d7de;padding:4px 6px;vertical-align:top}th{background:#f3f6f4}
pre{background:#f6f8fa;padding:8px;font-size:7.5pt;line-height:1.25;white-space:pre;overflow:hidden;page-break-inside:avoid}code{font-size:9pt}
mark.verify{background:#ffe066;color:#7a4b00;font-weight:600;padding:0 3px;border-radius:3px}a{color:#0b6e4f}.markdown-heading a.anchor{display:none}'''
open(out, 'w').write(f'<!doctype html><meta charset="utf-8"><title>{html.escape(title)}</title><style>{css}</style>{body}')
PY
(cd ui && node scripts/print-pdf.mjs "../$work/page.html" "../$dst")
echo "wrote $dst ($(grep -o '\[verify\]' "$src" | wc -l) [verify] placeholders left)"
