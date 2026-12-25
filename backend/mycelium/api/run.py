"""`python -m mycelium.api.run` -> glass box on http://127.0.0.1:8765 (localhost only; override host with MYCELIUM_HOST inside containers).

MYCELIUM_BUSINESSES=biryani,umrah serves both in one process (see api/multi.py); unset = the single MYCELIUM_SEED app as before."""

import os

import uvicorn

from .app import create_app


def main() -> None:
    host = os.environ.get("MYCELIUM_HOST", "127.0.0.1")
    port = int(os.environ.get("MYCELIUM_PORT") or os.environ.get("PORT") or "8765")
    if os.environ.get("MYCELIUM_BUSINESSES", "").strip():  # e.g. biryani,umrah: one process, one database per business
        from .multi import create_multi_app
        uvicorn.run(create_multi_app(), host=host, port=port)
        return
    uvicorn.run(create_app(), host=host, port=port)


if __name__ == "__main__":
    main()
