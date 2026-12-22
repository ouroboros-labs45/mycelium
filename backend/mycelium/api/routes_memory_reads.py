"""Who read whose memory: cross-cell memory traces for the glass box (ContextCon evidence)."""
from __future__ import annotations

from typing import Callable

from fastapi import APIRouter


def memory_reads_router(get_org: Callable) -> APIRouter:
    router = APIRouter(prefix="/api/memory-reads", tags=["memory"])

    @router.get("")
    def reads(limit: int = 50):
        org = get_org()
        names = {cid: c.name for cid, c in org.cells.items()}
        # Raw data enters through the orchestrator (ingest). Reading it is not one cell reusing another's work,
        # so it is counted apart: "cross_cell" means a worker read memory another worker cell wrote.
        ingest = {cid for cid, c in org.cells.items() if c.role.value in ("orchestrator",)} | {None}
        rows = org.db.execute(
            "SELECT reader_cell_id r, author_cell_id a, COUNT(*) n, COUNT(DISTINCT memory_id) items, "
            "GROUP_CONCAT(DISTINCT kind) kinds FROM memory_reads WHERE company_id=? GROUP BY r, a ORDER BY n DESC",
            (org.config.id,)).fetchall()
        edges = [{"reader_cell_id": x["r"], "reader": names.get(x["r"], x["r"]),
                  "author_cell_id": x["a"], "author": "ingest" if x["a"] in ingest else names.get(x["a"], x["a"]),
                  "reads": x["n"], "distinct_items": x["items"], "kinds": sorted((x["kinds"] or "").split(",")),
                  "cross_cell": x["a"] not in ingest and x["a"] != x["r"]} for x in rows]
        skip = sorted(a for a in ingest if a)
        marks = ",".join("?" * len(skip)) or "''"
        recent = [dict(x) for x in org.db.execute(
            "SELECT reader_cell_id, author_cell_id, memory_id, kind, op, sim_time FROM memory_reads "
            "WHERE company_id=? AND author_cell_id IS NOT NULL AND author_cell_id != reader_cell_id "
            f"AND author_cell_id NOT IN ({marks}) ORDER BY rowid DESC LIMIT ?",
            (org.config.id, *skip, limit)).fetchall()]
        total = sum(e["reads"] for e in edges)
        cross = sum(e["reads"] for e in edges if e["cross_cell"])
        return {"edges": edges, "recent_cross_cell": recent,
                "totals": {"reads": total, "cross_cell_reads": cross,
                           "ingest_reads": sum(e["reads"] for e in edges if e["author"] == "ingest"),
                           "cross_cell_share": round(cross / total, 3) if total else 0.0}}

    return router
