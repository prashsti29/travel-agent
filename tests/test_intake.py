from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from src.agents.intake import (
    DestinationInterestSuggestions,
    IntakeDraft,
    IntakeSession,
    ask_missing_fields,
    destination_interest_options,
)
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
        "origin",
        "destination",
        "start_date",
        "end_date",
        "total_budget_inr",
    ]


def test_intake_session_requires_all_fields_before_validation():
    with pytest.raises(ValueError, match="Missing required fields"):
        IntakeSession().validate()


def test_individual_intake_collects_selectable_preferences():
    ask, _ = _answers([
        "Mumbai",
        "Jaipur",
        "2027-02-10",
        "2027-02-13",
        "35000",
        "1, 4, other: bird watching",
        "1, 3",
        "0",
        "1",
        "0",
        "anniversary trip",
    ])

    session = ask_missing_fields(IntakeDraft(), ask)
    trip = session.validate()

    assert trip.destination == "Jaipur"
    assert trip.origin == "Mumbai"
    assert trip.start_date == date(2027, 2, 10)
    assert trip.travelers == []
    assert trip.total_budget_inr == Decimal("35000")
    assert trip.interests == ["Forts and palaces", "Markets and shopping", "bird watching"]
    assert trip.dietary_needs == ["Vegetarian", "Halal"]
    assert trip.mobility_needs == []
    assert trip.pace == Pace.RELAXED
    assert trip.dealbreakers == []
    assert trip.miscellaneous == {"notes": "anniversary trip"}


def test_intake_asks_only_trip_requirements():
    ask, _ = _answers([
        "Mumbai",
        "Goa",
        "2027-02-10",
        "2027-02-13",
        "70000",
        "",
        "0",
        "0",
        "2",
        "0",
        "",
    ])

    prompts: list[str] = []

    def tracking_ask(prompt: str) -> str:
        prompts.append(prompt)
        return ask(prompt)

    trip = ask_missing_fields(IntakeDraft(), tracking_ask).validate()

    assert trip.travelers == []
    assert not any("group" in prompt.lower() or "number of people" in prompt.lower() for prompt in prompts)


def test_invalid_required_answers_are_retried_with_an_explanation():
    ask, prompts = _answers([
        "Mumbai",
        "Goa",
        "not-a-date",
        "2027-02-10",
        "2027-02-13",
        "40000",
        "",
        "0",
        "0",
        "2",
        "0",
        "",
        "",
    ])

    trip = ask_missing_fields(IntakeDraft(), ask).validate()

    assert trip.start_date == date(2027, 2, 10)
    assert "invalid" in prompts[3].lower()


def test_partial_draft_keeps_existing_values():
    draft = IntakeDraft(
        destination="Goa",
        total_budget_inr=Decimal("40000"),
    )

    session = IntakeSession(draft)

    assert "destination" not in session.missing_fields()


def test_individual_trip_and_blank_preferences_default_to_moderate():
    ask, _ = _answers([
        "Mumbai",
        "Goa",
        "2027-02-10",
        "2027-02-13",
        "40000",
        "1, 2",
        "",
        "",
        "",
        "",
        "",
    ])

    trip = ask_missing_fields(IntakeDraft(), ask).validate()

    assert trip.interests == ["Beaches", "Local food"]
    assert trip.dietary_needs == []
    assert trip.pace == Pace.MODERATE


def test_invalid_preference_selection_is_retried():
    ask, prompts = _answers([
        "Mumbai",
        "Goa",
        "2027-02-10",
        "2027-02-13",
        "40000",
        "99",
        "2",
        "0",
        "0",
        "2",
        "0",
        "",
    ])

    trip = ask_missing_fields(IntakeDraft(), ask).validate()

    assert trip.interests == ["Local food"]
    assert "invalid selection" in prompts[6].lower()


def test_paris_interest_choices_are_destination_specific():
    options = destination_interest_options("Paris")

    assert "Art and museums" in options
    assert "French food and cafés" in options
    assert "Beaches" not in options


def test_interest_choices_use_provider_suggestions_when_available():
    class InterestProvider:
        def generate(self, prompt: str) -> str:
            return "unused"

        def generate_structured(self, prompt: str, schema: type) -> object:
            assert "Lisbon" in prompt
            assert "destination" in prompt
            return schema.model_validate(
                {
                    "interests": [
                        "Louvre and art",
                        "Parisian bakeries",
                        "Seine walks",
                        "Historic neighborhoods",
                        "Shopping",
                    ]
                }
            )

    options = destination_interest_options("Lisbon", InterestProvider())

    assert options[0] == "Louvre and art"
    assert "Beaches" not in options


def test_invalid_trip_dates_are_rejected_after_intake():
    draft = IntakeDraft(
        origin="Mumbai",
        destination="Goa",
        start_date=date(2027, 2, 13),
        end_date=date(2027, 2, 10),
        total_budget_inr=Decimal("40000"),
    )

    with pytest.raises(ValidationError, match="end_date must not be before start_date"):
        IntakeSession(draft).validate()
