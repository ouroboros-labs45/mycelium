"""`python -m mycelium.api.run` -> glass box on http://127.0.0.1:8765 (localhost only)."""

import os

import uvicorn

from .app import create_app


def main() -> None:
    uvicorn.run(create_app(), host="127.0.0.1", port=int(os.environ.get("MYCELIUM_PORT", "8765")))


if __name__ == "__main__":
    main()
