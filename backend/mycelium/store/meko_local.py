"""Real ``MekoClient`` over Meko's REST API (Meko Local, ``/api/v1``).

What Meko gives us (verified against ``yugabyte/meko`` v1.20261215.0 on linux/arm64, see
``docs/research/meko-notes.md`` for the findings):

- one **datapack** per ``Residency`` namespace (hard isolation, the adapter's job to enforce rules);
- ``POST /datapacks/{id}/memories``: stores text verbatim plus an arbitrary JSON ``metadata`` object
  (a 120 KB envelope round-trips); Meko picks the memory's UUID, so we keep ``item_id`` in metadata;
- ``POST /datapacks/{id}/search``: semantic search that returns each memory's metadata and accepts
  ``filters`` (equality, any-of lists, AND across keys). Weak matches (cosine < 0.2) are dropped, so an
  empty or generic query returns nothing;
- ``GET /memories``: newest-first listing, but without metadata.

What it does not give us, and how this client covers it:

- **Empty-query listing** (the cells' "newest N of kind X"), **lookup by our item id** and the
  **evidence/supersession graph** need metadata-aware listing and edges, which Meko does not expose.
  They live in a small SQLite *sidecar* inside this client (``items`` + ``edges``). The adapter above
  stays stateless, as ``MekoHivemind`` requires: all durable state is behind ``MekoClient``.
- **Exact terms** (order ids, names) are weak spots for embeddings, so keyword queries are *hybrid*:
  Meko's semantic hits first, then exact-term matches from the sidecar fill any remaining slots.

Meko Cloud's search takes no ``filters``; this client therefore always re-applies filters locally and
only sends them when ``send_filters`` is true (Meko Local).

Standard library only (no new dependency). Credentials come from the caller or ``MEKO_TOKEN``
and are never logged.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from typing import Any, Callable

from .meko import MekoRecord, tokenize

Request = Callable[[str, str, "dict[str, Any] | None"], "tuple[int, Any]"]
Upload = Callable[[str, "dict[str, str]", str, bytes], None]

DEFAULT_URL = "http://127.0.0.1:7777"
_RETRY_STATUSES = frozenset({429, 502, 503, 504})
_MAX_SEARCH_LIMIT = 1000  # largest limit Meko Local accepted in testing

_SCHEMA = """
CREATE TABLE IF NOT EXISTS datapacks (
  namespace TEXT PRIMARY KEY,
  datapack_id TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS items (
  seq INTEGER PRIMARY KEY AUTOINCREMENT,
  namespace TEXT NOT NULL,
  item_id TEXT NOT NULL,
  meko_id TEXT NOT NULL,
  text TEXT NOT NULL,
  metadata TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT '',
  UNIQUE (namespace, item_id)
);
CREATE INDEX IF NOT EXISTS items_ns_created ON items (namespace, created_at DESC, seq DESC);
CREATE TABLE IF NOT EXISTS edges (
  seq INTEGER PRIMARY KEY AUTOINCREMENT,
  namespace TEXT NOT NULL,
  source_id TEXT NOT NULL,
  relation TEXT NOT NULL,
  target_id TEXT NOT NULL,
  UNIQUE (namespace, source_id, relation, target_id)
);
"""


class MekoError(RuntimeError):
    """A Meko call failed. ``status`` is the HTTP status (0 for a transport error)."""

    def __init__(self, status: int, message: str):
        super().__init__(f"meko {status}: {message}")
        self.status = status


def _urllib_request(base_url: str, token: str, timeout: float) -> Request:
    base = base_url.rstrip("/")
    if not base.endswith("/api/v1"):
        base += "/api/v1"

    def call(method: str, path: str, body: dict[str, Any] | None = None) -> tuple[int, Any]:
        req = urllib.request.Request(
            base + path,
            method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                try:
                    return resp.status, (json.loads(raw) if raw else None)
                except ValueError:
                    raise MekoError(resp.status, f"not a Meko API reply at {base}{path} (wrong MEKO_URL?)") from None
        except urllib.error.HTTPError as e:
            raw = e.read()
            try:
                return e.code, json.loads(raw)
            except (ValueError, TypeError):
                return e.code, raw.decode("utf-8", "replace")[:300]
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise MekoError(0, f"transport error: {e}") from None

    return call


def _urllib_upload(base_url: str, timeout: float) -> Upload:
    """Send a file to the one-time link Meko hands out. The link's ticket is the credential: no token goes with it."""

    def send(url: str, fields: dict[str, str], filename: str, data: bytes) -> None:
        if urllib.parse.urlsplit(url).netloc != urllib.parse.urlsplit(base_url).netloc:
            raise MekoError(0, "Meko offered an upload link on another host; not sending the file")
        boundary = uuid.uuid4().hex
        body = b"".join(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
                        for k, v in fields.items())
        body += (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
                 "Content-Type: text/markdown\r\n\r\n").encode() + data + f"\r\n--{boundary}--\r\n".encode()
        req = urllib.request.Request(url, data=body, method="POST",
                                     headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
        try:
            urllib.request.urlopen(req, timeout=timeout).close()
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise MekoError(getattr(e, "code", 0), f"upload failed: {e}") from None

    return send


def _matches(metadata: dict[str, Any], filters: dict[str, Any] | None) -> bool:
    """Same semantics as the in-memory fake: scalar equality, or any-of for lists/tuples/sets."""
    if not filters:
        return True
    for key, expected in filters.items():
        actual = metadata.get(key)
        if isinstance(expected, (list, tuple, set, frozenset)):
            if actual not in expected:
                return False
        elif actual != expected:
            return False
    return True


def _meko_filters(filters: dict[str, Any] | None) -> dict[str, Any] | None:
    if not filters:
        return None
    return {k: (sorted(v, key=str) if isinstance(v, (set, frozenset, tuple)) else v) for k, v in filters.items()}


class MekoLocalClient:
    """``MekoClient`` backed by a running Meko (Local by default) plus a durable SQLite sidecar."""

    def __init__(
        self,
        base_url: str | None = None,
        token: str | None = None,
        *,
        sidecar_path: str = ":memory:",
        agent_id: str = "mycelium",
        request: Request | None = None,
        upload: Upload | None = None,
        send_filters: bool = True,
        min_score: float = 0.2,
        timeout: float = 60.0,
        retries: int = 3,
        backoff: float = 0.5,
    ):
        base_url = base_url or os.environ.get("MEKO_URL") or DEFAULT_URL
        if request is None:
            token = token or os.environ.get("MEKO_TOKEN")
            if not token:
                raise MekoError(0, "no Meko token: pass token= or set MEKO_TOKEN (see `meko token`)")
            request = _urllib_request(base_url, token, timeout)
        self._request = request
        self._upload = upload or _urllib_upload(base_url, timeout)
        self._documents: set[tuple[str, str]] = set()  # (namespace, sha256) already indexed
        self.agent_id = agent_id
        self.send_filters = send_filters
        # Meko returns loosely related memories too. Measured on Meko Local 1.20261215.0: relevant hits
        # scored 0.23-0.42, unrelated ones 0.10-0.16, so 0.2 keeps the former and drops the latter.
        self.min_score = min_score
        self._retries = retries
        self._backoff = backoff
        self._lock = threading.RLock()
        self._db = sqlite3.connect(sidecar_path, check_same_thread=False, isolation_level=None)
        self._db.executescript(_SCHEMA)
        self._datapacks: dict[str, str] = dict(self._db.execute("SELECT namespace, datapack_id FROM datapacks"))

    # ------------------------------------------------------------------ transport

    def _call(self, method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        attempt = 0
        while True:
            try:
                status, payload = self._request(method, path, body)
            except MekoError as e:
                if e.status == 0 and attempt < self._retries:
                    status, payload = 0, None
                else:
                    raise
            if status and 200 <= status < 300:
                return payload.get("data") if isinstance(payload, dict) and "data" in payload else payload
            if status in _RETRY_STATUSES or status == 0:
                if attempt < self._retries:
                    time.sleep(self._backoff * (2**attempt))
                    attempt += 1
                    continue
            msg = payload
            if isinstance(payload, dict):
                err = payload.get("error")
                msg = err.get("message") if isinstance(err, dict) else (err or payload)
            raise MekoError(status, str(msg)[:300])

    def _datapack(self, namespace: str) -> str:
        with self._lock:
            known = self._datapacks.get(namespace)
            if known:
                return known
            rows = self._call("GET", "/datapacks") or []
            dp = next((r.get("datapack_id") for r in rows if r.get("datapack_name") == namespace), None)
            if dp is None:
                created = self._call("POST", "/datapacks", {"name": namespace})
                dp = created["datapack_id"]
            self._db.execute("INSERT OR REPLACE INTO datapacks (namespace, datapack_id) VALUES (?, ?)", (namespace, dp))
            self._datapacks[namespace] = dp
            return dp

    # ------------------------------------------------------------------ MekoClient

    def put(self, namespace: str, item_id: str, text: str, metadata: dict[str, Any]) -> str:
        dp = self._datapack(namespace)
        meta = {**metadata, "item_id": item_id}
        added = self._call(
            "POST",
            f"/datapacks/{dp}/memories",
            {"text": text, "agent_id": self.agent_id, "conversation_id": "", "metadata": meta},
        )
        results = (added or {}).get("results") or []
        if not results or not results[0].get("id"):
            raise MekoError(0, f"memory_add stored nothing for {item_id!r}")
        meko_id = results[0]["id"]
        created_at = str(metadata.get("created_at", ""))
        with self._lock:
            old = self._db.execute(
                "SELECT meko_id FROM items WHERE namespace = ? AND item_id = ?", (namespace, item_id)
            ).fetchone()
            self._db.execute(
                "INSERT INTO items (namespace, item_id, meko_id, text, metadata, created_at) VALUES (?,?,?,?,?,?) "
                "ON CONFLICT (namespace, item_id) DO UPDATE SET meko_id=excluded.meko_id, text=excluded.text, "
                "metadata=excluded.metadata, created_at=excluded.created_at, seq=(SELECT MAX(seq)+1 FROM items)",
                (namespace, item_id, meko_id, text, json.dumps(metadata, default=str), created_at),
            )
        if old and old[0] != meko_id:  # replace = add new, then drop the old copy (never lose the item)
            try:
                self._call("DELETE", f"/memories/{old[0]}?datapack_id={urllib.parse.quote(dp)}")
            except MekoError as e:
                if e.status != 404:
                    raise
        return item_id

    def _row_to_record(self, row: tuple, score: float = 0.0) -> MekoRecord:
        namespace, item_id, text, metadata = row
        return MekoRecord(
            id=item_id,
            namespace=namespace,
            text=text,
            metadata=json.loads(metadata),
            score=score,
        )

    def get(self, namespace: str, item_id: str) -> MekoRecord | None:
        with self._lock:
            row = self._db.execute(
                "SELECT namespace, item_id, text, metadata FROM items WHERE namespace = ? AND item_id = ?",
                (namespace, item_id),
            ).fetchone()
        return self._row_to_record(row) if row else None

    def _scan(self, namespace: str, filters: dict[str, Any] | None, limit: int | None) -> list[tuple]:
        """Newest-first sidecar rows for ``namespace`` matching ``filters`` (SQL narrows, Python confirms)."""
        where, args = ["namespace = ?"], [namespace]
        for key, expected in (filters or {}).items():
            path = f"$.{key}"
            if isinstance(expected, (list, tuple, set, frozenset)):
                vals = list(expected)
                if not vals:
                    return []
                where.append(f"json_extract(metadata, ?) IN ({','.join('?' * len(vals))})")
                args += [path, *vals]
            else:
                where.append("json_extract(metadata, ?) IS ?")
                args += [path, expected]
        sql = (
            "SELECT namespace, item_id, text, metadata FROM items WHERE "
            + " AND ".join(where)
            + " ORDER BY created_at DESC, seq DESC"
        )
        if limit is not None:
            sql += " LIMIT ?"
            args.append(limit)
        with self._lock:
            rows = self._db.execute(sql, args).fetchall()
        return [r for r in rows if _matches(json.loads(r[3]), filters)]

    def search(
        self,
        namespace: str,
        query: str,
        *,
        filters: dict[str, Any] | None = None,
        k: int = 10,
    ) -> list[MekoRecord]:
        if k <= 0:
            return []
        terms = list(dict.fromkeys(tokenize(query)))
        if not terms:  # listing: newest-first from the sidecar (Meko search drops generic queries)
            return [self._row_to_record(r) for r in self._scan(namespace, filters, k)]

        dp = self._datapack(namespace)
        body: dict[str, Any] = {
            "query": query,
            "limit": min(max(k * 3, k + 20), _MAX_SEARCH_LIMIT),
            "agent_id": self.agent_id,
            "conversation_id": "",
        }
        meko_filters = _meko_filters(filters)
        if self.send_filters and meko_filters:
            body["filters"] = meko_filters
        data = self._call("POST", f"/datapacks/{dp}/search", body) or {}
        hits = ((data.get("results") or {}).get("memory")) or []

        out: list[MekoRecord] = []
        seen: set[str] = set()
        for hit in hits:
            item_id = (hit.get("metadata") or {}).get("item_id")
            if not item_id or item_id in seen or float(hit.get("score") or 0.0) < self.min_score:
                continue
            with self._lock:
                row = self._db.execute(
                    "SELECT namespace, item_id, text, metadata, meko_id FROM items WHERE namespace = ? AND item_id = ?",
                    (namespace, item_id),
                ).fetchone()
            if row is None or row[4] != hit.get("id"):  # stale copy of a replaced item
                continue
            if not _matches(json.loads(row[3]), filters):
                continue
            seen.add(item_id)
            out.append(self._row_to_record(row[:4], score=float(hit.get("score") or 0.0)))
            if len(out) >= k:
                return out

        # Hybrid fill: exact-term matches Meko's embeddings missed (ids, names), ranked after semantic hits.
        term_set = set(terms)
        for row in self._scan(namespace, filters, None):
            if row[1] in seen:
                continue
            doc_terms = set(tokenize(row[2]))
            overlap = len(term_set & doc_terms)
            if overlap:
                seen.add(row[1])
                out.append(self._row_to_record(row, score=0.01 * overlap / len(term_set)))
                if len(out) >= k:
                    break
        return out

    def link(self, namespace: str, source_id: str, target_id: str, relation: str = "evidence") -> None:
        with self._lock:
            self._db.execute(
                "INSERT OR IGNORE INTO edges (namespace, source_id, relation, target_id) VALUES (?,?,?,?)",
                (namespace, source_id, relation, target_id),
            )

    def neighbors(self, namespace: str, source_id: str, *, relation: str | None = None) -> list[str]:
        sql = "SELECT target_id FROM edges WHERE namespace = ? AND source_id = ?"
        args: list[Any] = [namespace, source_id]
        if relation is not None:
            sql += " AND relation = ?"
            args.append(relation)
        with self._lock:
            rows = self._db.execute(sql + " ORDER BY seq", args).fetchall()
        return list(dict.fromkeys(r[0] for r in rows))

    # ------------------------------------------------------------------ knowledge base

    def kb_add(self, namespace: str, filename: str, data: bytes, *, wait: float = 60.0) -> None:
        """Upload a document to the datapack's knowledge base and wait until it is searchable. Meko stores the
        same bytes once, so asking again is cheap."""
        digest = hashlib.sha256(data).hexdigest()
        if (namespace, digest) in self._documents:
            return
        base = f"/datapacks/{self._datapack(namespace)}/knowledge-bases"
        offer = self._call("POST", f"{base}/upload-url",
                           {"filename": filename, "size": len(data), "content_hash": digest, "client": self.agent_id})
        if not offer.get("already_uploaded"):
            self._upload(offer["url"], offer.get("fields") or {}, filename, data)
        status = f"{base}/document-status?document_key={urllib.parse.quote(offer['key'], safe='')}"
        deadline = time.monotonic() + wait
        while (state := self._call("GET", status).get("state")) != "completed":
            if state == "failed" or time.monotonic() > deadline:
                raise MekoError(0, f"knowledge base could not index {filename}: {state}")
            time.sleep(0.2)
        self._documents.add((namespace, digest))

    def kb_search(self, namespace: str, query: str, *, limit: int = 3) -> list[str]:
        """The best-matching chunks of the datapack's documents, best first."""
        data = self._call("POST", f"/datapacks/{self._datapack(namespace)}/search",
                          {"query": query, "force_source": "knowledge_base", "limit": limit,
                           "agent_id": self.agent_id, "conversation_id": ""}) or {}
        hits = ((data.get("results") or {}).get("knowledge_base")) or []
        return [h["chunk_text"] for h in hits[:limit] if h.get("chunk_text")]

    # ------------------------------------------------------------------ diagnostics

    def close(self) -> None:
        with self._lock:
            self._db.close()

    def count(self, namespace: str) -> int:
        with self._lock:
            return self._db.execute("SELECT COUNT(*) FROM items WHERE namespace = ?", (namespace,)).fetchone()[0]


def client_from_env(sidecar_path: str | None = None) -> MekoLocalClient:
    """Build a client from ``MEKO_URL`` / ``MEKO_TOKEN`` / ``MEKO_SIDECAR`` (default ``var/meko_sidecar.db``)."""
    return MekoLocalClient(
        sidecar_path=sidecar_path or os.environ.get("MEKO_SIDECAR") or "var/meko_sidecar.db",
    )
