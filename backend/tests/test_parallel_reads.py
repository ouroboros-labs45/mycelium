"""Many parallel reads must all answer 200 with the right body (the UI lead saw random 404, 422 and 500).

Root cause: Database.execute() used to hand back a live sqlite cursor. All requests share one connection, so two
threads fetching from "their" cursors interleaved: one saw the other's rows (wrong id -> 404, mixed fields -> 422)
or hit an exhausted cursor (IndexError / TypeError -> 500). Rows are now fetched while the lock is held.
"""

import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from mycelium.api import create_app
from mycelium.store.sqlite import Database


def _seeded(c: TestClient) -> list[str]:
    assert c.post("/api/demo/seed-week", json={}).status_code == 200
    assert c.post("/api/tasks", json={"kind": "payout.weekly_reconcile"}).status_code == 200
    ids = [d["id"] for d in c.get("/api/decisions", params={"limit": 200}).json()]
    assert len(ids) >= 3
    return ids


def test_parallel_api_reads_all_succeed(tmp_path):
    with TestClient(create_app(tmp_path / "p.db")) as c:
        ids = _seeded(c)
        paths = ([("/api/decisions/" + i, i) for i in ids] + [("/api/decisions/" + i + "/why", None) for i in ids]
                 + [(p, None) for p in ("/api/org", "/api/costs", "/api/events", "/api/decisions", "/api/evolution",
                                        "/api/memory-reads", "/api/health")])
        jobs = [paths[i % len(paths)] for i in range(1200)]

        def one(job):
            path, want = job
            r = c.get(path)
            ok = r.status_code == 200
            if ok and want:
                ok = r.json()["decision"]["id"] == want  # not somebody else's row
            return ok, path, r.status_code

        with ThreadPoolExecutor(48) as ex:
            bad = [(p, s) for ok, p, s in ex.map(one, jobs) if not ok]
        assert not bad, f"{len(bad)} of {len(jobs)} parallel reads failed, e.g. {bad[:5]}"


def test_database_execute_is_isolated_between_threads(tmp_path):
    """The root cause, without HTTP: each thread must get exactly the rows of its own query."""
    db = Database(tmp_path / "d.db")
    db.conn.execute("CREATE TABLE t (k INTEGER, v INTEGER)")
    db.conn.executemany("INSERT INTO t VALUES (?, ?)", [(k, k * 10 + j) for k in range(40) for j in range(50)])
    wrong, barrier = [], threading.Barrier(32)

    def worker(k):
        barrier.wait()
        for _ in range(300):
            rows = db.execute("SELECT k, v FROM t WHERE k = ? ORDER BY v", (k,)).fetchall()
            if len(rows) != 50 or any(r["k"] != k for r in rows):
                wrong.append(k)
            one = db.execute("SELECT k FROM t WHERE k = ? LIMIT 1", (k,)).fetchone()
            if one is None or one["k"] != k:
                wrong.append(k)

    with ThreadPoolExecutor(32) as ex:
        list(ex.map(worker, range(32)))
    assert not wrong, f"{len(wrong)} cross-thread mix-ups"
    assert isinstance(sqlite3.sqlite_version, str)
