"""`python -m mycelium.api.run` -> glass box on http://127.0.0.1:8765 (localhost only; override host with MYCELIUM_HOST inside containers)."""

import os

import uvicorn

from .app import create_app


def main() -> None:
    host = os.environ.get("MYCELIUM_HOST", "127.0.0.1")
    port = int(os.environ.get("MYCELIUM_PORT") or os.environ.get("PORT") or "8765")
    uvicorn.run(create_app(), host=host, port=port)


if __name__ == "__main__":
    main()
