from datetime import date

from src.llm import LLMHarness
from tests.flight_factory import make_flight_option
from src.tools.llm import FlightSearchResponse, LLMFlightTool


class FixedFlightProvider:
    def __init__(
        self,
        origin: str = "Mumbai",
        destination: str = "Goa",
        origin_airport: str = "BOM",
        destination_airport: str = "GOI",
    ) -> None:
        self.prompt = ""
        self.origin = origin
        self.destination = destination
        self.origin_airport = origin_airport
        self.destination_airport = destination_airport

    def generate(self, prompt: str) -> str:
        return "not used"

    def generate_structured(self, prompt: str, schema: type) -> FlightSearchResponse:
        self.prompt = prompt
        return FlightSearchResponse(
            options=[
                make_flight_option(
                    origin=self.origin,
                    destination=self.destination,
                    origin_airport=self.origin_airport,
                    destination_airport=self.destination_airport,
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
    assert options[0].outbound.airports[0] == "BOM"
    assert options[0].returning.airports[-1] == "BOM"
    assert "Origin: Mumbai" in provider.prompt
    assert "Minimum number of options: 3" in provider.prompt
    assert '"options"' in provider.prompt
    assert "broaden this fictional search" not in provider.prompt.lower()


def test_llm_prompt_resolves_nearby_airports_and_requires_correct_return_route():
    provider = FixedFlightProvider(
        origin="Roorkee",
        destination="Paris",
        origin_airport="DEL",
        destination_airport="CDG",
    )

    options = LLMFlightTool(LLMHarness(provider)).search(
        "Roorkee", "Paris", date(2027, 8, 25), date(2027, 9, 3)
    )

    assert "choose the most practical nearby airport" in provider.prompt
    assert "considering total cost and ground transfer" in provider.prompt
    assert "essential transfer information in ground_transfer_note" in provider.prompt
    assert "return route must start at the outbound destination" in provider.prompt
    assert "Do not generate per-leg records, timestamps" in provider.prompt
    assert len(options) == 1
    assert options[0].outbound.airports[0] == "DEL"
    assert options[0].outbound.airports[-1] == "CDG"
    assert options[0].returning.airports[0] == "CDG"
    assert options[0].returning.airports[-1] == "DEL"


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
    assert "previous attempt returned too few valid options" in provider.prompt.lower()
    assert "broaden route and price variations" in provider.prompt.lower()
