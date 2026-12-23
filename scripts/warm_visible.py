"""Warm the LLM cache with real agy text for the calls whose text is VISIBLE in the UI, in parallel.

"Visible" = the draft ends up in a DecisionRecord the ledger/detail panel shows. Found by a stub run of the story:
the stub's text is deterministic per prompt, so a call is visible iff its stub text appears in some decision.
Internal calls whose drafts are discarded keep the stub. agy runs with WORKERS (default 3) processes; any
rate-limit sign (429/quota/rate/RESOURCE_EXHAUSTED) backs off 30 s and drops concurrency to 2 for the rest.

Usage: MYCELIUM_SEED=umrah .venv/bin/python scripts/warm_visible.py [workers] > out/llm-warm-visible.json
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
os.environ["MYCELIUM_LLM"] = "stub"

from fastapi.testclient import TestClient  # noqa: E402

import mycelium.llm as llm  # noqa: E402
from mycelium.llm.chain import (AGY_TIMEOUT_S, DEFAULT_MODEL, DIRECT_PREFIX, MAX_PROMPT_CHARS, DiskCache,  # noqa: E402
                                cache_key, looks_like_error)

RATE = re.compile(r"429|rate.?limit|quota|resource_exhausted|too many requests", re.I)


class Rec(llm.StubLLM):
    def __init__(self):
        self.calls = []

    def complete(self, *, purpose, prompt, model=DEFAULT_MODEL, **kw):
        r = super().complete(purpose=purpose, prompt=prompt, model=model, **kw)
        self.calls.append((model, purpose, prompt[:MAX_PROMPT_CHARS], r.text))
        return r


def visible_calls():
    from mycelium.api.app import create_app
    with tempfile.TemporaryDirectory() as d:
        with TestClient(create_app(str(Path(d) / "m.db"))) as c:
            rec = Rec()
            llm.set_client(rec)
            c.post("/api/demo/story").raise_for_status()
            blob = json.dumps(c.get("/api/decisions", params={"limit": 5000}).json())
    seen, out = set(), []
    for model, purpose, prompt, text in rec.calls:
        key = cache_key(model, purpose, prompt)
        if key not in seen and json.dumps(text)[1:81] in blob:
            seen.add(key)
            out.append((key, purpose, prompt))
    return len(rec.calls), out


def main():
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    cache = DiskCache()
    total, vis = visible_calls()
    todo = [v for v in vis if not (cache.get(v[0]) or {}).get("text")]
    print(f"{total} calls, {len(vis)} visible, {len(todo)} to warm, {workers} workers", file=sys.stderr, flush=True)
    sem, limited, lock, res = threading.Semaphore(workers), threading.Event(), threading.Lock(), Counter()
    t0 = time.monotonic()

    def one(item):
        key, purpose, prompt = item
        for attempt in range(3):
            with sem:
                with tempfile.TemporaryDirectory(prefix="mycelium-agy-") as cwd:
                    try:
                        p = subprocess.run(["agy", "-p", DIRECT_PREFIX + prompt, "--output-format", "text", "--mode",
                                            "plan", "--print-timeout", "45s"], cwd=cwd, capture_output=True, text=True,
                                           timeout=AGY_TIMEOUT_S, stdin=subprocess.DEVNULL)
                    except subprocess.TimeoutExpired:
                        with lock:
                            res["timeout"] += 1
                        return
            out = (p.stdout or "").strip()
            if RATE.search((p.stderr or "") + out[:300]):
                with lock:
                    res["rate_limited"] += 1
                    if not limited.is_set() and workers > 2:
                        limited.set()
                        sem.acquire(blocking=False)  # permanently take one slot: 3 -> 2
                time.sleep(30 * (attempt + 1))
                continue
            if p.returncode == 0 and not looks_like_error(out):
                cache.put(key, {"text": out, "backend": "agy:default", "purpose": purpose})
                with lock:
                    res["ok"] += 1
            else:
                with lock:
                    res["error"] += 1
            break
        done = sum(res.values())
        print(f"[{done}/{len(todo)}] {purpose} {dict(res)} {round(time.monotonic() - t0)}s", file=sys.stderr, flush=True)

    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(one, todo))
    json.dump({"seed": os.environ.get("MYCELIUM_SEED", "biryani"), "calls": total, "visible": len(vis),
               "warmed_now": len(todo), "results": dict(res), "dropped_to_2": limited.is_set(),
               "seconds": round(time.monotonic() - t0)}, sys.stdout, indent=2)


if __name__ == "__main__":
    main()
