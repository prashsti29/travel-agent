import json
from pathlib import Path

import pytest

from src.graph.travel_graph import run_sample_trip
from src.models.trip import TripRequest


with (Path(__file__).parents[1] / "evals" / "benchmark" / "trips.json").open() as file:
    BASELINE_TRIPS = json.load(file)


@pytest.mark.parametrize("case", BASELINE_TRIPS, ids=lambda case: case["id"])
def test_baseline_trip_request_runs(case):
    trip = TripRequest.model_validate(case["trip"])
    result = run_sample_trip(trip, "normal")

    assert result["specialist_results_ready"] is True
    assert len(result["flight_options"]) == 3
    assert len(result["stay_options"]) == 3
    assert len(result["activities"]) == 5
    assert len(result["dining_options"]) >= 0

    required_diets = {diet.lower() for diet in trip.dietary_needs}
    assert all(
        required_diets.issubset({diet.lower() for diet in option.suitable_diets})
        for option in result["dining_options"]
    )
    assert result["itinerary"] is not None
    assert all(trace.status == "success" for trace in result["tool_traces"])
