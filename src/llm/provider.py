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
        model: str = "openai/gpt-oss-20b",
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
        if schema.__name__ != "FlightSearchResponse":
            raise NotImplementedError(
                f"No deterministic structured response is configured for {schema.__name__}."
            )

        import re
        from decimal import Decimal

        origin = re.search(r"^Origin: (.+)$", prompt, re.MULTILINE)
        destination = re.search(r"^Destination: (.+)$", prompt, re.MULTILINE)
        departure = re.search(r"^Departure date: (.+)$", prompt, re.MULTILINE)

        from src.models.trip import FlightOption

        origin_text = origin.group(1).strip() if origin else "Unknown"
        destination_text = destination.group(1).strip() if destination else "Unknown"
        start_date = departure.group(1).strip() if departure else "2027-01-10"

        options = [
            FlightOption(
                origin=origin_text,
                destination=destination_text,
                departure=f"{start_date}T{8 + index:02}:00:00",
                arrival=f"{start_date}T{10 + index:02}:15:00",
                price_inr=Decimal("9500.00") + (Decimal("500.00") * index),
                duration_minutes=135 + (30 * index),
                layovers=index,
            )
            for index in range(3)
        ]

        from src.tools.llm import FlightSearchResponse

        return FlightSearchResponse(options=options)
