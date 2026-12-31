"""`python -m mycelium.api.run` -> glass box on http://127.0.0.1:8765 (localhost only; override host with MYCELIUM_HOST inside containers).

Both demo businesses are available by default. MYCELIUM_SEED selects the default business.
Set MYCELIUM_BUSINESSES=single for a headless single-seed API."""

import os

import uvicorn

from .app import create_app


def main() -> None:
    host = os.environ.get("MYCELIUM_HOST", "127.0.0.1")
    port = int(os.environ.get("MYCELIUM_PORT") or os.environ.get("PORT") or "8765")
    businesses = os.getenv("MYCELIUM_BUSINESSES", "").strip()
    if businesses == "single":
        app = create_app()
    else:
        from .multi import create_multi_app
        ids = [x.strip() for x in (businesses or "biryani,umrah").split(",") if x.strip()]
        seed = os.getenv("MYCELIUM_SEED")
        app = create_multi_app(ids, default=seed if seed in ids else None)
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
