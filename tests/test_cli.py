from app.cli import create_goa_sample
from src.models.trip import TripRequest


def test_create_goa_sample():
    trip_request = create_goa_sample()

    assert isinstance(trip_request, TripRequest)
    assert trip_request.destination == "Goa"
    assert len(trip_request.travelers) == 1
    assert trip_request.total_budget_inr == 40000
