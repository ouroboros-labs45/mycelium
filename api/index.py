"""Vercel Python ASGI entrypoint for Mycelium (both businesses, public cached mode, /tmp-only writes)."""

from __future__ import annotations

import asyncio
import os
import sys
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

TMP_DIR = Path("/tmp/mycelium")

# Configure serverless-safe defaults BEFORE importing mycelium (module-level paths read env on import).
os.environ.setdefault("MYCELIUM_PUBLIC", "1")
os.environ.setdefault("MYCELIUM_LLM", "cached")
os.environ.setdefault("MYCELIUM_BUSINESSES", "biryani,umrah")
os.environ.setdefault("MYCELIUM_DB", str(TMP_DIR / "site3.db"))
os.environ.setdefault("MYCELIUM_LLM_CACHE", str(TMP_DIR / "llm_cache.json"))
os.environ.setdefault("MYCELIUM_LLM_SEED", str(BACKEND / "data" / "llm_cache.seed.json"))
os.environ.setdefault("MYCELIUM_DRIVER_CACHE", str(BACKEND / "data" / "drivers"))
os.environ.setdefault("MYCELIUM_EPHEMERAL_SQLITE", "1")
os.environ.setdefault("MYCELIUM_LAZY_STORY", "1")
os.environ.setdefault("MYCELIUM_AUTO_STORY", "0")
os.environ.setdefault("MYCELIUM_IDLE_RESET_S", "0")

_ui_dir = ROOT / "public" if (ROOT / "public" / "index.html").is_file() else ROOT / "ui" / "dist"
os.environ.setdefault("MYCELIUM_UI_DIST", str(_ui_dir))

from fastapi import FastAPI  # noqa: E402
from mycelium.api.multi import create_multi_app  # noqa: E402


class _VercelASGI:
    """ASGI 3.0 wrapper: runs MultiBusiness startup lazily if the host skips lifespan events."""

    def __init__(self, inner):
        self._inner = inner
        self._started = False
        self._lock: asyncio.Lock | None = None
        self._stack: AsyncExitStack | None = None

    async def startup(self) -> None:
        if self._started:
            return
        if self._lock is None:
            self._lock = asyncio.Lock()
        async with self._lock:
            if self._started:
                return
            stack = AsyncExitStack()
            try:
                for sub in self._inner.apps.values():
                    await stack.enter_async_context(sub.router.lifespan_context(sub))
                if self._inner.sandbox is not None:
                    stack.callback(self._inner.sandbox.state.manager.close)
                if getattr(self._inner, "custom", None) is not None:
                    stack.callback(self._inner.custom.state.manager.close)
            except BaseException:
                await stack.aclose()
                raise
            self._stack = stack
            self._started = True

    async def shutdown(self) -> None:
        if self._stack is not None:
            stack, self._stack, self._started = self._stack, None, False
            await stack.aclose()

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            return await self._inner(scope, receive, send)
        if not self._started:
            await self.startup()
        return await self._inner(scope, receive, send)


_multi = _VercelASGI(create_multi_app())


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    await _multi.startup()
    try:
        yield
    finally:
        await _multi.shutdown()


app = FastAPI(title="Mycelium", version="0.1", docs_url=None, redoc_url=None, openapi_url=None, lifespan=_lifespan)
app.mount("/", _multi)
