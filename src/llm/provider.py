import json
import os
from typing import Protocol, TypeVar

from dotenv import load_dotenv
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_groq import ChatGroq
from pydantic import BaseModel


_MOCK_CITY_AIRPORTS = {
    "mumbai": ("BOM", None),
    "goa": ("GOI", None),
    "delhi": ("DEL", None),
    "new delhi": ("DEL", None),
    "bengaluru": ("BLR", None),
    "bangalore": ("BLR", None),
    "kochi": ("COK", None),
    "roorkee": ("DEL", "Roorkee has no commercial airport; use Delhi (DEL) as the air gateway."),
    "rishikesh": ("DED", "Use Dehradun (DED) as Rishikesh's air gateway."),
    "jaipur": ("JAI", None),
    "varanasi": ("VNS", None),
    "paris": ("CDG", None),
}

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
            max_tokens=8192,
        )

    def generate(self, prompt: str) -> str:
        response = self.chat.invoke(prompt)
        return str(response.content)

    def generate_structured(self, prompt: str, schema: type[T]) -> T:
        response = self.chat.invoke(
            f"{prompt}\n\nReturn only valid JSON matching this schema:\n"
            f"{json.dumps(schema.model_json_schema(), indent=2)}"
        )
        content = response.content
        if not isinstance(content, str):
            content = "".join(
                block.get("text", "") if isinstance(block, dict) else str(block)
                for block in content
            )
        if not content.strip():
            raise ValueError(
                "The model returned an empty structured response; increase the model's "
                "completion-token limit or retry with a supported structured-output mode."
            )
        return schema.model_validate_json(content)


class MockLLMProvider:
    """No-network provider with repeatable responses for development and tests."""

    def generate(self, prompt: str) -> str:
        prompt_lower = prompt.lower()

        if "individual travel plan" in prompt_lower:
            return "Individual travel plan prepared from the stated trip details."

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

        from src.models.trip import FlightOption, FlightRoute
        from src.tools.llm import FlightSearchResponse

        origin = re.search(r"^- Origin: (.+)$", prompt, re.MULTILINE)
        destination = re.search(r"^- Destination: (.+)$", prompt, re.MULTILINE)
        origin_text = origin.group(1).strip() if origin else "Unknown"
        destination_text = destination.group(1).strip() if destination else "Unknown"
        origin_gateway = _MOCK_CITY_AIRPORTS.get(origin_text.casefold().strip())
        destination_gateway = _MOCK_CITY_AIRPORTS.get(destination_text.casefold().strip())
        if origin_gateway is None or destination_gateway is None:
            raise ValueError("mock structured flights require a configured city airport gateway")
        origin_airport, origin_transfer = origin_gateway
        destination_airport, destination_transfer = destination_gateway

        options = []
        for index in range(3):
            stops = min(index, 2)
            hubs = ["ZRH", "IST"][:stops]
            outbound_route = [origin_airport, *hubs, destination_airport]
            return_route = [destination_airport, *reversed(hubs), origin_airport]
            outbound_total_minutes = 510 + (150 * stops)
            return_total_minutes = 480 + (150 * stops)
            options.append(
                FlightOption(
                    origin=origin_text,
                    destination=destination_text,
                    outbound=FlightRoute(
                        airports=outbound_route,
                        duration_minutes=outbound_total_minutes,
                    ),
                    returning=FlightRoute(
                        airports=return_route,
                        duration_minutes=return_total_minutes,
                    ),
                    price_inr=Decimal("95000.00") + (Decimal("5000.00") * index),
                    ground_transfer_note=" ".join(
                        note
                        for note in (origin_transfer, destination_transfer)
                        if note
                    ) or None,
                )
            )
        return FlightSearchResponse(options=options)
