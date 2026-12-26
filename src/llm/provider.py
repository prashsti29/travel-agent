import os
from typing import Protocol, TypeVar

from dotenv import load_dotenv
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_groq import ChatGroq
from pydantic import BaseModel

load_dotenv()

T = TypeVar("T", bound=BaseModel)


class LLMProvider(Protocol):
    def generate(self, prompt: str) -> str:
        """Generate text for a prompt."""
        ...

    def generate_structured(self, prompt: str, schema: type[T]) -> T:
        """Generate and validate a Pydantic result for a prompt."""
        ...


class GroqLLMProvider:
    """Low-latency Groq provider with optional Pydantic structured output."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str = "llama-3.1-8b-instant",
        temperature: float = 0.1,
    ) -> None:
        resolved_key = api_key or os.getenv("GROQ_API_KEY")
        if not resolved_key:
            raise ValueError(
                "GROQ_API_KEY is required. Add it to .env or pass api_key explicitly."
            )

        self.model_name = model
        self.chat: BaseChatModel = ChatGroq(
            api_key=resolved_key,
            model=model,
            temperature=temperature,
        )

    def generate(self, prompt: str) -> str:
        response = self.chat.invoke(prompt)
        return str(response.content)

    def generate_structured(self, prompt: str, schema: type[T]) -> T:
        structured_chat = self.chat.with_structured_output(
            schema,
            method="json_schema",
        )
        return structured_chat.invoke(prompt)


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

    def generate_structured(self, prompt: str, schema: type[T]) -> T:
        raise NotImplementedError(
            "Mock structured responses must be supplied by a focused test provider."
        )
