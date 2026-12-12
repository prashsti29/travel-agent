from typing import Protocol


class LLMProvider(Protocol):
    def generate(self, prompt: str) -> str:
        """Generate deterministic or model-backed text for a prompt."""
        ...


class MockLLMProvider:
    """No-network provider with repeatable responses for development and tests."""

    def generate(self, prompt: str) -> str:
        prompt_lower = prompt.lower()

        if "plan" in prompt_lower or "supervisor" in prompt_lower:
            return "A mock plan searches flights, stays, activities, and dining, then validates the result."

        if "critic" in prompt_lower:
            return "A mock critic reports structured feasibility issues after budget validation."

        if "intake" in prompt_lower:
            return "A mock intake request has been structurally validated by Pydantic."

        return "A deterministic mock response was generated."
