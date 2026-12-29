from pydantic import BaseModel, ConfigDict, Field

from src.llm import LLMHarness
from src.models.trip import DiningOption


class DiningSearchResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    options: list[DiningOption] = Field(default_factory=list)


class LLMDiningTool:
    """Generate simulated dining options through the shared LLM harness."""

    def __init__(self, harness: LLMHarness) -> None:
        self.harness = harness

    def search(
        self,
        destination: str,
        dietary_needs: list[str] | None = None,
        trip_budget_inr: float | None = None,
        trip_days: int = 1,
        broadening_level: int = 0,
        minimum_options: int = 5,
    ) -> list[DiningOption]:
        if minimum_options < 1:
            raise ValueError("minimum_options must be at least 1")

        stated_dietary_needs = dietary_needs or []
        prompt = f"""
Generate fictional restaurants and dining choices for a learning project. Do not claim
that restaurant names, locations, menus, or prices are real or verified.

Destination: {destination}
Traveler-stated dietary needs: {stated_dietary_needs or "not specified"}
Trip budget (INR): {trip_budget_inr if trip_budget_inr is not None else "not specified"}
Trip length (days): {trip_days}
Minimum options: {minimum_options}

Return only an object with an "options" list matching this shape:
{{"options": [{{"name": "string", "area": "string", "cuisine": ["string"],
"suitable_diets": ["string"], "estimated_price_per_person_inr": "positive decimal"}}]}}
Return at least {minimum_options} options in the requested destination. Include dietary needs
in suitable_diets only when the fictional option supports them; do not infer unspecified needs.
When a trip budget is provided, target an average meal price that lets three meals per day use
roughly 20% of the total trip budget over the trip; do not default to the cheapest restaurants.
""".strip()

        if broadening_level > 0:
            broadening_prompt = f"""
The previous attempt returned too few options. Broaden the fictional dining search at level
{broadening_level}, including additional cuisine styles and nearby areas. Preserve the
specified dietary needs and return at least {minimum_options} options.
""".strip()
            prompt = f"{prompt}\n\n{broadening_prompt}"

        result = self.harness.generate_structured(prompt, DiningSearchResponse)
        return result.value.options
