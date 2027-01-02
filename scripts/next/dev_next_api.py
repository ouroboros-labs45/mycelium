"""Local dev server for the redesign: only the engine's /api/next/* routes, on 127.0.0.1:8765.

Run from the repo root:  PYTHONPATH=backend python -m uvicorn scripts.next.dev_next_api:app --host 127.0.0.1 --port 8765
(or `python scripts/next/dev_next_api.py [port]`; point Vite at another port with MYCELIUM_API=http://127.0.0.1:PORT). The Vite dev server proxies /api to this port.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from fastapi import FastAPI  # noqa: E402

from mycelium.next.api import create_next_app  # noqa: E402

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/api/next", create_next_app())

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]) if len(sys.argv) > 1 else 8765)
