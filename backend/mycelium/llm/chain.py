"""Real LLM backends with no paid API: agy (Antigravity CLI, official login) -> Gemini free tier -> stub.

``ChainLLM`` tries each backend in order, never raises and never hangs (total budget ~70s); the last
resort is the deterministic stub, so the demo always runs. Results are cached on disk so a story re-run
does not re-call. Everything is $0: model ids say which backend answered ("agy:<m>", "gemini:<m>",
"cache:<backend>", "stub:<m>"). The LLM writes narrative/drafts only; numbers stay deterministic.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
from collections import deque
from pathlib import Path
from typing import Callable

from . import DEFAULT_MODEL, LLMClient, LLMResult, StubLLM, estimate_tokens, set_client

log = logging.getLogger("mycelium.llm")

MAX_PROMPT_CHARS = 6000
TOTAL_BUDGET_S = 70.0
AGY_TIMEOUT_S = 60
DEFAULT_CACHE = Path(os.environ.get("MYCELIUM_LLM_CACHE") or Path(__file__).resolve().parents[2] / "var" / "llm_cache.json")
_ERROR_MARKERS = ("traceback (most recent", "error:", "fatal:", "panic:", "unauthenticated", "not logged in",
                  "please log in", "login required", "quota exceeded", "rate limit")


# agy in --mode plan tends to answer with an implementation plan / clarifying questions; force a direct reply.
DIRECT_PREFIX = ("Answer directly with ONLY the requested text. Do not write plans, files or implementation "
                 "documents, do not ask questions, do not add preamble or commentary.\n\n")
_PLAN_MARKERS = ("implementation_plan", "implementation plan", "approve the plan", "let me know if you want")


class BackendError(Exception):
    pass


def looks_like_error(text: str) -> bool:
    t = text.strip().lower()
    return not t or any(m in t for m in _PLAN_MARKERS) or any(t.startswith(m) or (len(t) < 200 and m in t) for m in _ERROR_MARKERS)


class AgyBackend:
    name = "agy"

    def __init__(self, model: str | None = None, *, binary: str | None = None, run=None):
        self.model = model if model is not None else os.environ.get("MYCELIUM_AGY_MODEL") or None
        self.binary = binary or "agy"
        self._run = run or subprocess.run
        self._lock = threading.Lock()  # concurrency 1: agy is a heavy local process

    @property
    def label(self) -> str:
        return f"agy:{self.model or 'default'}"

    def available(self) -> bool:
        return shutil.which(self.binary) is not None

    def complete(self, prompt: str, *, max_tokens: int = 400) -> str:
        cmd = [self.binary, "-p", DIRECT_PREFIX + prompt, "--output-format", "text", "--mode", "plan", "--print-timeout", "45s"]
        if self.model:
            cmd += ["--model", self.model]
        with self._lock, tempfile.TemporaryDirectory(prefix="mycelium-agy-") as cwd:  # empty dir: repo untouchable
            try:
                p = self._run(cmd, cwd=cwd, capture_output=True, text=True, timeout=AGY_TIMEOUT_S,
                              stdin=subprocess.DEVNULL)
            except subprocess.TimeoutExpired as e:
                raise BackendError("agy timed out") from e
            except OSError as e:
                raise BackendError(f"agy not runnable: {e}") from e
        out = (p.stdout or "").strip()
        if p.returncode != 0:
            raise BackendError(f"agy exit {p.returncode}")
        if looks_like_error(out):
            raise BackendError("agy returned empty/error output")
        return out


class GeminiBackend:
    name = "gemini"
    URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

    def __init__(self, model: str | None = None, *, api_key: str | None = None, urlopen=None, sleep=time.sleep,
                 clock=time.monotonic, max_per_min: int = 10, tries: int = 3):
        self.model = model or os.environ.get("MYCELIUM_GEMINI_MODEL") or "gemini-flash-latest"
        self._key = api_key if api_key is not None else os.environ.get("GEMINI_API_KEY")
        self._urlopen = urlopen or urllib.request.urlopen
        self._sleep, self._clock, self.max_per_min, self.tries = sleep, clock, max_per_min, tries
        self._stamps: deque[float] = deque()
        self._lock = threading.Lock()

    @property
    def label(self) -> str:
        return f"gemini:{self.model}"

    def available(self) -> bool:
        return bool(self._key)

    def _rate_limit(self) -> None:
        with self._lock:
            now = self._clock()
            while self._stamps and now - self._stamps[0] >= 60:
                self._stamps.popleft()
            if len(self._stamps) >= self.max_per_min:
                self._sleep(max(0.0, 60 - (now - self._stamps[0])))
                self._stamps.popleft()
            self._stamps.append(self._clock())

    def complete(self, prompt: str, *, max_tokens: int = 400) -> str:
        if not self._key:
            raise BackendError("no GEMINI_API_KEY")
        body = json.dumps({"contents": [{"parts": [{"text": prompt}]}],
                           "generationConfig": {"maxOutputTokens": max_tokens}}).encode()
        req = urllib.request.Request(self.URL.format(model=self.model), data=body, method="POST",
                                     headers={"Content-Type": "application/json", "x-goog-api-key": self._key})
        last = "unknown"
        for attempt in range(self.tries):
            self._rate_limit()
            try:
                with self._urlopen(req, timeout=20) as resp:
                    data = json.loads(resp.read().decode())
                text = "".join(part.get("text", "") for part in data["candidates"][0]["content"]["parts"]).strip()
                if looks_like_error(text):
                    raise BackendError("gemini returned empty output")
                return text
            except urllib.error.HTTPError as e:
                last = f"http {e.code}"
                if e.code != 429 and e.code < 500:
                    raise BackendError(last) from None
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                last = type(e).__name__
            except (KeyError, IndexError, ValueError, TypeError):
                raise BackendError("gemini bad response") from None
            if attempt < self.tries - 1:
                self._sleep(2 ** attempt)  # 1s, 2s
        raise BackendError(f"gemini failed after {self.tries} tries ({last})")


class DiskCache:
    def __init__(self, path: Path | str | None = None):
        self.path = Path(path) if path else DEFAULT_CACHE
        self._lock = threading.Lock()
        self._data: dict[str, dict] | None = None

    def _load(self) -> dict[str, dict]:
        if self._data is None:
            try:
                self._data = json.loads(self.path.read_text())
            except (OSError, ValueError):
                self._data = {}
        return self._data

    def get(self, key: str) -> dict | None:
        with self._lock:
            return self._load().get(key)

    def put(self, key: str, entry: dict) -> None:
        with self._lock:
            d = self._load()
            d[key] = entry
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                tmp = self.path.with_suffix(".tmp")
                tmp.write_text(json.dumps(d))
                tmp.replace(self.path)
            except OSError as e:
                log.warning("llm cache write failed: %s", e)

    def __len__(self) -> int:
        with self._lock:
            return len(self._load())


def cache_key(model: str, purpose: str, prompt: str) -> str:
    return hashlib.sha256(f"{model}\x00{purpose}\x00{prompt}".encode()).hexdigest()


class ChainLLM:
    def __init__(self, backends: list, *, cache: DiskCache | None = None, mode: str = "auto",
                 clock=time.monotonic, budget_s: float = TOTAL_BUDGET_S):
        self.backends, self.cache, self.mode = backends, cache, mode
        self._stub, self._clock, self.budget_s = StubLLM(), clock, budget_s
        self.last_backend: str | None = None

    def complete(self, *, purpose: str, prompt: str, model: str = DEFAULT_MODEL, fallback: str = "",
                 max_tokens: int = 400) -> LLMResult:
        prompt = prompt[:MAX_PROMPT_CHARS]
        key = cache_key(model, purpose, prompt)
        hit = self.cache.get(key) if self.cache is not None else None
        if hit and hit.get("text"):
            return self._result(hit["text"], f"cache:{hit.get('backend', '?')}", prompt)
        start = self._clock()
        for b in self.backends:
            if self._clock() - start >= self.budget_s:
                break
            try:
                text = b.complete(prompt, max_tokens=max_tokens)
            except BackendError as e:
                log.warning("llm backend %s failed: %s", b.label, e)
                continue
            except Exception as e:  # never break the demo
                log.warning("llm backend %s crashed: %s", b.label, type(e).__name__)
                continue
            if self.cache is not None:
                self.cache.put(key, {"text": text, "backend": b.label, "purpose": purpose})
            return self._result(text, b.label, prompt)
        res = self._stub.complete(purpose=purpose, prompt=prompt, model=model, fallback=fallback, max_tokens=max_tokens)
        self.last_backend = res.model
        return res  # stub keeps its ESTIMATED cost (labelled stub:), as before

    def _result(self, text: str, label: str, prompt: str) -> LLMResult:
        self.last_backend = label
        return LLMResult(text=text, model=label, tokens_in=estimate_tokens(prompt), tokens_out=estimate_tokens(text),
                         cost_usd=0.0, stub=False)

    def status(self) -> dict:
        return {"mode": self.mode,
                "backends": [{"name": b.name, "label": b.label, "available": b.available()} for b in self.backends],
                "cache_size": len(self.cache) if self.cache is not None else 0, "last_backend": self.last_backend}


_installed: LLMClient | None = None


def build_from_env(env=None, *, cache_path=None) -> LLMClient:
    env = os.environ if env is None else env
    mode = (env.get("MYCELIUM_LLM") or "auto").lower()
    if mode == "stub":
        return ChainLLM([], cache=None, mode="stub")
    if mode == "cached":  # replay: cache hits only, misses go to the stub; never calls a backend (demos, recordings)
        return ChainLLM([], cache=DiskCache(cache_path), mode="cached")
    agy = AgyBackend(env.get("MYCELIUM_AGY_MODEL") or None)
    gem = GeminiBackend(env.get("MYCELIUM_GEMINI_MODEL") or None, api_key=env.get("GEMINI_API_KEY", ""))
    if mode == "agy":
        backends = [agy]
    elif mode == "gemini":
        backends = [gem]
    else:
        mode = "auto"
        backends = [b for b in (agy, gem) if b.available()]
    return ChainLLM(backends, cache=DiskCache(cache_path), mode=mode)


def install_from_env() -> LLMClient:
    global _installed
    _installed = build_from_env()
    set_client(_installed)
    return _installed


def status() -> dict:
    if isinstance(_installed, ChainLLM):
        return _installed.status()
    return {"mode": "stub", "backends": [], "cache_size": 0, "last_backend": None}
