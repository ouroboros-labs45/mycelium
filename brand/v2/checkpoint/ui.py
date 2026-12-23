"""Checkpoint UI screens (palette dark, Mona Sans + Monaspace Neon) -> ui-{1,2,3}.html.
Values come from the app/docs (seed company.json, deck screenshot 3min-09, docs/video-scripts.md); unknown amounts are '—'.
    .venv-brand/bin/python brand/v2/checkpoint/ui.py
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "logo"))
from marks import mark_svg  # noqa: E402

CSS = """
body { width:1440px; height:900px; background:var(--loam-0); color:var(--loam-8); font-family:"Mona Sans"; font-size:13px;
  line-height:20px; display:flex; flex-direction:column; overflow:hidden; }
.mono { font-family:"Monaspace Neon"; font-size:12px; }
.num { font-variant-numeric:tabular-nums; }
.sec { color:var(--loam-6); } .faint { color:var(--loam-5); } .body { color:var(--loam-7); }
.lbl { font-family:"Monaspace Neon"; font-size:11px; letter-spacing:.06em; text-transform:uppercase; color:var(--loam-6); }
.top { height:48px; display:flex; align-items:center; gap:12px; padding:0 20px; border-bottom:1px solid var(--loam-3); flex:none; }
.top b { font-weight:600; } .top .sep { width:1px; height:16px; background:var(--loam-4); }
.sp { flex:1; }
.dot { width:6px; height:6px; border-radius:3px; display:inline-block; flex:none; }
.d-fox { background:var(--foxfire); } .d-amb { background:var(--chanterelle); } .d-red { background:var(--agaric); }
.d-lil { background:var(--blewit); } .d-mut { background:var(--loam-5); }
.t-fox { color:var(--foxfire); } .t-amb { color:var(--chanterelle); } .t-red { color:var(--agaric); } .t-lil { color:var(--blewit); }
.st { display:inline-flex; align-items:center; gap:8px; white-space:nowrap; }
.tabs { display:flex; gap:24px; padding:0 20px; border-bottom:1px solid var(--loam-3); flex:none; }
.tabs span { padding:12px 0 11px; color:var(--loam-6); } .tabs .on { color:var(--loam-8); box-shadow:inset 0 -2px 0 var(--foxfire); }
.tabs .r { margin-left:auto; display:flex; gap:8px; align-items:center; }
.btn { height:28px; padding:0 12px; border-radius:6px; font-size:13px; font-weight:500; display:inline-flex; align-items:center; gap:6px; white-space:nowrap; }
.btn.p { background:var(--loam-8); color:var(--loam-0); } .btn.s { border:1px solid var(--loam-4); color:var(--loam-8); }
.btn.g { color:var(--loam-6); } .btn.lg { height:32px; padding:0 14px; }
.main { flex:1; display:grid; gap:16px; padding:16px 20px 20px; min-height:0; }
.panel { background:var(--loam-1); border:1px solid var(--loam-3); border-radius:8px; display:flex; flex-direction:column; min-height:0; overflow:hidden; }
.ph { height:44px; display:flex; align-items:center; gap:10px; padding:0 16px; border-bottom:1px solid var(--loam-3); flex:none; }
.ph b { font-weight:600; font-size:13px; }
table { width:100%; border-collapse:collapse; }
th { text-align:left; font-weight:500; font-size:12px; color:var(--loam-6); height:36px; padding:0 12px; border-bottom:1px solid var(--loam-3); white-space:nowrap; }
td { height:40px; padding:0 12px; border-bottom:1px solid var(--loam-2); color:var(--loam-7); white-space:nowrap; }
th:first-child, td:first-child { padding-left:16px; } th:last-child, td:last-child { padding-right:16px; }
tr.sel td { background:var(--loam-3); color:var(--loam-8); } tr.sel td:first-child { box-shadow:inset 2px 0 0 var(--foxfire); }
td.mono { color:var(--loam-8); } .r { text-align:right; }
.kpis { display:grid; grid-template-columns:repeat(4,1fr); }
.kpi { padding:14px 16px; border-right:1px solid var(--loam-3); } .kpi:last-child { border-right:0; }
.kpi .n { font-size:24px; line-height:32px; font-weight:600; letter-spacing:-.02em; margin-top:4px; font-variant-numeric:tabular-nums; }
.kpi .d { font-size:12px; color:var(--loam-6); }
.dial { display:inline-grid; grid-template-columns:repeat(3,auto); border:1px solid var(--loam-4); border-radius:6px; overflow:hidden; }
.dial span { font-family:"Monaspace Neon"; font-size:10.5px; letter-spacing:.04em; padding:0 8px; height:22px; display:flex; align-items:center; color:var(--loam-5); }
.dial span + span { border-left:1px solid var(--loam-4); } .dial .on { color:var(--loam-0); background:var(--loam-8); }
.dial.lock span, .dial.lock .on { background:transparent; color:var(--loam-5); }
.dial.lock { border-style:dashed; }
.lockwrap { display:inline-flex; align-items:center; gap:8px; }
.lockwrap .hl { font-size:12px; color:var(--agaric); white-space:nowrap; }
.kv { display:grid; grid-template-columns:120px 1fr; row-gap:8px; column-gap:12px; }
.kv dt { color:var(--loam-6); } .kv dd { margin:0; color:var(--loam-8); }
.synth { font-family:"Monaspace Neon"; font-size:11px; letter-spacing:.06em; color:var(--loam-6); border:1px solid var(--loam-4); border-radius:6px; padding:2px 8px; }
"""

HEAD = '<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="cp.css"><style>' + CSS + "</style>"


def chrome(active):
    mark = mark_svg("thread", "var(--loam-8)", "var(--foxfire)", size=20)
    tabs = "".join(f'<span class="{"on" if t == active else ""}">{t}</span>'
                   for t in ["Decisions", "Org", "Memory", "Evolution", "Forecast"])
    return f"""<div class="top">{mark}<b style="font-size:14px;letter-spacing:-.01em">mycelium</b><span class="sep"></span>
