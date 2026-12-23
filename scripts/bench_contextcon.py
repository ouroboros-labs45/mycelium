#!/usr/bin/env python3
"""ContextCon evidence: run the biryani story with shared and isolated memory, on SQLite and on Meko Local.

    backend/.venv/bin/python scripts/bench_contextcon.py --meko-bin /path/to/meko --seeds 30 \\
        --out docs/contextcon-evidence.md

``--seeds 30`` also repeats the reuse path on that many other generated weeks (the first ``--meko-seeds`` of
them on Meko too, with and without the sidecar's top-up), because one week could be luck.

``--meko-bin`` starts a throwaway Meko Local (own data folder, own port) for every Meko run, so no run can see
another's memories. Without it, the Meko runs use ``MEKO_URL`` / ``MEKO_TOKEN``; without either, they are skipped
and the report says so. Every run is a fresh process with a fresh database and the stub LLM.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
# the week the story loads in its "seed_week" step (demo/story.py)
SEED, WEEK = 7, date(2026, 12, 14)
MEMORY_MODES = ("isolated", "shared")
BACKENDS = ("sqlite", "meko")


def isolation_supported() -> bool:
    return "MYCELIUM_MEMORY" in (BACKEND / "mycelium" / "runtime" / "organism.py").read_text()


# ------------------------------------------------------------------------------------------ one run (child process)
def worker(db_path: str) -> dict:
    sys.path.insert(0, str(BACKEND))
    from fastapi.testclient import TestClient

    from mycelium.api.app import create_app
    from mycelium.runtime import bootstrap
    from mycelium.seed import load_company
    from mycelium.store.meko_local import MekoLocalClient
    from mycelium.synth import answer_key, generate_week

    meko: Counter = Counter()
    real_call, real_search = MekoLocalClient._call, MekoLocalClient.search

    def call(self, method, path, body=None):
        if method == "POST" and path.endswith("/memories"):
            meko["memories_written"] += 1
        elif method == "POST" and path.endswith("/search") and (body or {}).get("force_source") == "knowledge_base":
            meko["knowledge_searches"] += 1
        elif method == "POST" and path.endswith("/search"):
            meko["semantic_searches"] += 1
        return real_call(self, method, path, body)

    def search(self, namespace, query, **kwargs):
        if not query.strip():  # "newest N of kind X": Meko has no such call, our sidecar answers it
            meko["listings_served_by_sidecar"] += 1
            return real_search(self, namespace, query, **kwargs)
        hits = real_search(self, namespace, query, **kwargs)
        # our client tops up Meko's semantic hits with exact-term matches from the sidecar (scored <= 0.01):
        # count them apart, so the table shows what Meko itself found
        semantic = sum(h.score >= self.min_score for h in hits)
        meko["results_from_meko_search"] += semantic
        meko["results_from_sidecar_fill"] += len(hits) - semantic
        return hits

    MekoLocalClient._call, MekoLocalClient.search = call, search

    started = time.monotonic()
    org = bootstrap(load_company(), db_path)
    with TestClient(create_app(organism=org)) as c:
        steps = c.post("/api/demo/story").raise_for_status().json()["steps"]
        costs = c.get("/api/costs").raise_for_status().json()
        reads = c.get("/api/memory-reads").raise_for_status().json()

    found = set()
    for report in org.hivemind.query("", "dept:finance", kinds=["reconciliation_report"], k=500,
                                     company_id=org.config.id):
        found |= {(f["kind"], f["order_id"]) for f in json.loads(report.content)["findings"]}
    truth = {(str(d.kind), d.order_id) for d in answer_key(generate_week(SEED, WEEK))}
    org.close()

    tokens = sum(v["tokens"] for v in costs.values())
    decisions = sum(v["decisions"] for v in costs.values())
    cross = [e for e in reads["edges"] if e["cross_cell"]]
    missed = Counter(kind for kind, _ in truth - found)
    return {
        "steps_ok": sum(s["ok"] for s in steps), "steps": len(steps),
        "failed_steps": [f"{s['id']}: {s['detail']}" for s in steps if not s["ok"]],
        "tokens": tokens, "decisions": decisions,
        "cost_usd": round(sum(v.get("cost_usd", 0.0) for v in costs.values()), 4),
        "tokens_by_cell": {cid: v["tokens"] for cid, v in costs.items()},
        "tokens_per_decision": round(tokens / decisions, 1) if decisions else None,
        "cross_cell_reads": reads["totals"]["cross_cell_reads"], "total_reads": reads["totals"]["reads"],
        "cross_cell_edges": [{k: e[k] for k in ("reader", "author", "reads", "distinct_items", "kinds")}
                             for e in sorted(cross, key=lambda e: (-e["reads"], e["reader"], e["author"]))],
        "found": len(found), "expected": len(truth), "true_positives": len(found & truth),
        "precision": round(len(found & truth) / len(found), 3) if found else None,
        "recall": round(len(found & truth) / len(truth), 3) if truth else None,
        "missed_by_kind": dict(missed),
        "meko": dict(meko),
        "seconds": round(time.monotonic() - started, 1),
    }


def seed_worker(seeds: list[int], fill: bool) -> list[dict]:
    """Only the reuse path (ingest, ticket triage, reconcile), once per seed."""
    sys.path.insert(0, str(BACKEND))
    from mycelium.contracts import Task, new_id
    from mycelium.runtime import bootstrap
    from mycelium.seed import load_company
    from mycelium.store.meko_local import MekoLocalClient
    from mycelium.synth import answer_key, generate_week, to_memory_items

    if not fill:  # an unlimited sidecar scan is only ever the exact-term top-up: take it away
        scan = MekoLocalClient._scan
        MekoLocalClient._scan = lambda self, ns, filters, limit: [] if limit is None else scan(self, ns, filters, limit)

    async def one(seed: int) -> dict:
        org = bootstrap(load_company(), ":memory:")
        week = generate_week(seed, WEEK)
        org.ingest(to_memory_items(week, org.config.id))
        for kind in ("ratings.triage_refunds", "payout.reconcile_week"):
            await org.submit(Task(id=new_id("task"), company_id=org.config.id, kind=kind, payload={}))
        found = set()
        for report in org.hivemind.query("", "dept:finance", kinds=["reconciliation_report"], k=500,
                                         company_id=org.config.id):
            found |= {(f["kind"], f["order_id"]) for f in json.loads(report.content)["findings"]}
        org.close()
        truth = {(str(d.kind), d.order_id) for d in answer_key(week)}
        return {"seed": seed, "expected": len(truth), "caught": len(found & truth), "false": len(found - truth)}

    return [asyncio.run(one(s)) for s in seeds]


# ------------------------------------------------------------------------------------------ orchestration
def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@contextlib.contextmanager
def child_env(memory: str, backend: str, meko_bin: str | None):
    with tempfile.TemporaryDirectory(prefix="mycelium-bench-") as tmp:
        env = {**os.environ, "MYCELIUM_SEED": "biryani", "MYCELIUM_LLM": "stub", "MYCELIUM_MEMORY": memory,
               "MYCELIUM_HIVEMIND": backend, "MYCELIUM_LLM_CACHE": f"{tmp}/llm_cache.json"}
        env.pop("MEKO_SIDECAR", None)
        data_dir = f"{tmp}/meko"
        try:
            if backend == "meko" and meko_bin:
                port = str(_free_port())
                subprocess.run([meko_bin, "start", "--port", port, "--data-dir", data_dir], check=True,
                               capture_output=True, timeout=180)
                token = subprocess.run([meko_bin, "token", "--data-dir", data_dir], check=True, capture_output=True,
                                       text=True, timeout=30).stdout.strip()
                env.update(MEKO_URL=f"http://127.0.0.1:{port}", MEKO_TOKEN=token)  # never printed
            yield tmp, env
        finally:
            if backend == "meko" and meko_bin:
                subprocess.run([meko_bin, "stop", "--data-dir", data_dir], capture_output=True, timeout=60)


def _child(args: list[str], env: dict, what: str):
    p = subprocess.run([sys.executable, __file__, *args], env=env, capture_output=True, text=True, timeout=3600)
    if p.returncode:
        raise SystemExit(f"{what} failed:\n{p.stderr[-3000:]}")
    return json.loads(p.stdout.strip().splitlines()[-1])


def run_one(memory: str, backend: str, meko_bin: str | None) -> dict:
    with child_env(memory, backend, meko_bin) as (tmp, env):
        return _child(["--worker", f"{tmp}/bench.db"], env, f"{memory}/{backend}")


def run_seeds(memory: str, backend: str, meko_bin: str | None, seeds: list[int], fill: bool = True) -> list[dict]:
    """SQLite runs share one process. Every Meko week gets its own Meko, or old weeks would crowd its search."""
    groups = [[s] for s in seeds] if backend == "meko" else [seeds]
    out = []
    for group in groups:
        with child_env(memory, backend, meko_bin) as (_, env):
            args = ["--seed-worker", ",".join(map(str, group))] + ([] if fill else ["--no-fill"])
            out += _child(args, env, f"seeds {group} {memory}/{backend}")
    return out


def render_seeds(rows: list[tuple[str, list[dict]]]) -> list[str]:
    out = ["", "## Does it hold on other weeks?", "",
           "Only the reuse path (ticket triage, then reconcile), one generated week per seed.", "",
           "| Setup | Weeks | Planted discrepancies caught | Weeks with a miss | False claims |", "|---|---|---|---|---|"]
    for name, runs in rows:
        out.append(f"| {name} | {len(runs)} | {sum(r['caught'] for r in runs):,} of {sum(r['expected'] for r in runs):,} "
                   f"| {sum(r['caught'] < r['expected'] for r in runs)} | {sum(r['false'] for r in runs)} |")
    if any("top-up off" in name for name, _ in rows):
        out += ["", "With the top-up off, only what Meko's semantic search returns reaches the reconciler. A miss there "
                    "means full recall on Meko depends on our sidecar, not on Meko alone."]
    return out


def render_tokens(results: dict[tuple[str, str], dict]) -> list[str]:
    """What sharing costs in estimated tokens, from the two SQLite runs."""
    a, b = results.get(("isolated", "sqlite")), results.get(("shared", "sqlite"))
    if not (a and b):
        return []
    extra = b["tokens"] - a["tokens"]
    council = [r["tokens_by_cell"].get("cell_council", 0) for r in (a, b)]
    return ["", "## What shared memory costs in tokens", "",
            f"Whole story: {a['tokens']:,} \u2192 {b['tokens']:,} estimated tokens ({extra:+,}, {extra / a['tokens']:+.2%}), "
            f"USD {b['cost_usd'] - a['cost_usd']:+.4f} at assumed list prices.", "",
            f"- **Where the extra recall comes from:** the Payout Reconciler ({a['true_positives']}/{a['expected']} \u2192 "
            f"{b['true_positives']}/{b['expected']}). It does plain arithmetic and uses no LLM tokens in either setup; "
            "reading another cell's refund causes costs memory reads, not prompt tokens.",
            f"- **Where the extra tokens go:** mostly the Council ({council[0]:,} \u2192 {council[1]:,}), which cites the "
            "reconciler's report as evidence when memory is shared.",
            "- We do not claim shared memory saves tokens. These are estimates from a stub LLM, not billed usage."]


def render(results: dict[tuple[str, str], dict], notes: list[str], seed_rows: list | None = None) -> str:
    cols = sorted(results, key=lambda k: (BACKENDS.index(k[1]), MEMORY_MODES.index(k[0])))
    fmt = lambda v: "n/a" if v is None else f"{v:,}" if isinstance(v, int) else str(v)  # noqa: E731
    rows = [("Story steps passed", lambda r: f"{r['steps_ok']}/{r['steps']}"),
            ("Decisions", lambda r: fmt(r["decisions"])),
            ("Estimated tokens per decision", lambda r: fmt(r["tokens_per_decision"])),
            ("Estimated tokens, whole story", lambda r: fmt(r["tokens"])),
            ("Payout Reconciler tokens (arithmetic, no LLM)",
             lambda r: fmt(r["tokens_by_cell"].get("cell_payout_reconciler", 0))),
            ("Council tokens (cites the reconciler's report when shared)",
             lambda r: fmt(r["tokens_by_cell"].get("cell_council", 0))),
            ("Estimated LLM cost, whole story (USD, ASSUMED list prices)", lambda r: fmt(r["cost_usd"])),
            ("Cross-cell memory reads", lambda r: fmt(r["cross_cell_reads"])),
            ("All memory reads", lambda r: fmt(r["total_reads"])),
            ("Reconciler precision", lambda r: fmt(r["precision"])),
            ("Reconciler recall", lambda r: f"{fmt(r['recall'])} ({r['true_positives']}/{r['expected']})"),
            ("Memories written to Meko", lambda r: fmt(r["meko"].get("memories_written")) if r["meko"] else "-"),
            ("Knowledge-base searches in Meko (contract clauses)",
             lambda r: fmt(r["meko"].get("knowledge_searches", 0)) if r["meko"] else "-"),
            ("Semantic searches in Meko", lambda r: fmt(r["meko"].get("semantic_searches", 0)) if r["meko"] else "-"),
            ("Listings served by our sidecar",
             lambda r: fmt(r["meko"].get("listings_served_by_sidecar", 0)) if r["meko"] else "-"),
            ("Search results found by Meko",
             lambda r: fmt(r["meko"].get("results_from_meko_search", 0)) if r["meko"] else "-"),
            ("Search results topped up by our sidecar",
             lambda r: fmt(r["meko"].get("results_from_sidecar_fill", 0)) if r["meko"] else "-"),
            ("Run time (s)", lambda r: fmt(r["seconds"]))]
    out = ["# ContextCon evidence: what shared memory changes", "",
           "Generated by `scripts/bench_contextcon.py`. The biryani demo story, SYNTHETIC data.", ""]
    out += [f"> {n}" for n in notes] + ([""] if notes else [])
    out += ["| | " + " | ".join(f"{m}, {b}" for m, b in cols) + " |", "|---" * (len(cols) + 1) + "|"]
    out += ["| " + name + " | " + " | ".join(get(results[k]) for k in cols) + " |" for name, get in rows]
    out += ["", "## Who reused whose memory", "", "From `GET /api/memory-reads`: a worker cell reading another's work.",
            "", "| Run | Reader | Author | Reads | Distinct items | Kinds |", "|---|---|---|---|---|---|"]
    for memory, backend in cols:
        edges = results[(memory, backend)]["cross_cell_edges"]
        out += [f"| {memory}, {backend} | {e['reader']} | {e['author']} | {e['reads']} | {e['distinct_items']} | "
                f"{', '.join(e['kinds'])} |" for e in edges]
        if not edges:
            out.append(f"| {memory}, {backend} | - | - | 0 | 0 | no cross-cell reuse |")
    out.append("")
    out += ["## Discrepancies the reconciler missed", ""]
    out += [f"- {m}, {b}: {results[(m, b)]['missed_by_kind'] or 'none'}" for m, b in cols]
    meko_run = results.get(("shared", "meko"))
    if meko_run:
        m = meko_run["meko"]
        own, fill = m.get("results_from_meko_search", 0), m.get("results_from_sidecar_fill", 0)
        out += ["", f"**In the shared Meko run, Meko semantic search found {own} of {own + fill} results; "
                    f"the sidecar's exact-term fill added {fill}.**"]
    out += render_tokens(results)
    if seed_rows:
        out += render_seeds(seed_rows)
    out += ["", "## Method", "",
            "- Each column is a separate process with an empty database (and, for Meko, an empty Meko data folder).",
            "- `isolated`: a cell sees only ingested data and its own writes. `shared`: the whole Hivemind, "
            "under the same residency rules.",
            "- Cross-cell reads come from the `memory_reads` log: a worker cell reading what another worker wrote. "
            "Reading ingested data is not counted.",
            "- Reminders of the owner's past rejections are found through a local index and read by id, which our "
            "sidecar serves. That loop does not search Meko.",
            f"- Precision and recall compare the reconciliation reports with the generator's answer key "
            f"(seed {SEED}, week of {WEEK}), which the reconciler never reads.",
            "", "## Caveats", "",
            "- The LLM is a stub. Token counts are estimates of what a real call would use, not measurements. "
            "Shared memory saves no tokens here (cited evidence makes prompts slightly longer) and no saving is claimed.",
            "- The recall gap is by design: order rows carry no refund reason, so only a cell that can read another "
            "cell's triage of the support tickets can see a platform fault. It shows that the reuse path works, not "
            "how often real businesses would benefit.",
            "- The data is synthetic and the discrepancies are planted, so accuracy shows the mechanism, "
            "not real-world performance.",
            "- Meko stores the memories and answers semantic searches. It has no \"newest N of a kind\" call, so "
            "those listings come from a SQLite sidecar in our client (counted in the table).", ""]
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--meko-bin", help="Meko Local binary to start per run")
    ap.add_argument("--out", type=Path, help="write the report here (default: stdout)")
    ap.add_argument("--worker", metavar="DB", help=argparse.SUPPRESS)
    ap.add_argument("--seeds", type=int, default=0, help="also check the reuse path on this many weeks")
    ap.add_argument("--meko-seeds", type=int, default=6, help="how many of those weeks to run on Meko too")
    ap.add_argument("--seed-worker", metavar="SEEDS", help=argparse.SUPPRESS)
    ap.add_argument("--no-fill", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args()
    if args.seed_worker:
        print(json.dumps(seed_worker([int(s) for s in args.seed_worker.split(",")], not args.no_fill)))
        return
    if args.worker:
        print(json.dumps(worker(args.worker)))
        return

    notes, modes, backends = [], list(MEMORY_MODES), list(BACKENDS)
    if not isolation_supported():
        modes = ["shared"]
        notes.append("**PRELIMINARY:** `MYCELIUM_MEMORY=isolated` is not implemented in this checkout, "
                     "so there is no before/after comparison yet.")
    if not (args.meko_bin or os.environ.get("MEKO_TOKEN")):
        backends = ["sqlite"]
        notes.append("Meko runs skipped: no `--meko-bin` and no `MEKO_TOKEN`.")

    results = {}
    for backend in backends:
        for memory in modes:
            print(f"running {memory}, {backend} ...", file=sys.stderr, flush=True)
            r = results[(memory, backend)] = run_one(memory, backend, args.meko_bin)
            for failure in r["failed_steps"]:
                notes.append(f"**{memory}, {backend}: step failed:** {failure}")
    seed_rows = []
    if args.seeds and isolation_supported():
        seeds = list(range(1, args.seeds + 1))
        print(f"checking {len(seeds)} other weeks ...", file=sys.stderr, flush=True)
        seed_rows = [(f"{m}, sqlite", run_seeds(m, "sqlite", None, seeds)) for m in modes]
        if "meko" in backends and args.meko_bin:  # a throwaway Meko per week needs the binary
            few = seeds[:args.meko_seeds]
            if len(few) < len(seeds):  # the same weeks as Meko, so the baseline compares like with like
                seed_rows += [(f"{name}, the same {len(few)} weeks", runs[:len(few)]) for name, runs in list(seed_rows)]
            seed_rows += [("isolated, meko", run_seeds("isolated", "meko", args.meko_bin, few)),
                              ("shared, meko", run_seeds("shared", "meko", args.meko_bin, few)),
                          ("shared, meko, sidecar top-up off",
                           run_seeds("shared", "meko", args.meko_bin, few, fill=False))]
    report = render(results, notes, seed_rows)
    if args.out:
        args.out.write_text(report)
        print(f"wrote {args.out}", file=sys.stderr)
    else:
        print(report)


if __name__ == "__main__":
    main()
