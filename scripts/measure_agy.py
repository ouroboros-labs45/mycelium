"""Measure the agy backend honestly on the demo story's real narrative prompts.

1. Run the biryani story once with a recording stub to capture the (purpose, prompt) pairs cells actually send.
2. Pick N of them, spread across purposes, and send each through the same agy command the app uses
   (AgyBackend: direct prefix, --mode plan, 60 s timeout). Calls run one at a time and the cache is NOT used.
3. Classify each call: ok, plan (answered with a plan or questions), error (empty or error text, non-zero exit),
   or timeout. Any outcome other than ok is a fallback: the chain would have served the stub template instead.

Usage: MYCELIUM_LLM=stub .venv/bin/python scripts/measure_agy.py [N] > out/agy-measure.json
"""
from __future__ import annotations

import json
import random
import statistics
import subprocess
import sys
import tempfile
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

import mycelium.llm as llm  # noqa: E402
from mycelium.llm.chain import _PLAN_MARKERS, AGY_TIMEOUT_S, DIRECT_PREFIX, MAX_PROMPT_CHARS, looks_like_error  # noqa: E402

N = int(sys.argv[1]) if len(sys.argv) > 1 else 20


class Recorder(llm.StubLLM):
    def __init__(self):
        self.calls: list[tuple[str, str]] = []

    def complete(self, *, purpose, prompt, **kw):
        self.calls.append((purpose, prompt[:MAX_PROMPT_CHARS]))
        return super().complete(purpose=purpose, prompt=prompt, **kw)


def capture() -> list[tuple[str, str]]:
    from mycelium.api.app import create_app
    rec = Recorder()
    with tempfile.TemporaryDirectory() as d:
        app = create_app(str(Path(d) / "m.db"))
        with TestClient(app) as c:
            llm.set_client(rec)  # after startup, which installs the client from the environment
            c.post("/api/demo/story").raise_for_status()
    return rec.calls


def pick(calls, n):
    by = defaultdict(list)
    for p, pr in dict.fromkeys(calls):  # distinct prompts only
        by[p].append(pr)
    rng, out, purposes = random.Random(7), [], sorted(by)
    while len(out) < n and any(by.values()):
        for p in purposes:
            if by[p] and len(out) < n:
                out.append((p, by[p].pop(rng.randrange(len(by[p])))))
    return out


def classify(proc_out: str, code: int) -> str:
    t = proc_out.strip().lower()
    if code != 0:
        return "error"
    if any(m in t for m in _PLAN_MARKERS) or t.startswith(("i will", "i'll", "here is my plan", "plan:")) or "?" in t[-80:]:
        return "plan"
    return "error" if looks_like_error(proc_out) else "ok"


def main():
    calls = capture()
    sample = pick(calls, N)
    rows = []
    for i, (purpose, prompt) in enumerate(sample, 1):
        cmd = ["agy", "-p", DIRECT_PREFIX + prompt, "--output-format", "text", "--mode", "plan", "--print-timeout", "45s"]
        t0 = time.monotonic()
        with tempfile.TemporaryDirectory(prefix="agy-measure-") as cwd:
            try:
                p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=AGY_TIMEOUT_S,
                                   stdin=subprocess.DEVNULL)
                outcome, text = classify(p.stdout or "", p.returncode), (p.stdout or p.stderr or "").strip()
            except subprocess.TimeoutExpired:
                outcome, text = "timeout", ""
        dt = round(time.monotonic() - t0, 1)
        rows.append({"i": i, "purpose": purpose, "outcome": outcome, "seconds": dt, "reply_head": text[:160]})
        print(f"[{i}/{len(sample)}] {purpose}: {outcome} {dt}s", file=sys.stderr, flush=True)
    counts = defaultdict(int)
    for r in rows:
        counts[r["outcome"]] += 1
    ok_lat = [r["seconds"] for r in rows if r["outcome"] == "ok"]
    summary = {
        "captured_calls": len(calls), "distinct_purposes": sorted({p for p, _ in calls}), "sampled": len(rows),
        "outcomes": dict(counts),
        "success_rate": round(counts["ok"] / len(rows), 2) if rows else None,
        "plan_instead_of_answer_rate": round(counts["plan"] / len(rows), 2) if rows else None,
        "fallbacks": len(rows) - counts["ok"],
        "median_latency_s_all": statistics.median(r["seconds"] for r in rows) if rows else None,
        "median_latency_s_ok": statistics.median(ok_lat) if ok_lat else None,
        "max_latency_s": max((r["seconds"] for r in rows), default=None),
    }
    json.dump({"summary": summary, "calls": rows}, sys.stdout, indent=2)


if __name__ == "__main__":
    main()