<b>Dum &amp; Co. Biryani</b><span class="sec">5 outlets · Hyderabad 4, Dubai 1</span><span class="sp"></span>
<span class="mono sec">sim 22 Dec 23:53 IST</span><span class="st sec"><i class="dot d-fox"></i>running</span><span class="synth">SYNTHETIC DATA</span></div>
<div class="tabs">{tabs}<div class="r"><span class="btn g">Replay</span><span class="btn s">Export why</span></div></div>"""


# ledger rows: (time, capability, cell, branch, amount, dial, dial_lock, dot, status)
LEDGER = [
    ("23:53", "payout.raise_dispute", "Payout Reconciler", "zomato · order 0256", "₹686.00", "APPROVE", False, "amb", "Waiting on owner"),
    ("23:53", "payout.raise_dispute", "Payout Reconciler", "hyd-tolichowki", "₹811.70", "APPROVE", False, "amb", "Waiting on owner"),
    ("23:53", "payout.raise_dispute", "Payout Reconciler", "hyd-gachibowli", "₹758.38", "APPROVE", False, "amb", "Waiting on owner"),
    ("23:53", "payout.reconcile", "Payout Reconciler", "hyd-gachibowli", "—", "AUTO", False, "fox", "Executed"),
    ("23:53", "payout.reconcile", "Payout Reconciler", "hyd-banjara", "—", "AUTO", False, "fox", "Executed"),
    ("23:53", "payout.reconcile", "Payout Reconciler", "hyd-kondapur", "—", "AUTO", False, "fox", "Executed"),
    ("23:40", "prep.set_quantities", "Prep Forecaster", "hyd-banjara", "—", "SUGGEST", False, "mut", "Suggested · shadow"),
    ("23:35", "udhaar.send_reminder", "Udhaar", "client tagged family", "—", "APPROVE", True, "red", "Human only"),
    ("23:35", "cell.split", "Procurement Haggler", "dept:procurement", "—", "—", False, "lil", "Applied · reversible"),
    ("23:20", "ratings.report", "Ratings Sleuth", "dept:customer", "—", "AUTO", False, "fox", "Memory written"),
]


def dial(level, lock=False, label=True):
    # human-only capabilities: the dial is locked, nothing lit, labelled in the red-line colour
    segs = "".join(f'<span class="{"on" if s == level and not lock else ""}">{s}</span>' for s in ["SUGGEST", "APPROVE", "AUTO"])
    if lock and not label:
        return f'<span class="dial lock">{segs}</span>'
    if lock:
        return f'<span class="lockwrap"><span class="dial lock">{segs}</span><span class="hl">human only</span></span>'
    return f'<span class="dial">{segs}</span>'


def ledger_rows(sel=0, compact=False):
    out = []
    for i, (t, cap, cell, br, amt, lv, lock, dot, st) in enumerate(LEDGER):
        dl = dial(lv, lock, label=False) if lv != "—" else '<span class="faint mono">—</span>'
        cells = [f'<td class="mono sec">{t}</td>', f'<td class="mono">{cap}</td>']
        if not compact:
            cells += [f"<td>{cell}</td>", f'<td class="sec">{br}</td>']
        else:
            cells += [f'<td class="sec">{br}</td>']
        cells += [f'<td class="mono r num">{amt}</td>']
        if not compact:
            cells += [f"<td>{dl}</td>"]
        red = ' style="color:var(--agaric)"' if lock else ''
        cells += [f'<td><span class="st"{red}><i class="dot d-{dot}"></i>{st}</span></td>']
        out.append(f'<tr{" class=sel" if i == sel else ""}>{"".join(cells)}</tr>')
    return "".join(out)


def timeline():
    # 24h strip, 4 lanes, thin ticks; events at sim minutes
    lanes = [("Payouts", "fox", [30, 95, 180, 300, 420, 610, 700, 820, 1000, 1180, 1290, 1433]),
             ("Kitchen", "mut", [360, 720, 1080, 1420]),
             ("Customer", "lil", [140, 515, 900, 1400]),
             ("Owner", "amb", [1433])]
    W = 1240
    rows = []
    for i, (name, c, ev) in enumerate(lanes):
        y = 14 + i * 22
        rows.append(f'<text x="0" y="{y + 4}" font-size="11" fill="var(--loam-6)" font-family="Mona Sans">{name}</text>')
        rows.append(f'<line x1="72" y1="{y}" x2="{72 + W}" y2="{y}" stroke="var(--loam-3)" stroke-width="1"/>')
        for m in ev:
            x = 72 + m / 1440 * W
            rows.append(f'<circle cx="{x:.1f}" cy="{y}" r="3" fill="var(--{ {"fox": "foxfire", "mut": "loam-5", "lil": "blewit", "amb": "chanterelle"}[c] })"/>')
    for h in range(0, 25, 3):
        x = 72 + h / 24 * W
        rows.append(f'<text x="{x:.1f}" y="104" font-size="10.5" fill="var(--loam-5)" text-anchor="middle" font-family="Monaspace Neon">{h:02d}:00</text>')
    x = 72 + 1433 / 1440 * W
    rows.append(f'<line x1="{x:.1f}" y1="2" x2="{x:.1f}" y2="90" stroke="var(--loam-8)" stroke-width="1"/>')
    return f'<svg width="100%" height="110" viewBox="0 0 {W + 100} 110">{"".join(rows)}</svg>'


def screen_dashboard():
    dials = [("payout.reconcile", "AUTO", False, "Payout Reconciler"), ("payout.raise_dispute", "APPROVE", False, "Payout Reconciler"),
             ("prep.set_quantities", "SUGGEST", False, "Prep Forecaster"), ("udhaar.send_reminder", "APPROVE", True, "Udhaar · <span style=\"color:var(--agaric)\">human only</span> for family")]
    drows = "".join(
        f'<div style="display:flex;align-items:center;justify-content:space-between;padding:10px 16px;border-bottom:1px solid var(--loam-2);gap:12px">'
        f'<div style="min-width:0"><div class="mono">{c}</div><div class="sec" style="font-size:12px">{w}</div></div>{dial(l, k, label=False)}</div>' for c, l, k, w in dials)
    return HEAD + chrome("Decisions") + f"""
