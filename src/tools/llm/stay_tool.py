from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from src.llm import LLMHarness
from src.models.trip import StayOption


class StaySearchResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    options: list[StayOption] = Field(default_factory=list)


class LLMStayTool:
    """Generate simulated accommodation options through the shared LLM harness."""

    def __init__(self, harness: LLMHarness) -> None:
        self.harness = harness

    def search(
        self,
        destination: str,
        budget_inr: float,
        start_date: date,
        end_date: date,
        broadening_level: int = 0,
        minimum_options: int = 3,
    ) -> list[StayOption]:
        if minimum_options < 1:
            raise ValueError("minimum_options must be at least 1")

        prompt = f"""
Generate fictional accommodation options for a learning project. Do not claim that
these properties, prices, or availability are real or verified.

Destination: {destination}
Check-in: {start_date.isoformat()}
Check-out: {end_date.isoformat()}
Trip budget (INR): {budget_inr:.2f}
Minimum options: {minimum_options}

Return only an object with an "options" list matching this shape:
{{"options": [{{"name": "string", "area": "string", "check_in": "ISO datetime",
"check_out": "ISO datetime", "price_per_night_inr": "positive decimal",
"rating": "number from 0 to 5 or null"}}]}}
Return at least {minimum_options} options. Use the requested destination and exact dates.
Use fictional nightly rates that are plausible for one traveler and allocate roughly 35% of
the trip budget to the full stay. The trip budget is a spending target, not a reason to default
to the cheapest option.
""".strip()

        if broadening_level > 0:
            broadening_prompt = f"""
The previous attempt returned too few options. Broaden the fictional accommodation search
and return at least {minimum_options} options. At level {broadening_level}, consider
nearby areas and a wider range of ratings while preserving the provided dates and destination.
""".strip()
            prompt = f"{prompt}\n\n{broadening_prompt}"

        result = self.harness.generate_structured(prompt, StaySearchResponse)
        return result.value.options
