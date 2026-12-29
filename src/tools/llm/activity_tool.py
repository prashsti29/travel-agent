from pydantic import BaseModel, ConfigDict, Field

from src.llm import LLMHarness
from src.models.trip import Activity


class ActivitySearchResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    options: list[Activity] = Field(default_factory=list)


class LLMActivityTool:
    """Generate simulated destination activities through the shared LLM harness."""

    def __init__(self, harness: LLMHarness) -> None:
        self.harness = harness

    def search(
        self,
        destination: str,
        interests: list[str] | None = None,
        mobility_needs: list[str] | None = None,
        broadening_level: int = 0,
        minimum_options: int = 5,
        trip_budget_inr: float | None = None,
        trip_days: int = 1,
    ) -> list[Activity]:
        if minimum_options < 1:
            raise ValueError("minimum_options must be at least 1")

        stated_interests = interests or []
        stated_mobility_needs = mobility_needs or []
        prompt = f"""
Generate fictional activities for a learning project. Do not claim names, locations,
opening hours, or prices are real or verified.

Destination: {destination}
Traveler-stated interests: {stated_interests or "not specified"}
Traveler-stated mobility needs: {stated_mobility_needs or "not specified"}
Trip budget (INR): {trip_budget_inr if trip_budget_inr is not None else "not specified"}
Trip length (days): {trip_days}
Minimum options: {minimum_options}

Return only an object with an "options" list matching this shape:
{{"options": [{{"name": "string", "area": "string", "category": "string",
"duration_minutes": "positive integer", "cost_inr": "non-negative decimal",
"opening_hours": "string or null"}}]}}
Return at least {minimum_options} options in the requested destination. Use the stated interests
and accessibility needs where possible; do not assume unstated preferences.
When a trip budget is provided, target average activity costs that use roughly 15% of the total
budget across the trip; do not default to free or cheapest activities.
""".strip()

        if broadening_level > 0:
            broadening_prompt = f"""
The previous attempt returned too few options. Broaden the fictional activity search at
level {broadening_level}, adding varied activity categories and nearby areas while keeping
the destination and stated traveler needs. Return at least {minimum_options} options.
""".strip()
            prompt = f"{prompt}\n\n{broadening_prompt}"

        result = self.harness.generate_structured(prompt, ActivitySearchResponse)
        return result.value.options
