from src.llm import MockLLMProvider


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
