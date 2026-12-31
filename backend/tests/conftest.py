import pytest


@pytest.fixture(autouse=True)
def _llm_stub(monkeypatch):
    """Tests never call real agy or the network."""
    monkeypatch.setenv("MYCELIUM_LLM", "stub")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    # A public-mode TestClient can install a cached client for the whole process.
    # Reset the client itself as well as the environment between tests.
    from mycelium import llm
    monkeypatch.setattr(llm, "_client", llm.StubLLM())
