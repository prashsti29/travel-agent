from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from src.models.trip import BudgetReport, FlightOption, Pace, Traveler, TripRequest
from tests.flight_factory import make_flight_option


def make_request(**overrides):
    data = {
        "origin": "Mumbai",
        "destination": "Goa",
        "start_date": date(2027, 1, 10),
        "end_date": date(2027, 1, 13),
        "travelers": [
            {
                "name": "Asha",
                "budget_inr": "30000.00",
                "interests": ["beaches", "food"],
                "dietary_needs": ["vegetarian"],
                "pace": "relaxed",
            }
        ],
        "total_budget_inr": "40000.00",
    }
    data.update(overrides)
    return TripRequest.model_validate(data)


def test_valid_trip_request():
    request = make_request()

    assert request.destination == "Goa"
    assert request.currency == "INR"
    assert request.travelers[0].pace == Pace.RELAXED


def test_end_date_must_not_precede_start_date():
    with pytest.raises(ValidationError, match="end_date must not be before start_date"):
        make_request(end_date=date(2027, 1, 9))


def test_traveler_budgets_must_not_exceed_total_budget():
    with pytest.raises(ValidationError, match="traveler budgets must not exceed"):
        make_request(
            travelers=[
                {
                    "name": "Asha",
                    "budget_inr": "45000.00",
                }
            ],
            total_budget_inr="40000.00",
        )


def test_trip_allows_at_most_one_traveler_profile():
    request = make_request(travelers=[])

    assert request.travelers == []


def test_individual_traveler_budget_is_optional():
    traveler = Traveler(name="Asha")

    assert traveler.budget_inr is None


def test_trip_rejects_multiple_traveler_profiles():
    with pytest.raises(ValidationError):
        make_request(
            travelers=[
                {"name": "Asha"},
                {"name": "Ravi"},
            ],
        )


def test_flight_option_tracks_round_trip_legs_and_layovers():
    option = make_flight_option(outbound_stops=1, return_stops=2)

    assert option.outbound_stops == 1
    assert option.return_stops == 2
    assert option.layovers == 3
    assert option.duration_minutes == (
        option.outbound_duration_minutes + option.return_duration_minutes
    )


def test_flight_option_rejects_a_return_route_that_does_not_reverse_outbound():
    option_data = make_flight_option().model_dump()
    option_data["returning"]["airports"][0] = "JAI"

    with pytest.raises(ValidationError, match="return route must start"):
        FlightOption.model_validate(option_data)


def test_flight_route_rejects_invalid_airport_code():
    option_data = make_flight_option().model_dump()
    option_data["outbound"]["airports"][0] = "MUMBAI"

    with pytest.raises(ValidationError, match="three-letter uppercase IATA codes"):
        FlightOption.model_validate(option_data)


def test_miscellaneous_is_none_when_no_extra_context_is_provided():
    request = make_request()

    assert request.miscellaneous is None
    assert request.travelers[0].miscellaneous is None


def test_unknown_traveler_fields_are_captured_as_miscellaneous():
    traveler = Traveler.model_validate(
        {
            "name": "Asha",
            "budget_inr": "30000.00",
            "shoe_size": 38,
            "languages": ["English", "Hindi"],
        }
    )

    assert traveler.miscellaneous == {
        "shoe_size": 38,
        "languages": ["English", "Hindi"],
    }


def test_unknown_trip_fields_are_captured_as_miscellaneous():
    request = make_request(
        anniversary=True,
        notes={"preferred_hotel": "near the beach"},
    )

    assert request.miscellaneous == {
        "anniversary": True,
        "notes": {"preferred_hotel": "near the beach"},
    }


def test_existing_miscellaneous_is_merged_with_unknown_fields():
    traveler = Traveler.model_validate(
        {
            "name": "Asha",
            "budget_inr": "30000.00",
            "miscellaneous": {"passport_country": "India"},
            "shirt_size": "M",
        }
    )

    assert traveler.miscellaneous == {
        "passport_country": "India",
        "shirt_size": "M",
    }


def test_budget_remaining_is_consistent():
    report = BudgetReport(
        flights_inr=Decimal("10000.00"),
        stay_inr=Decimal("12000.00"),
        activities_inr=Decimal("3000.00"),
        food_inr=Decimal("5000.00"),
        miscellaneous_inr=Decimal("2000.00"),
        total_estimated_inr=Decimal("32000.00"),
        total_budget_inr=Decimal("40000.00"),
        remaining_inr=Decimal("8000.00"),
    )

    assert report.remaining_inr == Decimal("8000.00")


def test_invalid_budget_remaining_is_rejected():
    with pytest.raises(ValidationError, match="remaining_inr must equal"):
        BudgetReport(
            flights_inr=Decimal("10000.00"),
            stay_inr=Decimal("12000.00"),
            activities_inr=Decimal("3000.00"),
            food_inr=Decimal("5000.00"),
            miscellaneous_inr=Decimal("5000.00"),
            total_estimated_inr=Decimal("35000.00"),
            total_budget_inr=Decimal("40000.00"),
            remaining_inr=Decimal("1000.00"),
        )