<div class="main" style="grid-template-columns: 1fr 420px; grid-template-rows: auto auto 1fr;">
  <div class="panel" style="grid-column:1/-1"><div class="kpis">
    <div class="kpi"><div class="lbl">Short payouts found</div><div class="n">139 / 139</div><div class="d">shared memory · 115 / 139 private · synthetic, 12 wks</div></div>
    <div class="kpi"><div class="lbl">Drafted disputes</div><div class="n">₹2,641</div><div class="d">demo week · each linked to its evidence</div></div>
    <div class="kpi"><div class="lbl">Cost of sharing memory</div><div class="n">+0.17%</div><div class="d">estimated tokens, demo week · no saving claimed</div></div>
    <div class="kpi"><div class="lbl">World engine</div><div class="n">56% <span class="sec" style="font-size:15px;font-weight:500">/ 60%</span></div><div class="d"><span class="st"><i class="dot d-mut"></i>below the bar, stays in shadow</span></div></div>
  </div></div>
  <div class="panel" style="grid-column:1/-1"><div class="ph"><b>Timeline</b><span class="sec">22 Dec · sim day</span><span class="sp"></span>
    <span class="st sec"><i class="dot d-fox"></i>acted</span><span class="st sec"><i class="dot d-amb"></i>needs owner</span><span class="st sec"><i class="dot d-lil"></i>memory</span></div>
    <div style="padding:12px 16px 6px">{timeline()}</div></div>
  <div class="panel"><div class="ph"><b>Ledger</b><span class="sec">every decision, with its dial and verdict</span><span class="sp"></span><span class="btn g">Filter</span></div>
    <table><tr><th>Time</th><th>Capability</th><th>Cell</th><th>Subject</th><th class="r">Amount</th><th>Dial</th><th>Status</th></tr>{ledger_rows(sel=0)}</table></div>
  <div class="panel"><div class="ph"><b>Autonomy</b><span class="sec">two rejections drop a step</span></div>{drows}
    <div style="padding:14px 16px" class="sec">Human-touch lines are enforced in code. <span class="t-red">Udhaar never chases a client tagged family</span>; the owner calls them.</div>
    <div style="margin-top:auto;padding:12px 16px;border-top:1px solid var(--loam-3);display:flex;gap:8px"><span class="btn p">Review 3 waiting</span><span class="btn g">History</span></div></div>
