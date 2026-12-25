"""Stress test for the PRIVATE release copy only (127.0.0.1). Real routes. Stdlib only.
usage: python scripts/stress_v2.py ITEM [--base http://127.0.0.1:8796] [--minutes N]
ITEM: reads | copies | race | restart | bad | soak
Many visitors are simulated with a distinct X-Forwarded-For per visitor (the app trusts it, like the tunnel's header).
Safety: refuses non-private hosts; aborts at once when MemAvailable < 2 GB. Prints one markdown table row per measurement."""
import os, argparse, concurrent.futures as cf, ipaddress, json, random, statistics, subprocess, sys, threading, time, urllib.error, urllib.parse, urllib.request

UNIT = "mycelium-private-copy"
BAD = ("Traceback", 'File "/', "sqlite3.", "Exception:", "NoneType", "KeyError", "TypeError", "AttributeError")
ABORT = threading.Event()

def guard(url):
    h = urllib.parse.urlparse(url).hostname or ""
    if "trycloudflare" in url or h == "localhost": return
    if not ipaddress.ip_address(h).is_loopback: sys.exit("REFUSED: not a private/loopback address")

def avail_mb():
    for l in open("/proc/meminfo"):
        if l.startswith("MemAvailable"): return int(l.split()[1]) / 1024

def watchdog():
    while not ABORT.is_set():
        if avail_mb() < 2048: print("ABORT: MemAvailable below 2 GB", file=sys.stderr); ABORT.set()
        time.sleep(2)

def pid():
    return int(subprocess.run(["systemctl", "--user", "show", "-p", "MainPID", "--value", UNIT], capture_output=True, text=True).stdout.strip() or 0)

def rss_mb(p):
    try:
        for l in open(f"/proc/{p}/status"):
            if l.startswith("VmRSS"): return int(l.split()[1]) / 1024
    except OSError: return None

class Peak(threading.Thread):
    def __init__(s, every=1.0): super().__init__(daemon=True); s.peak = 0; s.samples = []; s.stop = False; s.every = every
    def run(s):
        while not s.stop:
            m = rss_mb(pid())
            if m: s.peak = max(s.peak, m); s.samples.append((time.time(), m))
            time.sleep(s.every)

def req(method, url, body=None, raw=None, ip=None, timeout=30, headers=None):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    h = {"Content-Type": "application/json", "X-Forwarded-For": ip or "10.0.0.1", **(headers or {})}
    r = urllib.request.Request(url, data=data, method=method, headers=h); t = time.perf_counter()
    try:
        with urllib.request.urlopen(r, timeout=timeout) as x: txt, code = x.read().decode("utf-8", "replace"), x.status
    except urllib.error.HTTPError as e: txt, code = e.read().decode("utf-8", "replace"), e.code
    except Exception as e: return 0, str(e)[:200], (time.perf_counter() - t) * 1000
    return code, txt, (time.perf_counter() - t) * 1000

def row(label, ms, errs, note=""):
    if not ms: return f"| {label} | - | - | - | {errs} | {note} |"
    s = sorted(ms); return f"| {label} | {statistics.median(s):.0f} | {s[min(len(s)-1, int(len(s)*.95))]:.0f} | {s[-1]:.0f} | {errs} of {len(s)} | {note} |"

def ipof(i): return f"10.{(i >> 16) & 255}.{(i >> 8) & 255}.{i & 255}"
def jget(base, p, ip="10.9.9.9"):
    c, t, _ = req("GET", base + p, ip=ip)
    try: return json.loads(t)
    except Exception: return None
def pending(base, b, n):
    d = jget(base, f"/api/b/{b}/decisions?limit=1000") or []
    return [x["id"] for x in d if x.get("approval_status") == "pending"][:n]

def reads(a):
    base = a.base; out = []
    ids = {b: pending(base, b, 5) for b in ("biryani", "umrah")}
    def paths(b):
        p = ["/", f"/?b={b}", "/?view=details", "/api/businesses", f"/api/b/{b}/org", f"/api/b/{b}/decisions?limit=1000", f"/api/b/{b}/decisions?slim=1", f"/api/b/{b}/decisions?slim=1", f"/api/businesses/{b}/front", f"/api/businesses/{b}/shape-story", f"/api/b/{b}/costs"]
        return p + [f"/api/b/{b}/decisions/{i}/why" for i in ids[b]]
    for n in [int(x) for x in os.environ.get("LEVELS", "25,100,300").split(",")]:
        if ABORT.is_set(): out.append(f"| reads {n} | aborted: memory below 2 GB |"); break
        ms, errs, lock, stop = [], 0, threading.Lock(), time.time() + a.minutes * 60; pk = Peak(); pk.start(); first = []
        def visitor(i):
            nonlocal errs
            b = ("biryani", "umrah")[i % 2]; P = paths(b); ip = ipof(i + 1000)
            while time.time() < stop and not ABORT.is_set():
                c, t, d = req("GET", base + random.choice(P), ip=ip, timeout=60)
                with lock:
                    ms.append(d)
                    if c == 0 or c >= 500 or any(m in t for m in BAD):
                        errs += 1
                        if len(first) < 3: first.append((c, t[:100]))
                time.sleep(random.uniform(.5, 2.0))
        with cf.ThreadPoolExecutor(n) as ex: list(ex.map(visitor, range(n)))
        pk.stop = True; out.append(row(f"reads, {n} visitors at once, {a.minutes} min, half each business", ms, errs, f"peak {pk.peak:.0f} MB; {len(ms)/(a.minutes*60):.0f} req/s" + (f"; first errors {first}" if first else "")))
    return out

