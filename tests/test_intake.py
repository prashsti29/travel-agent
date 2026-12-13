from datetime import date
from decimal import Decimal

import pytest

from src.agents.intake import IntakeDraft, IntakeSession, ask_missing_fields


def test_missing_fields_are_reported_one_by_one():
    session = IntakeSession()

    assert session.missing_fields() == [
        "destination",
        "start_date",
        "end_date",
        "traveler_name",
        "traveler_budget_inr",
        "total_budget_inr",
    ]


def test_intake_session_requires_all_fields_before_validation():
    with pytest.raises(ValueError, match="Missing required fields"):
        IntakeSession().validate()


def test_conversational_intake_builds_trip_request():
    answers = iter([
        "Jaipur",
        "2027-02-10",
        "2027-02-13",
        "Asha",
        "25000",
        "35000",
    ])

    session = ask_missing_fields(IntakeDraft(), lambda prompt: next(answers))
    trip = session.validate()

    assert trip.destination == "Jaipur"
    assert trip.start_date == date(2027, 2, 10)
    assert trip.travelers[0].name == "Asha"
    assert trip.travelers[0].budget_inr == Decimal("25000")
    assert trip.total_budget_inr == Decimal("35000")


def test_partial_draft_keeps_existing_values():
    draft = IntakeDraft(
        destination="Goa",
        traveler_name="Ravi",
    )

    session = IntakeSession(draft)

    assert "destination" not in session.missing_fields()
    assert "traveler_name" not in session.missing_fields()