</div>"""


def screen_org():
    # nodes: id -> (x, y, w, name, sub, dot, extra_style)
    W = 112
    xs = [12 + i * (W + 14) for i in range(7)]
    N = {
        "orch": (xs[3], 40, W, "Orchestrator", "global", "fox", ""),
        "pay": (xs[0], 190, W, "Payout Reconciler", "dept:finance", "amb", ""),
        "rat": (xs[1], 190, W, "Ratings Sleuth", "dept:customer", "fox", ""),
        "prep": (xs[2], 190, W, "Prep Forecaster", "dept:kitchen", "mut", ""),
        "proc": (xs[3], 190, W, "Procurement Haggler", "dept head", "lil", "border-color:var(--blewit)"),
        "cou": (xs[4], 190, W, "Council", "dept:finance", "mut", ""),
        "udh": (xs[5], 190, W, "Udhaar", "dept:finance", "red", ""),
        "dxb": (xs[6], 190, W, "Dubai Compliance", "UAE · karama", "fox", ""),
        "meat": (xs[3] - 66, 380, W, "Procurement · meat", "29 tasks", "fox", "border-color:var(--foxfire)"),
        "stap": (xs[3] + 66, 380, W, "Procurement · staples", "24 tasks", "fox", "border-color:var(--foxfire)"),
    }
    H = 76

    def bot(k):
        x, y, w, *_ = N[k]
        return x + w / 2, y + H

    def topc(k):
        x, y, w, *_ = N[k]
        return x + w / 2, y

    def elbow(a, b, mid, r=8):
        (x1, y1), (x2, y2) = a, b
        if abs(x1 - x2) < 0.5:
            return f"M{x1} {y1} V{y2}"
        s = 1 if x2 > x1 else -1
        return (f"M{x1} {y1} V{mid - r} Q{x1} {mid} {x1 + s * r} {mid} H{x2 - s * r} Q{x2} {mid} {x2} {mid + r} V{y2}")

    lines = [elbow(bot("orch"), topc(k), 152) for k in ["pay", "rat", "prep", "proc", "cou", "udh", "dxb"]]
    split = [elbow(bot("proc"), topc(k), 324) for k in ["meat", "stap"]]
    px, py = bot("rat"); qx, qy = bot("pay")
    mem = f"M{px} {py} V{py + 26} Q{px} {py + 34} {px - 8} {py + 34} H{qx + 8} Q{qx} {py + 34} {qx} {py + 26} V{qy}"
    svg = (f'<svg style="position:absolute;inset:0" width="900" height="480">'
           + "".join(f'<path d="{d}" fill="none" stroke="var(--loam-4)" stroke-width="1"/>' for d in lines)
           + "".join(f'<path d="{d}" fill="none" stroke="var(--foxfire)" stroke-width="1"/>' for d in split)
           + f'<path d="{mem}" fill="none" stroke="var(--blewit)" stroke-width="1" stroke-dasharray="3 3"/>'
           + f'<text x="{(px + qx) / 2}" y="{py + 50}" text-anchor="middle" font-size="11" fill="var(--blewit)" font-family="Mona Sans">memory read · rider issue</text>'
           + "</svg>")
    nodes = "".join(
        f'<div style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{H}px;background:var(--loam-1);border:1px solid var(--loam-4);'
        f'border-radius:6px;padding:8px 10px;{ex}"><div style="display:flex;gap:7px;align-items:baseline;font-weight:500;font-size:12.5px;line-height:16px">'
        f'<i class="dot d-{d}"></i><span>{n}</span></div>'
        f'<div class="mono sec" style="font-size:10.5px;margin-top:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{s}</div></div>'
        for x, y, w, n, s, d, ex in N.values())
    # UAE partition box around Dubai
    dx = N["dxb"][0]
    uae = (f'<div style="position:absolute;left:{dx - 8}px;top:176px;width:{W + 16}px;height:{H + 48}px;border:1px dashed var(--loam-4);border-radius:8px"></div>'
           f'<div class="lbl" style="position:absolute;left:{dx - 2}px;top:{176 + H + 26}px;font-size:10px">UAE residency</div>')
    checks = [("tasks in window", "53", "40"), ("top-2 cluster share", "0.453", "0.30"), ("sustained, previous window", "0.429", "0.30"),
              ("quality drop, worst cluster", "0.379", "0.15"), ("org tokens/day after", "3,438.6", "20,00,000"),
              ("gain per cost", "2.51", "1.5"), ("active cells after", "10", "12"), ("windows since last restructure", "99", "2")]
    crow = "".join(f'<tr><td><span class="st"><i class="dot d-fox"></i>{n}</span></td><td class="mono r num">{v}</td><td class="mono r num sec">{t}</td></tr>' for n, v, t in checks)
    ba = [("Procurement Haggler", "split", "53 → —", "21% → —", "$0.03 → —"),
          ("Procurement · meat", "new", "— → 29", "— → 0%", "— → $0.02"),
          ("Procurement · staples", "new", "— → 24", "— → 0%", "— → $0.02")]
    barow = "".join(f'<tr><td>{a} <span class="sec">· {b}</span></td><td class="mono r num">{c}</td><td class="mono r num">{d}</td><td class="mono r num">{e}</td></tr>' for a, b, c, d, e in ba)
    return HEAD + chrome("Org") + f"""
