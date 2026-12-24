from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from src.models.trip import BudgetReport, Pace, Traveler, TripRequest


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


def test_trip_can_have_group_size_without_individual_profiles():
    request = make_request(travelers=[], group_size=5)

    assert request.group_size == 5
    assert request.travelers == []


def test_individual_traveler_budget_is_optional():
    traveler = Traveler(name="Asha")

    assert traveler.budget_inr is None


def test_traveler_profiles_cannot_exceed_group_size():
    with pytest.raises(ValidationError, match="traveler profiles cannot exceed group_size"):
        make_request(
            group_size=1,
            travelers=[
                {"name": "Asha"},
                {"name": "Ravi"},
            ],
        )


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
        total_estimated_inr=Decimal("32000.00"),
        total_budget_inr=Decimal("40000.00"),
        remaining_inr=Decimal("8000.00"),
    )

    assert report.remaining_inr == Decimal("8000.00")


def test_invalid_budget_remaining_is_rejected():
    with pytest.raises(ValidationError, match="remaining_inr must equal"):
        BudgetReport(
            total_estimated_inr=Decimal("35000.00"),
            total_budget_inr=Decimal("40000.00"),
            remaining_inr=Decimal("1000.00"),
        )
