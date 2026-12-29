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
        minimum_options: int = 3,
        trip_budget_inr: float | None = None,
    ) -> list[FlightOption]:
        if minimum_options < 1:
            raise ValueError("minimum_options must be at least 1")

        prompt = f"""
Generate simulated flight search results for a learning project. These are fictional
examples, not real flights; do not imply that schedules, prices, or availability were checked.

Trip:
- Origin: {origin}
- Destination: {destination}
- Departure date: {start_date.isoformat()}
- Return date: {end_date.isoformat()}
- Total trip budget (INR): {trip_budget_inr if trip_budget_inr is not None else "not specified"}
- Minimum number of options: {minimum_options}

Return only data matching this schema:
{{
    "options": [
        {{
            "origin": "string",
            "destination": "string",
            "departure": "YYYY-MM-DDTHH:MM:SS",
            "arrival": "YYYY-MM-DDTHH:MM:SS",
            "price_inr": "positive decimal with two decimal places",
            "duration_minutes": "positive integer",
            "layovers": "non-negative integer"
        }}
    ]
}}

Include at least {minimum_options} options. Use the requested origin, destination, and dates.
Vary the fictional prices, durations, departure times, and layover counts across options.
When a trip budget is provided, target an economy fare around 25% of the total budget. Do not
default to the cheapest fare if a more suitable option fits the budget.
""".strip()

        if broadening_level > 0:
            broadening_prompt = f"""
The previous flight search attempt returned fewer than the required {minimum_options} options.
Broaden this fictional search and return at least {minimum_options} valid options.
At broadening level {broadening_level}, include additional reasonable fictional itinerary
variations; at level 1, include some options with layovers, and at level 2 or above,
allow more flexible departure times and additional layover combinations.
Keep the exact output schema and trip details from the original request.
""".strip()
            prompt = f"{prompt}\n\n{broadening_prompt}"

        result = self.harness.generate_structured(prompt, FlightSearchResponse)
        return result.value.options
