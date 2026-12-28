from datetime import date
from decimal import Decimal

from src.llm import LLMHarness
from src.models.trip import FlightOption
from src.tools.llm import FlightSearchResponse, LLMFlightTool


class FixedFlightProvider:
    def __init__(self) -> None:
        self.prompt = ""

    def generate(self, prompt: str) -> str:
        return "not used"

    def generate_structured(self, prompt: str, schema: type) -> FlightSearchResponse:
        self.prompt = prompt
        return FlightSearchResponse(
            options=[
                FlightOption(
                    origin="Mumbai",
                    destination="Goa",
                    departure="2027-01-10T08:00:00",
                    arrival="2027-01-10T10:15:00",
                    price_inr=Decimal("9500.00"),
                    duration_minutes=135,
                    layovers=0,
                )
            ]
        )


def test_llm_flight_tool_returns_validated_options():
    provider = FixedFlightProvider()

    options = LLMFlightTool(LLMHarness(provider)).search(
        "Mumbai",
        "Goa",
        date(2027, 1, 10),
        date(2027, 1, 13),
    )

    assert len(options) == 1
    assert options[0].origin == "Mumbai"
    assert options[0].destination == "Goa"
    assert "Origin: Mumbai" in provider.prompt
    assert "Minimum number of options: 3" in provider.prompt
    assert '"options"' in provider.prompt
    assert "broaden this fictional search" not in provider.prompt.lower()


def test_llm_flight_tool_adds_separate_broadening_prompt_after_first_attempt():
    provider = FixedFlightProvider()

    LLMFlightTool(LLMHarness(provider)).search(
        "Mumbai",
        "Goa",
        date(2027, 1, 10),
        date(2027, 1, 13),
        broadening_level=1,
        minimum_options=4,
    )

    assert "Minimum number of options: 4" in provider.prompt
    assert "previous flight search attempt returned fewer" in provider.prompt.lower()
    assert "include some options with layovers" in provider.prompt.lower()
