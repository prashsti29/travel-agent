import pytest

from src.llm import GroqLLMProvider, MockLLMProvider


def test_mock_provider_returns_planning_text():
    response = MockLLMProvider().generate("Create a plan for a Goa trip")

    assert "mock plan" in response.lower()
    assert "flights" in response.lower()


def test_mock_provider_returns_critic_text():
    response = MockLLMProvider().generate("Critic: review the itinerary")

    assert "mock critic" in response.lower()


def test_mock_provider_is_deterministic():
    provider = MockLLMProvider()

    assert provider.generate("unknown prompt") == provider.generate("unknown prompt")


def test_groq_provider_requires_api_key(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)

    with pytest.raises(ValueError, match="GRO_API_KEY|GROQ_API_KEY"):
        GroqLLMProvider(api_key=None)


def test_groq_provider_uses_fast_model_by_default(monkeypatch):
    provider = GroqLLMProvider(api_key="test-key")

    assert provider.model_name == "llama-3.1-8b-instant"