def copies(a):
    base = a.base; out = []; sids = []; ms = []; msgs = []
    for i in range(9):
        b = ("umrah", "biryani")[i % 2]; kind = "start" if (b == "umrah" and i % 4 == 0) else "grow"   # the split game exists only for umrah
        c, t, d = req("POST", f"{base}/api/sandbox/{b}/{kind}", {}, ip=ipof(5000 + i), timeout=120); ms.append(d)
        try: j = json.loads(t)
        except Exception: j = {}
        sid = (j.get("session") or {}).get("id") or j.get("id")
        if sid: sids.append(sid)
        msgs.append((i + 1, c, j.get("status"), (j.get("detail") or "")[:110], round(d)))
    last = msgs[-1]; ok = all(m[2] == "ok" for m in msgs[:8]) and last[2] == "busy" and "Traceback" not in last[3]
    c, _, d = req("GET", base + "/api/b/biryani/org", ip="10.9.9.9"); c2, _, d2 = req("GET", base + "/", ip="10.9.9.9")
    # a busy visitor still gets the recorded story
    c3, _, _ = req("GET", base + "/api/businesses/biryani/shape-story", ip="10.9.9.9")
    out.append(row("private copies: 8 places then a 9th", ms, sum(1 for m in msgs[:8] if m[2] != "ok"), f"places 1-8 {'all ok' if ok else 'CHECK'}; 9th: http {last[1]} status={last[2]} \"{last[3]}\"; site after: org {c}, page {c2}, recorded story {c3}"))
    for s in sids: req("DELETE", f"{base}/api/sandbox/{s}", ip="10.9.9.9")
    return out

def race(a):
    base = a.base; out = []
    for b in ("biryani", "umrah"):
        ids = pending(base, b, 12); lost = doubled = 0; ms = []; states = []
        for k, did in enumerate(ids):
            bar = threading.Barrier(2); res = {}
            def hit(kind, ip):
                bar.wait(); res[kind] = req("POST", f"{base}/api/b/{b}/decisions/{did}/{kind}", {"reason": "stress race"} if kind == "reject" else {}, ip=ip)
            th = [threading.Thread(target=hit, args=(kd, ipof(7000 + 2 * k + j))) for j, kd in enumerate(("approve", "reject"))]; [x.start() for x in th]; [x.join() for x in th]
            ms += [res[x][2] for x in res]; ok = [x for x in res if 200 <= res[x][0] < 300]
            st = ((jget(base, f"/api/b/{b}/decisions/{did}") or {}).get("decision") or {}).get("approval_status"); states.append(st)
            if len(ok) == 2: doubled += 1
            if not ok or st == "pending" or st is None: lost += 1
        out.append(row(f"approve + reject at the same moment, {b}, {len(ids)} decisions", ms, lost + doubled, f"lost {lost}, doubled {doubled} (want 0/0); final states {sorted(set(map(str, states)))}"))
    return out

def counts(base): return {b: len(jget(base, f"/api/b/{b}/decisions?limit=1000") or []) for b in ("biryani", "umrah")}

def restart(a):
    base = a.base; before = counts(base); stop = time.time() + 75; ms, errs, down = [], 0, []; lock = threading.Lock(); pk = Peak(); pk.start()
    def load(i):
        nonlocal errs
        while time.time() < stop and not ABORT.is_set():
            c, _, d = req("GET", f"{base}/api/b/{('biryani','umrah')[i%2]}/org", ip=ipof(i + 300), timeout=5)
            with lock:
                ms.append(d)
                if c == 0 or c >= 500: errs += 1; down.append(time.time())
            time.sleep(.2)
    with cf.ThreadPoolExecutor(10) as ex:
        fs = [ex.submit(load, i) for i in range(10)]; time.sleep(15); t0 = time.time()
        subprocess.run(["systemctl", "--user", "kill", "-s", "SIGKILL", UNIT])   # worst case: killed, not a polite stop
        [f.result() for f in fs]
    pk.stop = True; time.sleep(1); after = counts(base); gap = (max(down) - min(down)) if down else 0
    return [row("kill -9 in the middle of load (10 visitors), systemd brings it back", ms, errs, f"down about {gap:.0f} s; decisions {before} -> {after} ({'same' if before == after else 'CHANGED'}); peak {pk.peak:.0f} MB")]

