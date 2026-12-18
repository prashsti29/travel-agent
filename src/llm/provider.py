from typing import Protocol


class LLMProvider(Protocol):
    def generate(self, prompt: str) -> str:
        """Generate deterministic or model-backed text for a prompt."""
        ...


class MockLLMProvider:
    """No-network provider with repeatable responses for development and tests."""

    def generate(self, prompt: str) -> str:
        prompt_lower = prompt.lower()

        if "solo planning strategy" in prompt_lower:
            return "Solo plan: prioritize the traveler's selected interests and minimize unrelated activities."

        if "group planning strategy" in prompt_lower:
            return "Group plan: balance selected interests with varied, flexible activity options."

        if "plan" in prompt_lower or "supervisor" in prompt_lower:
            return "A mock plan searches flights, stays, activities, and dining, then validates the result."

        if "critic" in prompt_lower:
            return "A mock critic reports structured feasibility issues after budget validation."

        if "intake" in prompt_lower:
            return "A mock intake request has been structurally validated by Pydantic."

        return "A deterministic mock response was generated."