<div class="main" style="grid-template-columns: 932px 1fr;">
  <div class="panel"><div class="ph"><b>Org</b><span class="sec">10 cells · 5 partitions</span><span class="sp"></span>
    <span class="st sec"><i class="dot d-fox"></i>acting</span><span class="st sec"><i class="dot d-amb"></i>waiting on owner</span><span class="st sec"><i class="dot d-red"></i>red line hit</span><span class="st sec"><i class="dot d-lil"></i>changed</span></div>
    <div style="position:relative;height:480px;margin:40px 16px 0">{svg}{uae}{nodes}</div>
    <div style="margin-top:auto;border-top:1px solid var(--loam-3);padding:12px 16px;display:flex;gap:24px" class="sec">
      <span>Active cells <span class="mono t-fox">8 → 10</span></span><span>Org tokens/day <span class="mono" style="color:var(--loam-8)">2,750.9 → 3,172</span></span><span class="sp"></span><span class="mono">evo_73a6301cd9144c23ba48</span></div></div>
  <div class="panel"><div class="ph"><i class="dot d-lil"></i><b>Split</b><span class="mono sec">split.v1</span><span class="sp"></span><span class="btn s">Revert</span></div>
    <div style="padding:14px 16px;border-bottom:1px solid var(--loam-3)" class="body">Procurement Haggler's work pulled two ways, meat and staples, for two weeks running, and the owner kept overriding one side. It split into two specialists. All 8 checks passed.</div>
    <table><tr><th>Check</th><th class="r">Value</th><th class="r">Threshold</th></tr>{crow}</table>
    <div class="lbl" style="padding:16px 16px 4px">Before → after</div>
    <table><tr><th>Cell</th><th class="r">Tasks</th><th class="r">Override</th><th class="r">Cost/day</th></tr>{barow}</table>
    <div style="margin-top:auto;padding:12px 16px;border-top:1px solid var(--loam-3)" class="sec">Evidence: 11 decisions</div></div>
