from datetime import date

from src.graph.travel_graph import build_travel_graph, run_sample_trip
from src.models.trip import TripRequest


def make_request():
    return TripRequest.model_validate(
        {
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


def test_graph_compiles():
    assert build_travel_graph() is not None


def test_sample_trip_runs_without_approval():
    result = run_sample_trip(make_request(), approved=False)

    assert result["itinerary"] is not None
    assert result["booking_confirmed"] is False
    assert result["specialist_results_ready"] is True
    assert len(result["flight_options"]) == 1
    assert len(result["stay_options"]) == 1
    assert len(result["activities"]) == 2
    assert len(result["dining_options"]) == 1


def test_approved_sample_trip_is_confirmed():
    result = run_sample_trip(make_request(), approved=True)

    assert result["approved"] is True
    assert result["booking_confirmed"] is True


def test_graph_accepts_custom_llm_provider():
    result = run_sample_trip(make_request(), llm_provider=TestLLMProvider())

    assert result["planning_note"].startswith("TEST_PROVIDER:")
    assert result["critic_note"].startswith("TEST_PROVIDER:")


def test_solo_trip_uses_close_preference_matching_strategy():
    result = run_sample_trip(make_request())

    assert "solo plan" in result["planning_note"].lower()
    assert "minimize" in result["planning_note"].lower()


def test_group_trip_uses_varied_flexible_strategy():
    trip = make_request().model_copy(update={"group_size": 5})
    result = run_sample_trip(trip)

    assert "group plan" in result["planning_note"].lower()
    assert "flexible" in result["planning_note"].lower()
