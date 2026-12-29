from datetime import date
from decimal import Decimal
from threading import Barrier

from pydantic import BaseModel

from src.graph.travel_graph import run_sample_trip
from src.llm import LLMHarness
from src.models.trip import TripRequest
from src.tools.llm import (
    ActivitySearchResponse,
    DiningSearchResponse,
    FlightSearchResponse,
    LLMActivityTool,
    LLMDiningTool,
    LLMFlightTool,
    LLMStayTool,
    StaySearchResponse,
)


class FixedStructuredProvider:
    def __init__(self) -> None:
        self.structured_calls: list[tuple[str, str]] = []

    def generate(self, prompt: str) -> str:
        return "fixed test text"

    def generate_structured(self, prompt: str, schema: type[BaseModel]) -> BaseModel:
        self.structured_calls.append((schema.__name__, prompt))
        rows = {
            "FlightSearchResponse": {
                "options": [
                    {
                        "origin": "Mumbai",
                        "destination": "Goa",
                        "departure": f"2027-01-10T{8 + index:02}:00:00",
                        "arrival": f"2027-01-10T{10 + index:02}:15:00",
                        "price_inr": Decimal("9000.00") + Decimal(index * 500),
                        "duration_minutes": 135 + index * 20,
                        "layovers": index % 2,
                    }
                    for index in range(3)
                ]
            },
            "StaySearchResponse": {
                "options": [
                    {
                        "name": f"Learning Stay {index + 1}",
                        "area": f"Goa Area {index + 1}",
                        "check_in": "2027-01-10T14:00:00",
                        "check_out": "2027-01-13T11:00:00",
                        "price_per_night_inr": Decimal("3000.00") + Decimal(index * 250),
                        "rating": 4.0 + index / 10,
                    }
                    for index in range(3)
                ]
            },
            "ActivitySearchResponse": {
                "options": [
                    {
                        "name": f"Learning Activity {index + 1}",
                        "area": f"Goa Area {index + 1}",
                        "category": "culture" if index % 2 == 0 else "nature",
                        "duration_minutes": 60 + index * 15,
                        "cost_inr": Decimal(index * 100),
                        "opening_hours": "09:00-17:00",
                    }
                    for index in range(5)
                ]
            },
            "DiningSearchResponse": {
                "options": [
                    {
                        "name": f"Learning Restaurant {index + 1}",
                        "area": f"Goa Area {index + 1}",
                        "cuisine": ["regional"],
                        "suitable_diets": ["vegetarian"],
                        "estimated_price_per_person_inr": Decimal("500.00") + Decimal(index * 100),
                    }
                    for index in range(5)
                ]
            },
        }
        return schema.model_validate(rows[schema.__name__])


class ParallelStructuredProvider(FixedStructuredProvider):
    def __init__(self) -> None:
        super().__init__()
        self.parallel_calls = Barrier(4)

    def generate_structured(self, prompt: str, schema: type[BaseModel]) -> BaseModel:
        self.parallel_calls.wait(timeout=5)
        return super().generate_structured(prompt, schema)


def make_trip_request() -> TripRequest:
    return TripRequest.model_validate(
        {
            "origin": "Mumbai",
            "destination": "Goa",
            "start_date": date(2027, 1, 10),
            "end_date": date(2027, 1, 13),
            "travelers": [
                {
                    "name": "Asha",
                    "budget_inr": "30000.00",
                    "interests": ["culture", "nature"],
                    "dietary_needs": ["vegetarian"],
                    "mobility_needs": ["limited walking"],
                }
            ],
            "total_budget_inr": "40000.00",
        }
    )


def test_specialist_tools_use_agent_specific_prompts_and_schemas():
    provider = FixedStructuredProvider()
    harness = LLMHarness(provider)

    flights = LLMFlightTool(harness).search(
        "Mumbai",
        "Goa",
        date(2027, 1, 10),
        date(2027, 1, 13),
        minimum_options=3,
        trip_budget_inr=40000,
    )
    stays = LLMStayTool(harness).search(
        "Goa", 40000, date(2027, 1, 10), date(2027, 1, 13), minimum_options=3
    )
    activities = LLMActivityTool(harness).search(
        "Goa",
        ["culture"],
        ["limited walking"],
        minimum_options=5,
        trip_budget_inr=40000,
        trip_days=3,
    )
    dining = LLMDiningTool(harness).search(
        "Goa",
        ["vegetarian"],
        trip_budget_inr=40000,
        trip_days=3,
        minimum_options=5,
    )

    assert len(flights) == 3
    assert len(stays) == 3
    assert len(activities) == 5
    assert len(dining) == 5
    assert [name for name, _ in provider.structured_calls] == [
        "FlightSearchResponse",
        "StaySearchResponse",
        "ActivitySearchResponse",
        "DiningSearchResponse",
    ]
    assert "limited walking" in provider.structured_calls[2][1]
    assert "vegetarian" in provider.structured_calls[3][1]
    assert "25%" in provider.structured_calls[0][1]
    assert "35%" in provider.structured_calls[1][1]
    assert "15%" in provider.structured_calls[2][1]
    assert "20%" in provider.structured_calls[3][1]


def test_graph_runs_all_four_llm_specialists_and_merges_results():
    provider = FixedStructuredProvider()

    result = run_sample_trip(
        make_trip_request(),
        "normal",
        specialist_llm_provider=provider,
    )

    assert {name for name, _ in provider.structured_calls} == {
        "FlightSearchResponse",
        "StaySearchResponse",
        "ActivitySearchResponse",
        "DiningSearchResponse",
    }
    assert result["specialist_results_ready"] is True
    assert result["itinerary"] is not None
    assert len(result["flight_options"]) >= 3
    assert len(result["stay_options"]) >= 3
    assert len(result["activities"]) >= 5
    assert len(result["dining_options"]) >= 5
    assert all(status.status == "success" for status in result["search_status"].values())


def test_graph_runs_specialist_llm_calls_concurrently():
    provider = ParallelStructuredProvider()

    result = run_sample_trip(
        make_trip_request(),
        "normal",
        specialist_llm_provider=provider,
    )

    assert len(provider.structured_calls) == 4
    assert all(status.attempts == 1 for status in result["search_status"].values())
