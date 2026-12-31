"""SQLite implementations of the v0 storage contracts: Hivemind, EventBus (durable log), DecisionLedger, CostLedger.

One database file per company deployment. Everything persists, so the organism survives a restart.
Records are stored as their pydantic JSON plus a few indexed columns; the JSON is the source of truth.
"""

from __future__ import annotations

import asyncio
import json
import os
import sqlite3
import weakref
import threading
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Callable

from mycelium.contracts.common import Partition, Residency, new_id
from mycelium.contracts.decision import ApprovalStatus, CostEntry, DecisionRecord
from mycelium.contracts.events import Event, EventType, Handler
from mycelium.contracts.hivemind import (
    Conflict,
    MemoryItem,
    Modality,
    ResidencyViolation,
    validate_global_aggregate,
)

SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS memory (
  id TEXT PRIMARY KEY, company_id TEXT NOT NULL, partition_id TEXT NOT NULL, residency TEXT NOT NULL,
  modality TEXT NOT NULL, kind TEXT NOT NULL, fact_key TEXT, supersedes_id TEXT, created_at TEXT NOT NULL,
  json TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS memory_kind ON memory(company_id, kind);
CREATE INDEX IF NOT EXISTS memory_fact ON memory(company_id, fact_key);
CREATE VIRTUAL TABLE IF NOT EXISTS memory_fts USING fts5(id UNINDEXED, kind, content, meta);
CREATE TABLE IF NOT EXISTS evidence (decision_id TEXT NOT NULL, memory_id TEXT NOT NULL, ord INTEGER NOT NULL,
  PRIMARY KEY (decision_id, memory_id));
CREATE TABLE IF NOT EXISTS events (
  seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT UNIQUE NOT NULL, company_id TEXT NOT NULL, type TEXT NOT NULL,
  sim_time TEXT NOT NULL, json TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS events_company ON events(company_id, seq);
CREATE TABLE IF NOT EXISTS decisions (
  id TEXT PRIMARY KEY, company_id TEXT NOT NULL, cell_id TEXT NOT NULL, decision_type TEXT NOT NULL,
  status TEXT NOT NULL, created_at TEXT NOT NULL, json TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS decisions_company ON decisions(company_id, created_at);
CREATE TABLE IF NOT EXISTS costs (
  id TEXT PRIMARY KEY, company_id TEXT NOT NULL, cell_id TEXT NOT NULL, decision_id TEXT,
  tokens INTEGER NOT NULL, cost_usd REAL NOT NULL, wall_time TEXT NOT NULL, json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS kv (company_id TEXT NOT NULL, key TEXT NOT NULL, json TEXT NOT NULL,
  PRIMARY KEY (company_id, key));
CREATE TABLE IF NOT EXISTS memory_reads (company_id TEXT NOT NULL, reader_cell_id TEXT NOT NULL,
  memory_id TEXT NOT NULL, author_cell_id TEXT, kind TEXT, op TEXT NOT NULL, sim_time TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS memory_reads_by_reader ON memory_reads (company_id, reader_cell_id);
"""


class _Result:
    """A cursor's results, fully fetched under the database lock (fetchone/fetchall/iteration/rowcount/lastrowid)."""

    def __init__(self, rows: list, rowcount: int, lastrowid: int | None):
        self._rows, self._i, self.rowcount, self.lastrowid = rows, 0, rowcount, lastrowid

    def fetchone(self):
        if self._i >= len(self._rows):
            return None
        self._i += 1
        return self._rows[self._i - 1]

    def fetchall(self) -> list:
        rest, self._i = self._rows[self._i:], len(self._rows)
        return rest

    def __iter__(self):
        return iter(self.fetchall())


class Database:
    """Thin shared connection (check_same_thread off + a lock; v0 is single-process)."""

    def __init__(self, path: str | Path = ":memory:"):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path, check_same_thread=False, isolation_level=None)
        # Explicit shutdown is primary. Also close abandoned test or sandbox owners.
        self._release = weakref.finalize(self, self.conn.close)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        with self.lock:
            self.conn.executescript(SCHEMA)
            if self.path != ":memory:" and os.environ.get("MYCELIUM_EPHEMERAL_SQLITE", "").strip().lower() in {"1", "true", "yes", "on"}:
                self.conn.execute("PRAGMA synchronous=OFF")
                self.conn.execute("PRAGMA journal_mode=MEMORY")

    def fetchall(self, sql: str, params: tuple = ()) -> list:
        """execute + fetchall under the lock (a bare cursor read can race other threads on the shared connection)."""
        with self.lock:
            return self.conn.execute(sql, params).fetchall()

    def execute(self, sql: str, params: tuple = ()) -> "_Result":
        # Rows are fetched while the lock is held: handing out a live cursor let concurrent requests
        # interleave fetches on the shared connection (IndexError / TypeError seen under parallel reads).
        with self.lock:
            cur = self.conn.execute(sql, params)
            return _Result(cur.fetchall(), cur.rowcount, cur.lastrowid)

    def close(self) -> None:
        self._release()


# ---------------------------------------------------------------- residency

_VISIBLE: dict[Residency, set[Residency]] = {
    Residency.IN: {Residency.IN, Residency.GLOBAL},
    Residency.UAE: {Residency.UAE, Residency.GLOBAL},
    Residency.SA: {Residency.SA, Residency.GLOBAL},
    Residency.GLOBAL: {Residency.GLOBAL},
}

Emit = Callable[[EventType, str, dict], None]  # (type, company_id, payload)


def _fts_query(q: str) -> str:
    """Turn free text into a safe FTS5 OR-query of quoted terms."""
    terms = [t for t in "".join(c if c.isalnum() else " " for c in q).split() if len(t) > 1]
    return " OR ".join(f'"{t}"' for t in terms)


class SqliteHivemind:
    """Hivemind v0. ``partitions`` comes from CompanyConfig; ``emit`` receives memory/policy events."""

    def __init__(self, db: Database, partitions: list[Partition], emit: Emit | None = None):
        self.db = db
        self.partitions = {p.id: p for p in partitions}
        self.emit = emit or (lambda *_: None)

    def _residency_of(self, partition_id: str) -> Residency:
        try:
            return self.partitions[partition_id].residency
        except KeyError:
            raise ResidencyViolation(f"unknown partition {partition_id!r}") from None

    def _violation(self, company_id: str, msg: str, **payload) -> ResidencyViolation:
        self.emit(EventType.POLICY_VIOLATION, company_id, {"message": msg, **payload})
        return ResidencyViolation(msg)

    # -- write
    def write(self, item: MemoryItem, actor_cell_id: str) -> str:
        home = self._residency_of(item.partition_id)
        if item.residency != home and item.residency != Residency.GLOBAL:
            raise self._violation(
                item.company_id,
                f"{item.residency} data cannot be written to {item.partition_id} ({home})",
                memory_id=item.id, actor_cell_id=actor_cell_id,
            )
        if item.residency == Residency.GLOBAL and home != Residency.GLOBAL:
            try:
                validate_global_aggregate(item)
            except ResidencyViolation as e:
                raise self._violation(item.company_id, str(e), memory_id=item.id,
                                      actor_cell_id=actor_cell_id) from None
        if item.author_cell_id is None:
            item = item.model_copy(update={"author_cell_id": actor_cell_id})
        conflicts = self.check_contradictions(item)
        fact_key = item.metadata.get("fact_key")
        with self.db.lock:
            self.db.execute(
                "INSERT INTO memory VALUES (?,?,?,?,?,?,?,?,?,?)",
                (item.id, item.company_id, item.partition_id, item.residency.value, item.modality.value,
                 item.kind, fact_key, item.supersedes_id, item.created_at.isoformat(), item.model_dump_json()),
            )
            self.db.execute(
                "INSERT INTO memory_fts VALUES (?,?,?,?)",
                (item.id, item.kind, item.content if item.modality in (Modality.TEXT, Modality.TABLE) else "",
                 json.dumps(item.metadata, default=str)),
            )
        self.emit(EventType.MEMORY_WRITTEN, item.company_id,
                  {"memory_id": item.id, "kind": item.kind, "partition_id": item.partition_id,
                   "actor_cell_id": actor_cell_id})
        for c in conflicts:
            self.emit(EventType.MEMORY_CONFLICT, item.company_id, c.model_dump())
        return item.id

    # -- read
    def _visible(self, item_residency: Residency, requester_partition: str) -> bool:
        return item_residency in _VISIBLE[self._residency_of(requester_partition)]

    def read(self, memory_id: str, requester_partition: str) -> MemoryItem:
        row = self.db.execute("SELECT json FROM memory WHERE id=?", (memory_id,)).fetchone()
        if row is None:
            raise KeyError(memory_id)
        item = MemoryItem.model_validate_json(row["json"])
        if not self._visible(item.residency, requester_partition):
            raise self._violation(
                item.company_id, f"{requester_partition} may not read {item.residency} memory {memory_id}",
                memory_id=memory_id, requester_partition=requester_partition,
            )
        return item

    def query(self, query: str, requester_partition: str, *, partitions: list[str] | None = None,
              modalities: list[Modality] | None = None, kinds: list[str] | None = None, k: int = 10,
              company_id: str | None = None) -> list[MemoryItem]:
        allowed = [r.value for r in _VISIBLE[self._residency_of(requester_partition)]]
        where = [f"m.residency IN ({','.join('?' * len(allowed))})"]
        params: list = list(allowed)
        for col, vals in (("m.partition_id", partitions), ("m.modality", [m.value for m in modalities or []] or None),
                          ("m.kind", kinds)):
            if vals:
                where.append(f"{col} IN ({','.join('?' * len(vals))})")
                params += list(vals)
        if company_id:
            where.append("m.company_id=?")
            params.append(company_id)
        fts = _fts_query(query)
        if fts:
            sql = (f"SELECT m.json FROM memory_fts f JOIN memory m ON m.id=f.id WHERE memory_fts MATCH ? AND "
                   f"{' AND '.join(where)} ORDER BY bm25(memory_fts) LIMIT ?")
            params = [fts, *params, k]
        else:
            sql = f"SELECT m.json FROM memory m WHERE {' AND '.join(where)} ORDER BY m.created_at DESC LIMIT ?"
            params.append(k)
        return [MemoryItem.model_validate_json(r["json"]) for r in self.db.execute(sql, tuple(params))]

    def check_contradictions(self, item: MemoryItem) -> list[Conflict]:
        """v0 rule: two live items with the same ``metadata.fact_key`` but different content conflict,
        unless the new one explicitly supersedes the old."""
        key = item.metadata.get("fact_key")
        if not key:
            return []
        rows = self.db.execute(
            "SELECT id, json FROM memory WHERE company_id=? AND fact_key=? AND id NOT IN "
            "(SELECT supersedes_id FROM memory WHERE supersedes_id IS NOT NULL)",
            (item.company_id, key),
        ).fetchall()
        out = []
        for r in rows:
            if r["id"] in (item.id, item.supersedes_id):
                continue
            old = MemoryItem.model_validate_json(r["json"])
            if old.content != item.content:
                out.append(Conflict(existing_id=old.id, new_id=item.id, field=key,
                                    existing_value=old.content[:200], new_value=item.content[:200]))
        return out

    def link(self, decision_id: str, memory_ids: list[str]) -> None:
        with self.db.lock:
            start = self.db.execute("SELECT COUNT(*) FROM evidence WHERE decision_id=?", (decision_id,)).fetchone()[0]
            for i, mid in enumerate(memory_ids):
                self.db.execute("INSERT OR IGNORE INTO evidence VALUES (?,?,?)", (decision_id, mid, start + i))

    def trace(self, decision_id: str, requester_partition: str) -> list[MemoryItem]:
        rows = self.db.execute(
            "SELECT m.json FROM evidence e JOIN memory m ON m.id=e.memory_id WHERE e.decision_id=? ORDER BY e.ord",
            (decision_id,),
        ).fetchall()
        items = [MemoryItem.model_validate_json(r["json"]) for r in rows]
        return [i for i in items if self._visible(i.residency, requester_partition)]


# ---------------------------------------------------------------- events

class SqliteEventBus:
    """Durable, ordered event log + in-process fan-out. ``append`` is the sync path (used by stores)."""

    def __init__(self, db: Database):
        self.db = db
        self.handlers: dict[str, list[Handler]] = defaultdict(list)

    def append(self, event: Event) -> Event:
        with self.db.lock:
            cur = self.db.execute(
                "INSERT INTO events (id, company_id, type, sim_time, json) VALUES (?,?,?,?,?)",
                (event.id, event.company_id, event.type.value, event.sim_time.isoformat(), "{}"),
            )
            event = event.model_copy(update={"seq": cur.lastrowid})
            self.db.execute("UPDATE events SET json=? WHERE seq=?", (event.model_dump_json(), event.seq))
        return event

    async def publish(self, event: Event) -> Event:
        event = self.append(event)
        for h in [*self.handlers.get(event.type.value, []), *self.handlers.get("*", [])]:
            await h(event)
        return event

    def publish_nowait(self, event: Event) -> Event:
        """Append now; fan out on the running loop if there is one (sync callers, e.g. the hivemind)."""
        event = self.append(event)
        handlers = [*self.handlers.get(event.type.value, []), *self.handlers.get("*", [])]
        if handlers:
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                return event
            for h in handlers:
                loop.create_task(h(event))
        return event

    def subscribe(self, event_type: EventType | str, handler: Handler) -> None:
        key = event_type.value if isinstance(event_type, EventType) else event_type
        self.handlers[key].append(handler)

    def replay(self, company_id: str, since_seq: int = 0, until_sim_time: datetime | None = None) -> list[Event]:
        sql, params = "SELECT json FROM events WHERE company_id=? AND seq>?", [company_id, since_seq]
        if until_sim_time is not None:
            sql += " AND sim_time<=?"
            params.append(until_sim_time.isoformat())
        rows = self.db.execute(sql + " ORDER BY seq", tuple(params)).fetchall()
        return [Event.model_validate_json(r["json"]) for r in rows]

    def emitter(self, clock: Callable[[], datetime], source_cell_id: str | None = None) -> Emit:
        """Adapter so the Hivemind can emit events without knowing the bus."""

        def emit(etype: EventType, company_id: str, payload: dict) -> None:
            self.publish_nowait(Event(id=new_id("evt"), company_id=company_id, type=etype,
                                      source_cell_id=payload.get("actor_cell_id", source_cell_id),
                                      partition_id=payload.get("partition_id", "global"),
                                      payload=json.loads(json.dumps(payload, default=str)), sim_time=clock()))

        return emit


# ---------------------------------------------------------------- ledgers

class SqliteDecisionLedger:
    def __init__(self, db: Database):
        self.db = db
        self.version = 0     # bumped on every write: the key for ready-made answers (api/app.py keeps them in `answers`)
        self.answers: dict = {}
        self.whys: dict = {}     # ready-made 'why' pages

    def put(self, record: DecisionRecord) -> None:
        self.version += 1
        self.answers.clear()
        self.whys.clear()
        self.db.execute(
            "INSERT OR REPLACE INTO decisions VALUES (?,?,?,?,?,?,?)",
            (record.id, record.company_id, record.cell_id, record.decision_type, record.approval_status.value,
             record.created_at.isoformat(), record.model_dump_json()),
        )

    def counts_by_cell(self, company_id: str) -> dict[str, int]:
        rows = self.db.execute("SELECT cell_id, COUNT(*) AS n FROM decisions WHERE company_id=? GROUP BY cell_id", (company_id,)).fetchall()
        return {r["cell_id"]: r["n"] for r in rows}

    def get(self, decision_id: str) -> DecisionRecord:
        row = self.db.execute("SELECT json FROM decisions WHERE id=?", (decision_id,)).fetchone()
        if row is None:
            raise KeyError(decision_id)
        return DecisionRecord.model_validate_json(row["json"])

    def list(self, company_id: str, *, cell_id: str | None = None, decision_type: str | None = None,
             status: ApprovalStatus | None = None, limit: int = 100) -> list[DecisionRecord]:
        sql, params = "SELECT json FROM decisions WHERE company_id=?", [company_id]
        for col, val in (("cell_id", cell_id), ("decision_type", decision_type),
                         ("status", status.value if status else None)):
            if val is not None:
                sql += f" AND {col}=?"
                params.append(val)
        rows = self.db.execute(sql + " ORDER BY created_at DESC, rowid DESC LIMIT ?", (*params, limit)).fetchall()
        return [DecisionRecord.model_validate_json(r["json"]) for r in rows]


class SqliteCostLedger:
    def __init__(self, db: Database):
        self.db = db

    def record(self, entry: CostEntry) -> None:
        self.db.execute(
            "INSERT OR REPLACE INTO costs VALUES (?,?,?,?,?,?,?,?)",
            (entry.id, entry.company_id, entry.cell_id, entry.decision_id, entry.tokens_in + entry.tokens_out,
             entry.cost_usd, entry.wall_time.isoformat(), entry.model_dump_json()),
        )

    def summary(self, company_id: str, *, since: datetime | None = None) -> dict[str, dict[str, float]]:
        sql = ("SELECT cell_id, SUM(tokens) t, SUM(cost_usd) c, COUNT(DISTINCT decision_id) d "
               "FROM costs WHERE company_id=?")
        params: list = [company_id]
        if since is not None:
            sql += " AND wall_time>=?"
            params.append(since.isoformat())
        rows = self.db.execute(sql + " GROUP BY cell_id", tuple(params)).fetchall()
        return {r["cell_id"]: {"tokens": r["t"] or 0, "cost_usd": r["c"] or 0.0, "decisions": r["d"] or 0}
                for r in rows}

    def by_backend(self, company_id: str) -> dict[str, dict[str, float]]:
        """Calls/tokens/USD grouped by the backend prefix of the model ("agy", "gemini", "cache", "stub", "world-engine-v0")."""
        out: dict[str, dict[str, float]] = {}
        for r in self.db.execute("SELECT json FROM costs WHERE company_id=?", (company_id,)).fetchall():
            e = json.loads(r["json"])
            b = str(e.get("model", "?")).split(":", 1)[0]
            row = out.setdefault(b, {"calls": 0, "tokens": 0, "cost_usd": 0.0})
            row["calls"] += 1
            row["tokens"] += int(e.get("tokens_in", 0)) + int(e.get("tokens_out", 0))
            row["cost_usd"] += float(e.get("cost_usd", 0.0))
        return out


class SqliteKV:
    """Small JSON key-value store for runtime state (cells, sim clock, dials)."""

    def __init__(self, db: Database):
        self.db = db

    def get(self, company_id: str, key: str, default=None):
        row = self.db.execute("SELECT json FROM kv WHERE company_id=? AND key=?", (company_id, key)).fetchone()
        return default if row is None else json.loads(row["json"])

    def set(self, company_id: str, key: str, value) -> None:
        self.db.execute("INSERT OR REPLACE INTO kv VALUES (?,?,?)", (company_id, key, json.dumps(value, default=str)))
