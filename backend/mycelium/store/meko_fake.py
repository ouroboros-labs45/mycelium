"""In-memory implementation of ``MekoClient`` for offline development and tests (no network)."""

from __future__ import annotations

import math
import threading
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any

from .meko import MekoRecord, tokenize


@dataclass
class _Entry:
    id: str
    namespace: str
    text: str
    metadata: dict[str, Any]
    term_counts: Counter[str]
    doc_len: int
    seq: int


def _matches_filters(metadata: dict[str, Any], filters: dict[str, Any] | None) -> bool:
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


class InMemoryMekoClient:
    """Thread-safe, namespace-isolated in-memory fake satisfying ``MekoClient``."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._seq = 0
        self._records: dict[str, dict[str, _Entry]] = defaultdict(dict)
        self._edges: dict[str, dict[tuple[str, str], list[str]]] = defaultdict(lambda: defaultdict(list))

    def put(self, namespace: str, item_id: str, text: str, metadata: dict[str, Any]) -> str:
        tokens = tokenize(text)
        counts = Counter(tokens)
        with self._lock:
            self._seq += 1
            self._records[namespace][item_id] = _Entry(
                id=item_id,
                namespace=namespace,
                text=text,
                metadata=dict(metadata),
                term_counts=counts,
                doc_len=len(tokens),
                seq=self._seq,
            )
        return item_id

    def get(self, namespace: str, item_id: str) -> MekoRecord | None:
        with self._lock:
            entry = self._records.get(namespace, {}).get(item_id)
            if entry is None:
                return None
            return MekoRecord(
                id=entry.id,
                namespace=entry.namespace,
                text=entry.text,
                metadata=dict(entry.metadata),
            )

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
        query_terms = list(dict.fromkeys(tokenize(query)))

        with self._lock:
            bucket = self._records.get(namespace)
            if not bucket:
                return []
            all_entries = list(bucket.values())

        filtered = [e for e in all_entries if _matches_filters(e.metadata, filters)]
        if not filtered:
            return []

        if not query_terms:
            filtered.sort(key=lambda e: (str(e.metadata.get("created_at", "")), e.seq), reverse=True)
            return [
                MekoRecord(id=e.id, namespace=e.namespace, text=e.text, metadata=dict(e.metadata), score=0.0)
                for e in filtered[:k]
            ]

        # Lightweight BM25-like scoring over the namespace (OR semantics across query terms).
        n_docs = len(all_entries)
        avg_len = sum(e.doc_len for e in all_entries) / n_docs if n_docs else 1.0
        avg_len = max(avg_len, 1.0)
        df = {t: sum(1 for e in all_entries if e.term_counts.get(t, 0) > 0) for t in query_terms}

        k1 = 1.5
        b = 0.75
        scored: list[tuple[float, str, int, _Entry]] = []
        for e in filtered:
            score = 0.0
            for t in query_terms:
                tf = e.term_counts.get(t, 0)
                if tf <= 0:
                    continue
                idf = math.log(1.0 + (n_docs - df[t] + 0.5) / (df[t] + 0.5))
                denom = tf + k1 * (1.0 - b + b * (e.doc_len / avg_len))
                score += idf * ((tf * (k1 + 1.0)) / denom)
            if score > 0.0:
                scored.append((score, str(e.metadata.get("created_at", "")), e.seq, e))

        scored.sort(key=lambda row: (row[0], row[1], row[2]), reverse=True)
        return [
            MekoRecord(id=e.id, namespace=e.namespace, text=e.text, metadata=dict(e.metadata), score=score)
            for score, _, _, e in scored[:k]
        ]

    def link(self, namespace: str, source_id: str, target_id: str, relation: str = "evidence") -> None:
        with self._lock:
            targets = self._edges[namespace][(source_id, relation)]
            if target_id not in targets:
                targets.append(target_id)

    def neighbors(self, namespace: str, source_id: str, *, relation: str | None = None) -> list[str]:
        with self._lock:
            ns_edges = self._edges.get(namespace)
            if not ns_edges:
                return []
            if relation is not None:
                return list(ns_edges.get((source_id, relation), ()))
            out: list[str] = []
            seen: set[str] = set()
            for (src, _), targets in ns_edges.items():
                if src != source_id:
                    continue
                for tid in targets:
                    if tid not in seen:
                        seen.add(tid)
                        out.append(tid)
            return out

    # -- inspection helpers for tests / diagnostics

    def namespaces(self) -> frozenset[str]:
        with self._lock:
            return frozenset(self._records.keys()) | frozenset(self._edges.keys())

    def count(self, namespace: str) -> int:
        with self._lock:
            return len(self._records.get(namespace, {}))
