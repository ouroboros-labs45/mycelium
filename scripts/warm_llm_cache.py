"""Warm the LLM disk cache with REAL agy output by running the demo story once per seed, serially.

Then replay each seed in MYCELIUM_LLM=cached mode (no backend at all) on a fresh database and count, per call,
whether it was served from the cache (real agy text) or fell back to the stub. Prints a JSON report.

Usage: .venv/bin/python scripts/warm_llm_cache.py [biryani umrah] > out/llm-warm.json
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

import mycelium.llm as llm  # noqa: E402
from mycelium.llm.chain import ChainLLM, DiskCache, build_from_env  # noqa: E402


class Counting:
    """Wraps the installed client and tallies which backend served each call."""

    def __init__(self, inner):
        self.inner, self.served = inner, Counter()

    def complete(self, **kw):
        r = self.inner.complete(**kw)
        self.served["stub" if r.stub else r.model.split(":")[0] if not r.model.startswith("cache:") else "cache"] += 1
        return r

    def __getattr__(self, name):
        return getattr(self.inner, name)


def run_story(seed: str, mode: str) -> dict:
    os.environ["MYCELIUM_SEED"] = seed
    from mycelium.api.app import create_app
    with tempfile.TemporaryDirectory() as d:
        app = create_app(str(Path(d) / "m.db"))
        with TestClient(app) as c:
            client = Counting(build_from_env({**os.environ, "MYCELIUM_LLM": mode}))
            llm.set_client(client)  # after startup, which installs the client from the environment
            t0 = time.monotonic()
            r = c.post("/api/demo/story")
            return {"seed": seed, "mode": mode, "http": r.status_code, "seconds": round(time.monotonic() - t0),
                    "served": dict(client.served)}


def main():
    seeds = sys.argv[1:] or ["biryani", "umrah"]
    before = len(DiskCache())
    report = {"cache_entries_before": before, "warm": [], "replay": []}
    for s in seeds:
        report["warm"].append(run_story(s, "agy"))
        print(f"warm {s}: {report['warm'][-1]}", file=sys.stderr, flush=True)
    for s in seeds:
        report["replay"].append(run_story(s, "cached"))
        print(f"replay {s}: {report['replay'][-1]}", file=sys.stderr, flush=True)
    entries = json.loads(DiskCache().path.read_text())
    report["cache_entries_after"] = len(entries)
    report["cache_by_backend"] = dict(Counter(v.get("backend") for v in entries.values()))
    json.dump(report, sys.stdout, indent=2)


if __name__ == "__main__":
    assert ChainLLM  # imported for type clarity
    main()
