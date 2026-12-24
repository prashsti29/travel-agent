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

    origin: str | None = None
    destination: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    total_budget_inr: Decimal | None = Field(default=None, gt=0)
    group_size: int | None = Field(default=None, ge=1, le=6)
    travelers: list[TravelerDraft] = Field(default_factory=list)
    interests: list[str] = Field(default_factory=list)
    dietary_needs: list[str] = Field(default_factory=list)
    mobility_needs: list[str] = Field(default_factory=list)
    dealbreakers: list[str] = Field(default_factory=list)
    pace: Pace = Pace.MODERATE
    miscellaneous: dict[str, JsonValue] | None = None


class IntakeSession:
    def __init__(self, draft: IntakeDraft | None = None) -> None:
        self.draft = draft or IntakeDraft()

    def missing_fields(self) -> list[str]:
        missing: list[str] = []
        if not self.draft.origin:
            missing.append("origin")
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
            origin=self.draft.origin,
            destination=self.draft.destination,
            start_date=self.draft.start_date,
            end_date=self.draft.end_date,
            travelers=travelers,
            group_size=self.draft.group_size,
            total_budget_inr=self.draft.total_budget_inr,
            interests=self.draft.interests,
            dietary_needs=self.draft.dietary_needs,
            mobility_needs=self.draft.mobility_needs,
            dealbreakers=self.draft.dealbreakers,
            pace=self.draft.pace,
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
        "origin": ("Starting city / origin", str),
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

    audience = "your" if draft.group_size == 1 else "the group's"
    draft.interests = _ask_choices(
        ask,
        f"Choose {audience} interests",
        ["Adventure", "Beaches", "Culture and history", "Religious sites", "Food", "Nature", "Shopping", "Nightlife"],
        allow_other=True,
    )
    draft.dietary_needs = _ask_choices(
        ask,
        "Dietary needs",
        ["Vegetarian", "Vegan", "Halal", "Jain", "Gluten-free", "Dairy-free"],
        allow_none=True,
        allow_other=True,
    )
    draft.mobility_needs = _ask_choices(
        ask,
        "Mobility/accessibility needs",
        ["Step-free access", "Limited walking", "Wheelchair accessible"],
        allow_none=True,
        allow_other=True,
    )
    draft.pace = _ask_pace(ask)
    draft.dealbreakers = _ask_choices(
        ask,
        "Dealbreakers or must-avoid items",
        ["Long transfers", "Early starts", "Crowds", "Adventure activities", "Nightlife"],
        allow_none=True,
        allow_other=True,
    )

    trip_extra = ask("Other trip context (blank for none)").strip()
    if trip_extra:
        draft.miscellaneous = {"notes": trip_extra}

    return session


def _ask_choices(
    ask: Callable[[str], str],
    title: str,
    options: list[str],
    *,
    allow_none: bool = False,
    allow_other: bool = False,
) -> list[str]:
    menu = [f"{index}. {option}" for index, option in enumerate(options, start=1)]
    if allow_none:
        menu.append("0. None")
    if allow_other:
        menu.append("Type other: your text")
    prompt = f"{title} (choose numbers separated by commas; blank for none):\n" + "\n".join(menu)

    while True:
        answer = ask(prompt).strip()
        if not answer:
            return []

        selected: list[str] = []
        invalid = False
        for item in (part.strip() for part in answer.split(",")):
            if not item:
                continue
            if item.lower().startswith("other:") and allow_other:
                custom = item.partition(":")[2].strip()
                if custom:
                    selected.append(custom)
                else:
                    invalid = True
                continue
            try:
                number = int(item)
            except ValueError:
                invalid = True
                break
            if number == 0 and allow_none:
                return []
            if not 1 <= number <= len(options):
                invalid = True
                break
            selected.append(options[number - 1])

        if not invalid and selected:
            return list(dict.fromkeys(selected))
        if not invalid and not answer:
            return []
        prompt = "Invalid selection. Choose listed numbers, use 'other: text', or leave blank.\n" + prompt


def _ask_pace(ask: Callable[[str], str]) -> Pace:
    prompt = (
        "Preferred pace (choose one):\n"
        "1. Relaxed\n"
        "2. Moderate\n"
        "3. Packed\n"
        "Enter 1, 2, or 3 (blank defaults to moderate)"
    )
    current_prompt = prompt
    while True:
        answer = ask(current_prompt).strip().lower()
        if not answer:
            return Pace.MODERATE
        try:
            if answer in {"1", "2", "3"}:
                return [Pace.RELAXED, Pace.MODERATE, Pace.PACKED][int(answer) - 1]
            return Pace(answer)
        except ValueError:
            current_prompt = f"Invalid pace. Choose 1, 2, or 3.\n{prompt}"
