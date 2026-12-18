from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Callable, TypeVar

from pydantic import BaseModel, ConfigDict, Field, JsonValue, ValidationError

from src.models.trip import Pace, Traveler, TripRequest

T = TypeVar("T")


class TravelerDraft(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: str | None = None
    budget_inr: Decimal | None = Field(default=None, gt=0)
    interests: list[str] = Field(default_factory=list)
    dietary_needs: list[str] = Field(default_factory=list)
    mobility_needs: list[str] = Field(default_factory=list)
    pace: Pace = Pace.MODERATE
    dealbreakers: list[str] = Field(default_factory=list)
    miscellaneous: dict[str, JsonValue] | None = None


class IntakeDraft(BaseModel):
    model_config = ConfigDict(extra="ignore")

    destination: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    total_budget_inr: Decimal | None = Field(default=None, gt=0)
    group_size: int | None = Field(default=None, ge=1, le=6)
    travelers: list[TravelerDraft] = Field(default_factory=list)
    miscellaneous: dict[str, JsonValue] | None = None


class IntakeSession:
    def __init__(self, draft: IntakeDraft | None = None) -> None:
        self.draft = draft or IntakeDraft()

    def missing_fields(self) -> list[str]:
        missing: list[str] = []
        if not self.draft.destination:
            missing.append("destination")
        if self.draft.start_date is None:
            missing.append("start_date")
        if self.draft.end_date is None:
            missing.append("end_date")
        if self.draft.total_budget_inr is None:
            missing.append("total_budget_inr")
        if self.draft.group_size is None:
            missing.append("group_size")
        for index, traveler in enumerate(self.draft.travelers, start=1):
            if not traveler.name:
                missing.append(f"traveler_{index}_name")
        return missing

    def validate(self) -> TripRequest:
        missing = self.missing_fields()
        if missing:
            raise ValueError(f"Missing required fields: {', '.join(missing)}")

        travelers = [
            Traveler(
                name=traveler.name,
                budget_inr=traveler.budget_inr,
                interests=traveler.interests,
                dietary_needs=traveler.dietary_needs,
                mobility_needs=traveler.mobility_needs,
                pace=traveler.pace,
                dealbreakers=traveler.dealbreakers,
                miscellaneous=traveler.miscellaneous,
            )
            for traveler in self.draft.travelers
        ]
        return TripRequest(
            destination=self.draft.destination,
            start_date=self.draft.start_date,
            end_date=self.draft.end_date,
            travelers=travelers,
            group_size=self.draft.group_size,
            total_budget_inr=self.draft.total_budget_inr,
            miscellaneous=self.draft.miscellaneous,
        )


def _ask_value(ask: Callable[[str], str], prompt: str, parse: Callable[[str], T]) -> T:
    current_prompt = prompt
    while True:
        answer = ask(current_prompt).strip()
        try:
            if not answer:
                raise ValueError("An answer is required.")
            return parse(answer)
        except (ValueError, InvalidOperation, ValidationError) as error:
            message = str(error).splitlines()[0]
            current_prompt = f"That answer is invalid ({message}). Please try again. {prompt}"


def _parse_positive_decimal(value: str) -> Decimal:
    amount = Decimal(value)
    if not amount.is_finite() or amount <= 0:
        raise ValueError("Enter an amount greater than zero.")
    return amount


def _parse_list(value: str) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def _parse_traveler_count(value: str) -> int:
    count = int(value)
    if not 1 <= count <= 6:
        raise ValueError("Enter a number from 1 to 6.")
    return count


def ask_missing_fields(
    draft: IntakeDraft,
    ask: Callable[[str], str],
) -> IntakeSession:
    """Ask required and optional trip details one question at a time."""
    session = IntakeSession(draft)

    required_prompts: dict[str, tuple[str, Callable[[str], object]]] = {
        "destination": ("Destination", str),
        "start_date": ("Start date (YYYY-MM-DD)", date.fromisoformat),
        "end_date": ("End date (YYYY-MM-DD)", date.fromisoformat),
        "total_budget_inr": ("Total trip budget in INR", _parse_positive_decimal),
        "group_size": ("Number of people traveling together (1-6)", _parse_traveler_count),
    }

    while session.missing_fields():
        field = session.missing_fields()[0]
        if field == "group_size":
            draft.group_size = _ask_value(ask, "Group size (1-6)", _parse_traveler_count)
            continue

        if field.startswith("traveler_"):
            parts = field.split("_")
            traveler_index = int(parts[1]) - 1
            traveler_field = "_".join(parts[2:])
            traveler = draft.travelers[traveler_index]
            if traveler_field == "name":
                traveler.name = str(_ask_value(ask, f"Traveler {traveler_index + 1} name", str))
            elif traveler_field == "budget_inr":
                traveler.budget_inr = Decimal(
                    str(_ask_value(ask, f"Traveler {traveler_index + 1} budget in INR", _parse_positive_decimal))
                )
            continue

        prompt, parser = required_prompts[field]
        value = _ask_value(ask, prompt, parser)
        setattr(draft, field, value)

    while draft.end_date < draft.start_date:
        draft.end_date = _ask_value(
            ask,
            "End date must be on or after the start date. Enter end date (YYYY-MM-DD)",
            date.fromisoformat,
        )

    allocated_budget = sum(
        (traveler.budget_inr or Decimal("0") for traveler in draft.travelers),
        Decimal("0"),
    )
    while draft.total_budget_inr < allocated_budget:
        draft.total_budget_inr = Decimal(
            str(
                _ask_value(
                    ask,
                    "Total trip budget must cover traveler budgets. Enter total budget in INR",
                    _parse_positive_decimal,
                )
            )
        )

    for index, traveler in enumerate(draft.travelers, start=1):
        traveler.interests = _optional_list(ask, f"Traveler {index} interests (comma-separated, or blank)")
        traveler.dietary_needs = _optional_list(ask, f"Traveler {index} dietary needs (comma-separated, or blank)")
        traveler.mobility_needs = _optional_list(ask, f"Traveler {index} mobility needs (comma-separated, or blank)")
        traveler.dealbreakers = _optional_list(ask, f"Traveler {index} dealbreakers (comma-separated, or blank)")
        traveler.pace = _optional_pace(ask, f"Traveler {index} pace: relaxed, moderate, or packed (blank for moderate)")
        extra = ask(f"Traveler {index} other context (blank for none)").strip()
        if extra:
            traveler.miscellaneous = {"notes": extra}

    trip_extra = ask("Other trip context (blank for none)").strip()
    if trip_extra:
        draft.miscellaneous = {"notes": trip_extra}

    return session


def _optional_list(ask: Callable[[str], str], prompt: str) -> list[str]:
    while True:
        answer = ask(prompt).strip()
        try:
            return _parse_list(answer)
        except ValueError:
            ask("Please provide comma-separated values, or leave blank.")


def _optional_pace(ask: Callable[[str], str], prompt: str) -> Pace:
    current_prompt = prompt
    while True:
        answer = ask(current_prompt).strip().lower()
        if not answer:
            return Pace.MODERATE
        try:
            return Pace(answer)
        except ValueError:
            current_prompt = f"Invalid pace. Choose relaxed, moderate, or packed. {prompt}"
