"""LLM access for cells. v0 ships a STUB: no network, no key, deterministic template text.

Why a stub: real model calls wait for Minhaj's model/key budget. The stub still goes through the same
path a real call will (estimate tokens -> price -> ctx.record_cost), so the cost meter, the worker-cap
rule and the split gain/cost check are wired end to end. Every stub result says ``stub=True`` and its
model id starts with ``stub:`` so the glass box can label the numbers as ESTIMATED.

Swap in a real client later by implementing ``LLMClient`` and passing it to ``set_client``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

# ASSUMED list prices (USD per million tokens) used only to ESTIMATE stub costs. Replace with the real
# price sheet when real calls land; the glass box labels these numbers "estimated".
ASSUMED_PRICE_PER_MTOK: dict[str, tuple[float, float]] = {
    "claude-haiku-5-5": (1.0, 5.0),
    "claude-sonnet-5-5": (3.0, 15.0),
    "claude-opus-5-5": (15.0, 75.0),
}
DEFAULT_MODEL = "claude-haiku-5-5"


@dataclass(frozen=True)
class LLMResult:
    text: str
    model: str  # "stub:<model>" for the stub
    tokens_in: int
    tokens_out: int
    cost_usd: float
    stub: bool


class LLMClient(Protocol):
    def complete(self, *, purpose: str, prompt: str, model: str = DEFAULT_MODEL, fallback: str = "",
                 max_tokens: int = 400) -> LLMResult: ...


def estimate_tokens(text: str) -> int:
    """~4 characters per token; good enough for a cost estimate."""
    return max(1, (len(text) + 3) // 4)


def estimate_cost_usd(model: str, tokens_in: int, tokens_out: int) -> float:
    p_in, p_out = ASSUMED_PRICE_PER_MTOK.get(model, ASSUMED_PRICE_PER_MTOK[DEFAULT_MODEL])
    return round((tokens_in * p_in + tokens_out * p_out) / 1_000_000, 8)


class StubLLM:
    """Returns ``fallback`` (template text the caller wrote deterministically) and estimates what a real
    call with ``prompt`` would have cost."""

    def complete(self, *, purpose: str, prompt: str, model: str = DEFAULT_MODEL, fallback: str = "",
                 max_tokens: int = 400) -> LLMResult:
        text = fallback or f"[stub {purpose}]"
        t_in, t_out = estimate_tokens(prompt), min(max_tokens, estimate_tokens(text))
        return LLMResult(text=text, model=f"stub:{model}", tokens_in=t_in, tokens_out=t_out,
                         cost_usd=estimate_cost_usd(model, t_in, t_out), stub=True)


_client: LLMClient = StubLLM()


def get_client() -> LLMClient:
    return _client


def set_client(client: LLMClient) -> None:
    global _client
    _client = client


def complete(ctx, *, purpose: str, prompt: str, fallback: str = "", decision_id: str | None = None,
             model: str | None = None) -> LLMResult:
    """Call the LLM for a cell and book the cost on the cell's meter (``ctx.record_cost``)."""
    res = _client.complete(purpose=purpose, prompt=prompt, model=model or ctx.cell.model, fallback=fallback)
    ctx.record_cost(model=res.model, tokens_in=res.tokens_in, tokens_out=res.tokens_out, cost_usd=res.cost_usd,
                    decision_id=decision_id, purpose=purpose)
    return res


__all__ = ["ASSUMED_PRICE_PER_MTOK", "DEFAULT_MODEL", "LLMClient", "LLMResult", "StubLLM", "complete",
           "estimate_cost_usd", "estimate_tokens", "get_client", "set_client"]
