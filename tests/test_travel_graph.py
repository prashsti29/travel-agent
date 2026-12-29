from datetime import date
from decimal import Decimal

import pytest

from src.graph.travel_graph import (
    MAX_SEARCH_ATTEMPTS,
    SearchBroadeningPlan,
    _search_with_broadening,
    build_travel_graph,
    run_sample_trip,
)
from src.models.trip import TripRequest
from src.tools.llm import FlightSearchResponse
from tests.flight_factory import make_flight_option


def make_request():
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
                    "interests": ["beaches"],
                }
            ],
            "total_budget_inr": "40000.00",
        }
    )


class TestLLMProvider:
    def generate(self, prompt: str) -> str:
        return f"TEST_PROVIDER:{prompt}"

    def generate_structured(self, prompt: str, schema: type) -> FlightSearchResponse:
        return FlightSearchResponse(
            options=[
                make_flight_option(
                    price_inr=Decimal("9500.00") + (Decimal("500.00") * index),
                    outbound_stops=min(index, 2),
                    return_stops=min(index, 2),
                )
                for index in range(3)
            ]
        )


def test_graph_compiles():
    assert build_travel_graph("normal") is not None


def test_sample_trip_runs_without_approval():
    result = run_sample_trip(make_request(), "normal", approved=False)

    assert result["itinerary"] is not None
    assert result["booking_confirmed"] is False
    assert result["specialist_results_ready"] is True
    assert len(result["flight_options"]) == 3
    assert len(result["stay_options"]) == 3
    assert len(result["activities"]) == 5
    assert len(result["dining_options"]) == 5
    base_transport_and_stay = (
        result["flight_options"][0].price_inr
        + result["stay_options"][0].price_per_night_inr * 3
    )
    budget = result["budget"]
    expected_food = (
        sum(
            (option.estimated_price_per_person_inr for option in result["dining_options"]),
            Decimal("0.00"),
        )
        / len(result["dining_options"])
        * 3
        * 4
    ).quantize(Decimal("0.01"))
    assert budget.flights_inr == result["flight_options"][0].price_inr
    assert budget.stay_inr == result["stay_options"][0].price_per_night_inr * 3
    assert budget.activities_inr == sum(
        (activity.cost_inr for activity in result["activities"][:4]), Decimal("0.00")
    )
    assert budget.food_inr == expected_food
    assert budget.miscellaneous_inr == Decimal("2000.00")
    assert budget.total_estimated_inr == (
        budget.flights_inr
        + budget.stay_inr
        + budget.activities_inr
        + budget.food_inr
        + budget.miscellaneous_inr
    )
    assert budget.total_estimated_inr > base_transport_and_stay
    assert {status.attempts for status in result["search_status"].values()} == {3}
    assert all(status.status == "success" for status in result["search_status"].values())


@pytest.mark.parametrize(
    ("fault_mode", "expected_status", "expected_error"),
    [
        ("empty", "insufficient", None),
        ("timeout", "failed", "TimeoutError"),
        ("malformed", "failed", "ValueError"),
    ],
)
def test_sample_trip_handles_mock_search_faults(fault_mode, expected_status, expected_error):
    result = run_sample_trip(make_request(), fault_mode)

    assert result["specialist_results_ready"] is False
    assert result["itinerary"] is None
    assert result["booking_confirmed"] is False
    assert set(result["search_status"]) == {"flights", "stays", "activities", "dining"}
    for status in result["search_status"].values():
        assert status.status == expected_status
        assert status.attempts == MAX_SEARCH_ATTEMPTS
        assert status.returned_options == 0
        if expected_error is None:
            assert status.error is None
        else:
            assert expected_error in (status.error or "")

    traces = {trace.tool_name: trace for trace in result["tool_traces"]}
    assert set(traces) == set(result["search_status"])
    assert all(trace.attempts == MAX_SEARCH_ATTEMPTS for trace in traces.values())
    assert all(trace.status == expected_status for trace in traces.values())


def test_approved_sample_trip_is_confirmed():
    result = run_sample_trip(make_request(), "normal", approved=True)

    assert result["approved"] is True
    assert result["booking_confirmed"] is True


def test_graph_accepts_custom_llm_provider():
    result = run_sample_trip(make_request(), "normal", llm_provider=TestLLMProvider())

    assert result["planning_note"].startswith("TEST_PROVIDER:")
    assert result["critic_note"].startswith("TEST_PROVIDER:")


def test_search_broadens_until_minimum_options_are_returned():
    levels: list[int] = []

    def search(level: int) -> list[str]:
        levels.append(level)
        return ["option"] * (level + 1)

    options, status = _search_with_broadening(
        search,
        SearchBroadeningPlan(
            tool_name="test_search",
            state_key="test_options",
            minimum_options=3,
            broadening_steps=("step 1", "step 2"),
        ),
    )

    assert levels == [0, 1, 2]
    assert len(options) == 3
    assert status.status == "success"
    assert status.attempts == MAX_SEARCH_ATTEMPTS
    assert status.broadened_with == ["step 1", "step 2"]


def test_search_stops_early_when_threshold_is_met():
    levels: list[int] = []

    def search(level: int) -> list[str]:
        levels.append(level)
        return ["one", "two"]

    plan = SearchBroadeningPlan(
        tool_name="test_search",
        state_key="test_options",
        minimum_options=2,
        broadening_steps=(),
    )
    _, status = _search_with_broadening(search, plan)

    assert levels == [0]
    assert status.attempts == 1


def test_search_reports_failure_after_three_exceptions():
    levels: list[int] = []

    def search(level: int) -> list[str]:
        levels.append(level)
        raise TimeoutError("mock timeout")

    plan = SearchBroadeningPlan(
        tool_name="test_search",
        state_key="test_options",
        minimum_options=3,
        broadening_steps=(),
    )
    options, status = _search_with_broadening(search, plan)

    assert options == []
    assert levels == [0, 1, 2]
    assert status.status == "failed"
    assert status.attempts == 3
    assert "mock timeout" in (status.error or "")


def test_search_reports_insufficient_after_three_empty_results():
    plan = SearchBroadeningPlan(
        tool_name="test_search",
        state_key="test_options",
        minimum_options=3,
        broadening_steps=("step 1", "step 2"),
    )
    options, status = _search_with_broadening(lambda _level: [], plan)

    assert options == []
    assert status.status == "insufficient"
    assert status.attempts == 3
    assert status.returned_options == 0


def test_trip_uses_individual_preference_matching_strategy():
    result = run_sample_trip(make_request(), "normal")

    assert "individual travel plan" in result["planning_note"].lower()