def bad(a):
    base = a.base; did = (pending(base, "biryani", 1) or ["x"])[0]; cases = []; out = []
    D = f"{base}/api/b/biryani/decisions"
    cases += [("empty body approve (wrong id)", "POST", f"{D}/dec_nope/approve", {"raw": b""}),
              ("wrong id GET", "GET", f"{D}/dec_nope", {}), ("wrong id why", "GET", f"{D}/dec_nope/why", {}),
              ("wrong business", "GET", f"{base}/api/b/nope/org", {}), ("wrong business front", "GET", f"{base}/api/businesses/nope/front", {}),
              ("reject, 100 000 chars", "POST", f"{D}/{did}/reject", {"body": {"reason": "x" * 100000}}),
              ("reject, 501 chars", "POST", f"{D}/{did}/reject", {"body": {"reason": "y" * 501}}),
              ("reject, not json", "POST", f"{D}/{did}/reject", {"raw": b"{not json"}),
              ("reject, reason is a number", "POST", f"{D}/{did}/reject", {"body": {"reason": 12345}}),
              ("reject, emoji + html", "POST", f"{D}/{did}/reject", {"body": {"reason": "<script>alert(1)</script> \u2603\U0001F600"}}),
              ("body over 64 KB", "POST", f"{base}/api/b/biryani/tasks", {"raw": b"{" + b'"a":"' + b"z" * 70000 + b'"}'}),
              ("limit=-5", "GET", f"{D}?limit=-5", {}), ("limit=abc", "GET", f"{D}?limit=abc", {}), ("limit=99999999", "GET", f"{D}?limit=99999999", {}),
              ("status=bogus", "GET", f"{D}?status=bogus", {}),
              ("sandbox: wrong session id", "GET", f"{base}/api/sandbox/nope/state", {}), ("sandbox: answer to wrong session", "POST", f"{base}/api/sandbox/nope/answer", {"body": {}}),
              ("sandbox: wrong business", "POST", f"{base}/api/sandbox/nope/start", {"body": {}}), ("sandbox: delete wrong id", "DELETE", f"{base}/api/sandbox/nope", {}),
              ("unknown path", "GET", f"{base}/api/nothing-here", {}), ("path traversal", "GET", f"{base}/..%2f..%2fetc/passwd", {}),
              ("wrong method on approve", "GET", f"{D}/{did}/approve", {}), ("dial with empty body", "POST", f"{base}/api/b/biryani/cells/cell_orchestrator/dial", {"raw": b""})]
    ms, errs, notes = [], 0, []
    for k, (name, m, u, kw) in enumerate(cases):
        c, t, d = req(m, u, kw.get("body"), kw.get("raw"), ip=ipof(9000 + k), timeout=30); ms.append(d)
        leak = any(x in t for x in BAD)
        if c == 0 or c >= 500 or leak: errs += 1; notes.append(f"{name}: http {c}{' LEAK ' + t[:80] if leak else ''}")
    # repeated clicks: approve the same pending decision 8 times from one visitor, then 40 quick reads
    p = pending(base, "biryani", 1)
    if p:
        rs = [req("POST", f"{D}/{p[0]}/approve", {}, ip=ipof(9500))[0] for _ in range(8)]; ms += [0]
        st = ((jget(base, f"/api/b/biryani/decisions/{p[0]}") or {}).get("decision") or {}).get("approval_status"); codes = sorted(set(rs))
        notes.append(f"8 repeated approves -> codes {codes}, final {st}")
        if any(c >= 500 or c == 0 for c in rs): errs += 1
    c, t, _ = req("GET", base + "/api/b/biryani/org", ip="10.9.9.9"); notes.append(f"site still up: {c}")
    codes = {}
    for k, (name, m, u, kw) in enumerate(cases): pass
    return [row(f"bad input: {len(cases)} cases + repeated clicks", [x for x in ms if x], errs, "; ".join(notes[:6]))]

def soak(a):
    base = a.base; stop = time.time() + a.minutes * 60; ms, errs, lock = [], 0, threading.Lock(); pk = Peak(every=15); pk.start()
    def visitor(i):
        nonlocal errs
        b = ("biryani", "umrah")[i % 2]; P = ["/", "/?view=details", f"/api/b/{b}/org", f"/api/b/{b}/decisions?limit=100", f"/api/businesses/{b}/front"]
        while time.time() < stop and not ABORT.is_set():
            c, t, d = req("GET", base + random.choice(P), ip=ipof(i + 2000))
            with lock:
                ms.append(d); errs += c == 0 or c >= 500
            time.sleep(random.uniform(2, 6))
    with cf.ThreadPoolExecutor(8) as ex: list(ex.map(visitor, range(8)))
    pk.stop = True; s = [m for _, m in pk.samples]; n = max(1, len(s) // 6)
    return [row(f"light traffic, 8 visitors, {a.minutes} min", ms, errs, f"memory first {n*15//60} min avg {statistics.mean(s[:n]):.0f} MB, last avg {statistics.mean(s[-n:]):.0f} MB, peak {pk.peak:.0f} MB")]

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("item"); ap.add_argument("--base", default="http://127.0.0.1:8796"); ap.add_argument("--minutes", type=float, default=3)
    a = ap.parse_args(); guard(a.base); threading.Thread(target=watchdog, daemon=True).start()
    for r in globals()[a.item](a): print(r, flush=True)
