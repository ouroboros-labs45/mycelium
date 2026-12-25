"""One simulated year (52 weeks) per business, in-process on a throwaway database (never the live or the private-copy db).
usage: python scripts/stress_year.py biryani|umrah   (run from backend/, venv python, MYCELIUM_LLM=cached)
Prints one JSON line: seconds per week (median / 95th / slowest), database size, helpers at week 1 / 26 / 52, errors."""
import asyncio, json, os, resource, statistics, sys, tempfile, time
from datetime import date, timedelta
os.environ.setdefault("MYCELIUM_LLM", "cached")
from mycelium.runtime.bootstrap import bootstrap
from mycelium.seed import load_company
from mycelium.contracts.cell import Task
from mycelium.contracts.common import new_id

def helpers(org): return sum(1 for c in org.cells.values() if getattr(c.status, "value", str(c.status)) in ("active", "sleeping"))

async def biryani(org, weeks):
    from mycelium.synth import generate_week, to_memory_items
    cid = org.config.id; secs, errs, hc = [], 0, []
    for w in range(weeks):
        t = time.perf_counter()
        try:
            org.ingest(to_memory_items(generate_week(7 + w, date(2026, 1, 5) + timedelta(weeks=w)), cid))
            await org.submit(Task(id=new_id("task"), company_id=cid, kind="payout.reconcile_week", payload={}))
            from mycelium.evolution import OrgEvolution
            org.clock.advance(days=7); await OrgEvolution(org).run_window(org.clock.now())
        except Exception as e: errs += 1; print("ERR", w, type(e).__name__, str(e)[:120], file=sys.stderr)
        secs.append(time.perf_counter() - t); hc.append(helpers(org))
    return secs, errs, hc

async def umrah(org, weeks):
    import mycelium.synth.umrah as su, mycelium.demo.umrah as du
    su.WEEKS = du.WEEKS = weeks; du.dataset.cache_clear()
    secs, errs, hc = [], 0, []
    for w in range(weeks):
        t = time.perf_counter()
        try: await du.run_week(org, w)
        except Exception as e: errs += 1; print("ERR", w, type(e).__name__, str(e)[:120], file=sys.stderr)
        secs.append(time.perf_counter() - t); hc.append(helpers(org))
    return secs, errs, hc

async def main(name, weeks=52):
    d = tempfile.mkdtemp(prefix="year-"); path = os.path.join(d, f"{name}.db")
    org = bootstrap(load_company(name), path)
    secs, errs, hc = await (biryani if name == "biryani" else umrah)(org, weeks)
    s = sorted(secs); size = sum(os.path.getsize(os.path.join(d, f)) for f in os.listdir(d)) / 1e6
    print(json.dumps({"business": name, "weeks": weeks, "median_s": round(statistics.median(s), 2), "p95_s": round(s[int(len(s) * .95) - 1], 2),
                      "slowest_s": round(s[-1], 2), "first4_s": [round(x, 2) for x in secs[:4]], "last4_s": [round(x, 2) for x in secs[-4:]], "errors": errs,
                      "db_mb": round(size, 1), "helpers_w1_w26_w52": [hc[0], hc[weeks // 2], hc[-1]], "helpers_last8": hc[-8:],
                      "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)}))
asyncio.run(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 52))
