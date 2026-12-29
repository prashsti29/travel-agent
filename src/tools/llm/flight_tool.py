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

Return concise round-trip JSON only. Keep the city labels exactly {origin!r} and
{destination!r}. Use real three-letter IATA codes. If either city lacks a commercial airport,
choose the most practical nearby airport considering total cost and ground transfer; never invent
an airport. Put only essential transfer information in ground_transfer_note.
For each direction, list airports in travel order: [origin airport, connection(s), destination
airport]. The return route must start at the outbound destination airport and end at the outbound
origin airport; reverse the route's endpoints and use a sensible return connection. A direct flight
has two airports and zero stops. Keep total journey duration plausible and include layover time.
Do not generate per-leg records, timestamps, flight numbers, or explanations. Prices are fictional
round-trip estimates, not live fares. Return exactly {minimum_options} options.

Required compact structure (airport names below are placeholders):
{{
    "options": [{{
        "origin": {origin!r}, "destination": {destination!r},
        "outbound": {{"airports": ["ORIGIN_AIRPORT", "HUB", "DESTINATION_AIRPORT"],
            "duration_minutes": 900}},
        "returning": {{"airports": ["DESTINATION_AIRPORT", "HUB", "ORIGIN_AIRPORT"],
            "duration_minutes": 930}},
        "price_inr": 130000, "ground_transfer_note": null
    }}]
}}

Vary plausible prices, durations, and connection counts. If a budget is specified, keep the fare
reasonable for it; do not make all options identical.
""".strip()

        if broadening_level > 0:
            broadening_prompt = f"""
The previous attempt returned too few valid options. Return exactly {minimum_options} concise
options in the required schema. Broaden route and price variations while preserving the requested
cities, correct direction, real airports, and sensible total durations.
""".strip()
            prompt = f"{prompt}\n\n{broadening_prompt}"

        result = self.harness.generate_structured(prompt, FlightSearchResponse)
        requested_origin = origin.casefold().strip()
        requested_destination = destination.casefold().strip()
        valid_options: list[FlightOption] = []
        for option in result.value.options:
            if (
                option.origin.casefold().strip() != requested_origin
                or option.destination.casefold().strip() != requested_destination
            ):
                continue
            valid_options.append(option)
        return valid_options
