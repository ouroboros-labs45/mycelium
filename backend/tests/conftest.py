import pytest


@pytest.fixture(autouse=True)
def _llm_stub(monkeypatch):
    """Tests never call real agy or the network."""
    monkeypatch.setenv("MYCELIUM_LLM", "stub")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