</div>"""


def screen_detail():
    ev = [("lil", "Learned from another cell", "Ratings Sleuth · memory from support tickets", "Cause recorded: rider issue. The order rows don't say why it was refunded; the support ticket does."),
          ("fox", "Terms relied on", "Meko KB · zomato · clause platform-fault-refunds", "The platform-terms clause this claim relies on, cited by id."),
          ("mut", "Order row", "zomato · order 0256 · payout statement", "Refunded, with no reason given in the order rows.")]
    evr = "".join(
        f'<div style="display:grid;grid-template-columns:14px 1fr;column-gap:10px;padding:12px 16px;border-top:1px solid var(--loam-2)">'
        f'<i class="dot d-{d}" style="margin-top:7px"></i><div><div style="font-weight:500">{h}</div><div class="mono sec" style="font-size:11px">{s}</div>'
        f'<div class="body" style="margin-top:4px">{b}</div></div></div>' for d, h, s, b in ev)
    return HEAD + chrome("Decisions") + f"""
<div class="main" style="grid-template-columns: 1fr 560px;">
  <div class="panel"><div class="ph"><b>Ledger</b><span class="sec">payouts · 22 Dec</span></div>
    <table><tr><th>Time</th><th>Capability</th><th>Subject</th><th class="r">Amount</th><th>Status</th></tr>{ledger_rows(sel=0, compact=True)}</table></div>
  <div class="panel" style="box-shadow:var(--overlay, 0 0 0 transparent)">
    <div class="ph"><i class="dot d-amb"></i><b>Dispute draft</b><span class="mono sec">payout.raise_dispute</span><span class="sp"></span><span class="btn g">Close</span></div>
    <div style="padding:16px">
      <div style="display:flex;align-items:baseline;gap:12px"><span style="font-size:32px;line-height:40px;font-weight:600;letter-spacing:-.02em" class="num">₹686.00</span><span class="sec">drafted claim · Zomato order 0256</span></div>
      <div class="body" style="margin-top:8px">The outlet was charged for a refund the rider caused. The Reconciler read the Ratings Sleuth's memory of the support ticket and drafted the claim.</div>
    </div>
    <dl class="kv" style="padding:0 16px 16px">
      <dt>Cell</dt><dd>Payout Reconciler <span class="sec">· dept:finance</span></dd>
      <dt>Dial</dt><dd>{dial("APPROVE")}</dd>
      <dt>Policy</dt><dd><span class="st"><i class="dot d-amb"></i>require approval</span> <span class="sec">· external-facing · reversible</span></dd>
      <dt>Without sharing</dt><dd class="sec">With private memory, this claim is never made.</dd>
    </dl>
    <div class="lbl" style="padding:4px 16px 8px">Evidence · 3</div>{evr}
    <div style="margin-top:auto;padding:12px 16px;border-top:1px solid var(--loam-3);display:flex;gap:8px;align-items:center">
      <span class="btn p lg">Approve and send</span><span class="btn s lg">Edit draft</span><span class="btn g lg">Reject</span><span class="sp"></span><span class="btn g">Export why</span></div>
  </div>
</div>"""


def main():
    for i, f in enumerate([screen_dashboard, screen_org, screen_detail], 1):
        (HERE / f"ui-{i}.html").write_text(f())
    print("ok")


if __name__ == "__main__":
    main()
