from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from src.agents.intake import IntakeDraft, IntakeSession, ask_missing_fields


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
        "group_size",
    ]


def test_intake_session_requires_all_fields_before_validation():
    with pytest.raises(ValueError, match="Missing required fields"):
        IntakeSession().validate()


def test_conversational_intake_uses_group_size_and_one_shared_budget():
    ask, _ = _answers([
        "Jaipur",
        "2027-02-10",
        "2027-02-13",
        "35000",
        "5",
        "anniversary trip",
    ])

    session = ask_missing_fields(IntakeDraft(), ask)
    trip = session.validate()

    assert trip.destination == "Jaipur"
    assert trip.start_date == date(2027, 2, 10)
    assert trip.group_size == 5
    assert trip.travelers == []
    assert trip.total_budget_inr == Decimal("35000")
    assert trip.miscellaneous == {"notes": "anniversary trip"}


def test_group_size_does_not_create_individual_profiles():
    ask, _ = _answers([
        "Goa",
        "2027-02-10",
        "2027-02-13",
        "70000",
        "5",
        "",
    ])

    prompts: list[str] = []

    def tracking_ask(prompt: str) -> str:
        prompts.append(prompt)
        return ask(prompt)

    trip = ask_missing_fields(IntakeDraft(), tracking_ask).validate()

    assert trip.group_size == 5
    assert trip.travelers == []
    assert not any("traveler " in prompt.lower() for prompt in prompts)


def test_invalid_required_answers_are_retried_with_an_explanation():
    ask, prompts = _answers([
        "Goa",
        "not-a-date",
        "2027-02-10",
        "2027-02-13",
        "40000",
        "2",
        "",
        "",
    ])

    trip = ask_missing_fields(IntakeDraft(), ask).validate()

    assert trip.start_date == date(2027, 2, 10)
    assert "invalid" in prompts[2].lower()


def test_partial_draft_keeps_existing_values():
    draft = IntakeDraft(
        destination="Goa",
        total_budget_inr=Decimal("40000"),
        group_size=5,
    )

    session = IntakeSession(draft)

    assert "destination" not in session.missing_fields()
    assert "group_size" not in session.missing_fields()


def test_invalid_trip_dates_are_rejected_after_intake():
    draft = IntakeDraft(
        destination="Goa",
        start_date=date(2027, 2, 13),
        end_date=date(2027, 2, 10),
        total_budget_inr=Decimal("40000"),
        group_size=5,
    )

    with pytest.raises(ValidationError, match="end_date must not be before start_date"):
        IntakeSession(draft).validate()
