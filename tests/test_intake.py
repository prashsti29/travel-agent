from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from src.agents.intake import IntakeDraft, IntakeSession, TravelerDraft, ask_missing_fields
from src.models.trip import Pace


def _answers(values: list[str]):
    answers = iter(values)
    prompts: list[str] = []

    def ask(prompt: str) -> str:
        prompts.append(prompt)
        return next(answers)

    return ask, prompts


def test_missing_fields_are_reported_one_by_one():
    session = IntakeSession()

    assert session.missing_fields() == [
        "destination",
        "start_date",
        "end_date",
        "total_budget_inr",
        "travelers",
    ]


def test_intake_session_requires_all_fields_before_validation():
    with pytest.raises(ValueError, match="Missing required fields"):
        IntakeSession().validate()


def test_conversational_intake_builds_trip_request_and_preferences():
    ask, _ = _answers([
        "Jaipur",
        "2027-02-10",
        "2027-02-13",
        "35000",
        "1",
        "Asha",
        "25000",
        "beaches, food",
        "vegetarian",
        "",
        "long walks",
        "relaxed",
        "near the station",
        "anniversary trip",
    ])

    session = ask_missing_fields(IntakeDraft(), ask)
    trip = session.validate()

    assert trip.destination == "Jaipur"
    assert trip.start_date == date(2027, 2, 10)
    assert trip.travelers[0].name == "Asha"
    assert trip.travelers[0].budget_inr == Decimal("25000")
    assert trip.travelers[0].interests == ["beaches", "food"]
    assert trip.travelers[0].dietary_needs == ["vegetarian"]
    assert trip.travelers[0].pace == Pace.RELAXED
    assert trip.travelers[0].miscellaneous == {"notes": "near the station"}
    assert trip.miscellaneous == {"notes": "anniversary trip"}


def test_intake_supports_multiple_travelers():
    ask, _ = _answers([
        "Goa",
        "2027-02-10",
        "2027-02-13",
        "70000",
        "2",
        "Asha",
        "30000",
        "Ravi",
        "30000",
        "",
        "",
        "",
        "",
        "",
        "",
        "",
        "",
        "",
        "",
        "",
        "",
        "",
        "",
    ])

    trip = ask_missing_fields(IntakeDraft(), ask).validate()

    assert [traveler.name for traveler in trip.travelers] == ["Asha", "Ravi"]
    assert len(trip.travelers) == 2


def test_invalid_required_answers_are_retried_with_an_explanation():
    ask, prompts = _answers([
        "Goa",
        "not-a-date",
        "2027-02-10",
        "2027-02-13",
        "40000",
        "1",
        "Asha",
        "30000",
        "",
        "",
        "",
        "",
        "",
        "",
        "",
    ])

    trip = ask_missing_fields(IntakeDraft(), ask).validate()

    assert trip.start_date == date(2027, 2, 10)
    assert "invalid" in prompts[2].lower()


def test_invalid_pace_is_retried():
    ask, prompts = _answers([
        "Goa",
        "2027-02-10",
        "2027-02-13",
        "40000",
        "1",
        "Asha",
        "30000",
        "",
        "",
        "",
        "",
        "super fast",
        "relaxed",
        "",
        "",
    ])

    trip = ask_missing_fields(IntakeDraft(), ask).validate()

    assert trip.travelers[0].pace == Pace.RELAXED
    assert "invalid pace" in prompts[12].lower()


def test_partial_draft_keeps_existing_values():
    draft = IntakeDraft(
        destination="Goa",
        travelers=[TravelerDraft(name="Ravi", budget_inr=Decimal("20000"))],
    )

    session = IntakeSession(draft)

    assert "destination" not in session.missing_fields()
    assert "traveler_1_name" not in session.missing_fields()


def test_invalid_trip_dates_are_rejected_after_intake():
    draft = IntakeDraft(
        destination="Goa",
        start_date=date(2027, 2, 13),
        end_date=date(2027, 2, 10),
        total_budget_inr=Decimal("40000"),
        travelers=[TravelerDraft(name="Ravi", budget_inr=Decimal("20000"))],
    )

    with pytest.raises(ValidationError, match="end_date must not be before start_date"):
        IntakeSession(draft).validate()
