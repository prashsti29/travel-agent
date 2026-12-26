from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from src.llm import LLMHarness
from src.models.trip import FlightOption


class FlightSearchResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    options: list[FlightOption] = Field(default_factory=list)


class LLMFlightTool:
    """Generate simulated flight options through an injected LLM provider."""

    def __init__(self, harness: LLMHarness) -> None:
        self.harness = harness

    def search(
        self,
        origin: str,
        destination: str,
        start_date: date,
        end_date: date,
        broadening_level: int = 0,
    ) -> list[FlightOption]:
        broadening = ""
        if broadening_level == 1:
            broadening = "Include some itineraries with layovers."
        elif broadening_level >= 2:
            broadening = "Include more flexible combinations and itineraries with layovers."

        prompt = f"""
Generate a simulated flight search result for learning purposes.
Do not claim that these flights are bookable or that their availability was checked.

Origin: {origin}
Destination: {destination}
Departure date: {start_date.isoformat()}
Return date: {end_date.isoformat()}
Maximum options: 5
{broadening}

Return realistic-looking INR prices, ISO-like departure and arrival strings,
flight durations in minutes, and a layover count for each option.
Set origin and destination to the values above exactly.
""".strip()

        result = self.harness.generate_structured(prompt, FlightSearchResponse)
        return result.value.options
