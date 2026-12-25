"""In-process stand-in for Meko Local's REST API, modelled on behaviour observed against a real
Meko 1.20261215.0 (linux/arm64): Meko-chosen UUIDs, arbitrary metadata echoed back with ``meko_*``
keys added, filtered semantic search that drops weak matches and returns nothing for generic queries.

It is a test double for ``MekoLocalClient``'s transport; the live parity tests (``MEKO_TOKEN`` set)
run the same suite against a real Meko.
"""

from __future__ import annotations

import uuid
from typing import Any

from mycelium.store.meko import tokenize


def _ok(data: Any, status: int = 200) -> tuple[int, Any]:
    return status, {"data": data}


class StubMeko:
    def __init__(self, *, honor_filters: bool = True, fail_first: dict[str, int] | None = None):
        self.honor_filters = honor_filters
        self.datapacks: dict[str, str] = {}  # id -> name
        self.memories: dict[str, dict[str, dict[str, Any]]] = {}  # dp -> memory id -> record
        self.calls: list[tuple[str, str]] = []
        self.documents: dict[str, str] = {}  # upload key -> text
        self._tick = 0
        self._fail_first = dict(fail_first or {})  # "METHOD path-prefix" -> remaining 503s

    def __call__(self, method: str, path: str, body: dict[str, Any] | None = None) -> tuple[int, Any]:
        self.calls.append((method, path))
        for key, left in list(self._fail_first.items()):
            m, prefix = key.split(" ", 1)
            if left > 0 and method == m and path.startswith(prefix):
                self._fail_first[key] = left - 1
                return 503, "busy"
        route, _, query = path.partition("?")
        parts = route.strip("/").split("/")
        if parts[:2] == ["", ""]:
            parts = parts[2:]

        if method == "GET" and parts == ["datapacks"]:
            return _ok([{"datapack_id": i, "datapack_name": n} for i, n in self.datapacks.items()])
        if method == "POST" and parts == ["datapacks"]:
            dp = str(uuid.uuid4())
            self.datapacks[dp] = (body or {})["name"]
            self.memories[dp] = {}
            return _ok({"datapack_id": dp, "name": body["name"]}, 201)
        if len(parts) == 3 and parts[0] == "datapacks" and parts[2] == "memories" and method == "POST":
            dp = parts[1]
            if dp not in self.memories:
                return 404, "no such datapack"
            self._tick += 1
            mid = str(uuid.uuid4())
            meta = dict((body or {}).get("metadata") or {})
            meta.update({"meko_agent_id": body.get("agent_id", ""), "meko_datapack_id": dp})
            self.memories[dp][mid] = {"id": mid, "memory": body["text"], "metadata": meta, "tick": self._tick}
            return _ok({"results": [{"id": mid, "memory": body["text"], "event": "ADD"}]})
        if len(parts) == 3 and parts[0] == "datapacks" and parts[2] == "search" and method == "POST":
            return self._search(parts[1], body or {})
        if len(parts) == 2 and parts[0] == "memories" and method == "DELETE":
            dp = dict(p.split("=", 1) for p in query.split("&") if "=" in p).get("datapack_id", "")
            if parts[1] in self.memories.get(dp, {}):
                del self.memories[dp][parts[1]]
                return _ok({"id": parts[1]})
            return 404, "memory not found"
        if len(parts) == 4 and parts[0] == "datapacks" and parts[2] == "knowledge-bases":
            dp = parts[1]
            if parts[3] == "upload-url" and method == "POST":
                key = f"{dp}/{body['content_hash']}/{body['filename']}"
                if key in self.documents:
                    return _ok({"url": "", "key": key, "already_uploaded": True})
                return _ok({"url": f"stub://upload/{key}", "key": key, "fields": {"key": key},
                            "already_uploaded": False})
            if parts[3] == "document-status" and method == "GET":
                return _ok({"state": "completed"})
        return 404, f"unrouted {method} {path}"

    def upload(self, url: str, fields: dict[str, str], filename: str, data: bytes) -> None:
        self.documents[fields["key"]] = data.decode()

    def _search_documents(self, dp: str, body: dict[str, Any]) -> tuple[int, Any]:
        """One chunk per ``##`` section, ranked by shared words."""
        q_terms = set(tokenize(body.get("query", "")))
        chunks = [f"Section: doc > {section.strip()}"
                  for key, text in self.documents.items() if key.startswith(dp + "/")
                  for section in text.split("\n## ")[1:]]
        chunks.sort(key=lambda c: -len(q_terms & set(tokenize(c))))
        return _ok({"results": {"knowledge_base": [{"chunk_text": c} for c in chunks[: body.get("limit", 3)]],
                                "memory": []}})

    def _search(self, dp: str, body: dict[str, Any]) -> tuple[int, Any]:
        if body.get("force_source") == "knowledge_base":
            return self._search_documents(dp, body)
        q_terms = set(tokenize(body.get("query", "")))
        filters = body.get("filters") if self.honor_filters else None
        hits = []
        for rec in self.memories.get(dp, {}).values():
            meta = rec["metadata"]
            if filters and any(
                (meta.get(k) not in v) if isinstance(v, list) else (meta.get(k) != v) for k, v in filters.items()
            ):
                continue
            overlap = len(q_terms & set(tokenize(rec["memory"])))
            if overlap:  # stand-in for "cosine >= 0.2": weak matches are dropped entirely
                hits.append({**rec, "score": overlap / max(len(q_terms), 1)})
        hits.sort(key=lambda h: (-h["score"], -h["tick"]))
        return _ok({"results": {"knowledge_base": [], "memory": hits[: body.get("limit", 10)]}})
