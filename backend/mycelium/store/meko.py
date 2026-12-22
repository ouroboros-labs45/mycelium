"""Meko-backed implementation of the Hivemind storage contract (P3 adapter skeleton).

Design (per docs/interfaces-v0.md §5 & §14.4):
- Each legal ``Residency`` maps to its own isolated Meko namespace (datapack):
  ``{prefix}:in``, ``{prefix}:uae``, ``{prefix}:sa``, ``{prefix}:global``.
- ``MekoHivemind`` talks exclusively to a narrow ``MekoClient`` Protocol
  (``put`` / ``get`` / ``search`` / ``link`` / ``neighbors``) so real Meko
  transports (REST ``/api/v1`` or MCP) and in-memory fakes are drop-in.
- ``Modality.TABLE`` serialization/validation, ``metadata.fact_key``
  contradiction checks, supersession tracking, and ``link``/``trace`` evidence
  chains live in this adapter layer rather than assuming native Meko support.
- The adapter itself is stateless: all durable state lives behind ``MekoClient``,
  so constructing a fresh ``MekoHivemind`` against the same client preserves
  memories, contradictions, supersessions, and decision traces.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Protocol, runtime_checkable

from mycelium.contracts.common import Partition, Residency
from mycelium.contracts.events import EventType
from mycelium.contracts.hivemind import (
    Conflict,
    MemoryItem,
    Modality,
    ResidencyViolation,
    validate_global_aggregate,
)

# ---------------------------------------------------------------- client contract

_TOKEN_RE = re.compile(r"[A-Za-z0-9]+")

_VISIBLE: dict[Residency, set[Residency]] = {
    Residency.IN: {Residency.IN, Residency.GLOBAL},
    Residency.UAE: {Residency.UAE, Residency.GLOBAL},
    Residency.SA: {Residency.SA, Residency.GLOBAL},
    Residency.GLOBAL: {Residency.GLOBAL},
}

_REL_EVIDENCE = "evidence"
_REL_SUPERSEDED_BY = "superseded_by"

Emit = Callable[[EventType, str, dict], None]  # (type, company_id, payload)


def tokenize(text: str) -> list[str]:
    """Extract lowercase alphanumeric search terms (length > 1), matching SQLite FTS5 helper."""
    return [t for t in _TOKEN_RE.findall(text.lower()) if len(t) > 1]


def namespace_for_residency(residency: Residency, prefix: str = "mycelium") -> str:
    """Map a legal ``Residency`` boundary to its dedicated Meko namespace (datapack)."""
    return f"{prefix}:{residency.value.lower()}"


@dataclass(frozen=True)
class MekoRecord:
    """Record stored inside a single Meko namespace."""

    id: str
    namespace: str
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)
    score: float = 0.0


@runtime_checkable
class MekoClient(Protocol):
    """Minimal namespace-scoped backend contract for Meko (REST, MCP, or in-memory fake).

    Every operation is scoped to a ``namespace`` (one per ``Residency``) so residency
    isolation holds at the storage boundary.
    """

    def put(self, namespace: str, item_id: str, text: str, metadata: dict[str, Any]) -> str:
        """Store or replace ``item_id`` in ``namespace``. Returns ``item_id``."""
        ...

    def get(self, namespace: str, item_id: str) -> MekoRecord | None:
        """Fetch ``item_id`` from ``namespace``, or ``None`` if absent."""
        ...

    def search(
        self,
        namespace: str,
        query: str,
        *,
        filters: dict[str, Any] | None = None,
        k: int = 10,
    ) -> list[MekoRecord]:
        """Search ``namespace`` with optional exact/membership metadata ``filters``.

        When ``query`` has searchable terms, returns up to ``k`` matching records ranked
        by descending ``score``. When ``query`` is empty, returns up to ``k`` records
        matching ``filters`` ordered newest-first.
        """
        ...

    def link(self, namespace: str, source_id: str, target_id: str, relation: str = _REL_EVIDENCE) -> None:
        """Create an idempotent, insertion-ordered directed edge in ``namespace``."""
        ...

    def neighbors(self, namespace: str, source_id: str, *, relation: str | None = None) -> list[str]:
        """Return target ids linked from ``source_id`` in ``namespace`` in insertion order."""
        ...


# ---------------------------------------------------------------- adapter


def _index_text(item: MemoryItem) -> str:
    """Build searchable text for a MemoryItem, matching SqliteHivemind's FTS5 columns.

    TEXT and TABLE contents are indexed alongside ``kind`` and ``metadata``;
    PDF/IMAGE blob paths are excluded from content indexing.
    """
    body = item.content if item.modality in (Modality.TEXT, Modality.TABLE) else ""
    meta_str = json.dumps(item.metadata, default=str)
    return f"{item.kind}\n{body}\n{meta_str}"


def _encode_metadata(item: MemoryItem) -> dict[str, Any]:
    """Encode MemoryItem envelope + filterable fields for Meko storage.

    ``item_json`` is the lossless source of truth (including ``Modality.TABLE`` JSON).
    """
    meta: dict[str, Any] = {
        "item_json": item.model_dump_json(),
        "company_id": item.company_id,
        "partition_id": item.partition_id,
        "residency": item.residency.value,
        "modality": item.modality.value,
        "kind": item.kind,
        "created_at": item.created_at.isoformat(),
        "synthetic": item.synthetic,
    }
    fact_key = item.metadata.get("fact_key")
    if fact_key is not None:
        meta["fact_key"] = fact_key
    if item.supersedes_id is not None:
        meta["supersedes_id"] = item.supersedes_id
    return meta


def _decode_record(rec: MekoRecord) -> MemoryItem:
    return MemoryItem.model_validate_json(rec.metadata["item_json"])


class MekoHivemind:
    """Hivemind implementation backed by a ``MekoClient`` with one namespace per Residency."""

    def __init__(
        self,
        client: MekoClient,
        partitions: list[Partition],
        emit: Emit | None = None,
        *,
        namespace_prefix: str = "mycelium",
    ):
        self.client = client
        self.partitions = {p.id: p for p in partitions}
        self.emit = emit or (lambda *_: None)
        self.namespace_prefix = namespace_prefix

    def _ns(self, residency: Residency) -> str:
        return namespace_for_residency(residency, self.namespace_prefix)

    def _residency_of(self, partition_id: str) -> Residency:
        try:
            return self.partitions[partition_id].residency
        except KeyError:
            raise ResidencyViolation(f"unknown partition {partition_id!r}") from None

    def _violation(self, company_id: str, msg: str, **payload: Any) -> ResidencyViolation:
        self.emit(EventType.POLICY_VIOLATION, company_id, {"message": msg, **payload})
        return ResidencyViolation(msg)

    def _find_namespace(self, memory_id: str, residencies: Iterable[Residency]) -> str | None:
        for r in residencies:
            ns = self._ns(r)
            if self.client.get(ns, memory_id) is not None:
                return ns
        return None

    # -- write

    def write(self, item: MemoryItem, actor_cell_id: str) -> str:
        home = self._residency_of(item.partition_id)
        if item.residency != home and item.residency != Residency.GLOBAL:
            raise self._violation(
                item.company_id,
                f"{item.residency} data cannot be written to {item.partition_id} ({home})",
                memory_id=item.id,
                actor_cell_id=actor_cell_id,
            )
        if item.residency == Residency.GLOBAL and home != Residency.GLOBAL:
            try:
                validate_global_aggregate(item)
            except ResidencyViolation as e:
                raise self._violation(
                    item.company_id,
                    str(e),
                    memory_id=item.id,
                    actor_cell_id=actor_cell_id,
                ) from None

        if item.author_cell_id is None:
            item = item.model_copy(update={"author_cell_id": actor_cell_id})

        conflicts = self.check_contradictions(item)

        ns = self._ns(item.residency)
        self.client.put(ns, item.id, _index_text(item), _encode_metadata(item))

        if item.supersedes_id is not None:
            sup_ns = self._find_namespace(item.supersedes_id, _VISIBLE[item.residency]) or ns
            self.client.link(sup_ns, item.supersedes_id, item.id, relation=_REL_SUPERSEDED_BY)

        self.emit(
            EventType.MEMORY_WRITTEN,
            item.company_id,
            {
                "memory_id": item.id,
                "kind": item.kind,
                "partition_id": item.partition_id,
                "actor_cell_id": actor_cell_id,
            },
        )
        for c in conflicts:
            self.emit(EventType.MEMORY_CONFLICT, item.company_id, c.model_dump())
        return item.id

    # -- read

    def read(self, memory_id: str, requester_partition: str) -> MemoryItem:
        allowed = _VISIBLE[self._residency_of(requester_partition)]
        for r in allowed:
            rec = self.client.get(self._ns(r), memory_id)
            if rec is not None:
                return _decode_record(rec)

        # Not present in allowed namespaces: probe remaining residencies so cross-residency
        # read attempts raise ResidencyViolation and emit policy.violation (not silent KeyError).
        for r in Residency:
            if r in allowed:
                continue
            rec = self.client.get(self._ns(r), memory_id)
            if rec is not None:
                item = _decode_record(rec)
                raise self._violation(
                    item.company_id,
                    f"{requester_partition} may not read {item.residency} memory {memory_id}",
                    memory_id=memory_id,
                    requester_partition=requester_partition,
                )
        raise KeyError(memory_id)

    # -- query

    def search_knowledge(self, filename: str, document: str, query: str, requester_partition: str,
                         *, limit: int = 3) -> list[str]:
        """Search a document in the knowledge base of the requester's residency (uploaded on first use).
        A backend without a knowledge base (the in-memory fake) finds nothing."""
        add = getattr(self.client, "kb_add", None)
        if add is None:
            return []
        namespace = self._ns(self._residency_of(requester_partition))
        add(namespace, filename, document.encode())
        return self.client.kb_search(namespace, query, limit=limit)

    def query(
        self,
        query: str,
        requester_partition: str,
        *,
        partitions: list[str] | None = None,
        modalities: list[Modality] | None = None,
        kinds: list[str] | None = None,
        k: int = 10,
        company_id: str | None = None,
    ) -> list[MemoryItem]:
        allowed = _VISIBLE[self._residency_of(requester_partition)]
        if k <= 0:
            return []

        part_set = set(partitions) if partitions else None
        mod_set = set(modalities) if modalities else None
        kind_set = set(kinds) if kinds else None

        filters: dict[str, Any] = {}
        if part_set:
            filters["partition_id"] = list(part_set)
        if mod_set:
            filters["modality"] = [m.value for m in mod_set]
        if kind_set:
            filters["kind"] = list(kind_set)
        if company_id:
            filters["company_id"] = company_id

        has_terms = bool(tokenize(query))
        effective_query = query if has_terms else ""

        seen: set[str] = set()
        candidates: list[tuple[float, float, MemoryItem]] = []
        # Only query namespaces visible to requester_partition — never touch disallowed residencies.
        for r in allowed:
            hits = self.client.search(self._ns(r), effective_query, filters=filters or None, k=k)
            for rec in hits:
                if rec.id in seen:
                    continue
                item = _decode_record(rec)
                # Defense-in-depth filtering in case a backend ignores some filter keys.
                if item.residency not in allowed:
                    continue
                if part_set and item.partition_id not in part_set:
                    continue
                if mod_set and item.modality not in mod_set:
                    continue
                if kind_set and item.kind not in kind_set:
                    continue
                if company_id and item.company_id != company_id:
                    continue
                seen.add(item.id)
                candidates.append((rec.score, item.created_at.timestamp(), item))

        if has_terms:
            candidates.sort(key=lambda t: (-t[0], -t[1]))
        else:
            candidates.sort(key=lambda t: -t[1])
        return [item for _, _, item in candidates[:k]]

    # -- contradictions

    def check_contradictions(self, item: MemoryItem) -> list[Conflict]:
        """Adapter-layer rule: two live items with the same ``metadata.fact_key`` but
        different content conflict, unless the new one explicitly supersedes the old."""
        key = item.metadata.get("fact_key")
        if not key:
            return []

        out: list[Conflict] = []
        seen: set[str] = set()
        for r in _VISIBLE[item.residency]:
            ns = self._ns(r)
            hits = self.client.search(
                ns,
                "",
                filters={"company_id": item.company_id, "fact_key": key},
                k=10_000,
            )
            for rec in hits:
                if rec.id in seen or rec.id in (item.id, item.supersedes_id):
                    continue
                seen.add(rec.id)
                old = _decode_record(rec)
                if old.company_id != item.company_id or old.metadata.get("fact_key") != key:
                    continue
                if self.client.neighbors(ns, old.id, relation=_REL_SUPERSEDED_BY):
                    continue
                if old.content != item.content:
                    out.append(
                        Conflict(
                            existing_id=old.id,
                            new_id=item.id,
                            field=key,
                            existing_value=old.content[:200],
                            new_value=item.content[:200],
                        )
                    )
        return out

    # -- evidence links & trace

    def link(self, decision_id: str, memory_ids: list[str]) -> None:
        """Attach evidence memory ids to a decision.

        Links store opaque ids only (no content/PII) in the GLOBAL namespace so cross-partition
        evidence order is preserved while ``trace()`` only fetches records from allowed namespaces.
        """
        links_ns = self._ns(Residency.GLOBAL)
        for mid in memory_ids:
            self.client.link(links_ns, decision_id, mid, relation=_REL_EVIDENCE)

    def trace(self, decision_id: str, requester_partition: str) -> list[MemoryItem]:
        """Evidence chain for the glass box, residency-filtered like ``query()``."""
        allowed = _VISIBLE[self._residency_of(requester_partition)]
        allowed_namespaces = [self._ns(r) for r in allowed]
        linked_ids = self.client.neighbors(self._ns(Residency.GLOBAL), decision_id, relation=_REL_EVIDENCE)

        out: list[MemoryItem] = []
        for mid in linked_ids:
            for ns in allowed_namespaces:
                rec = self.client.get(ns, mid)
                if rec is not None:
                    item = _decode_record(rec)
                    if item.residency in allowed:
                        out.append(item)
                    break
        return out
