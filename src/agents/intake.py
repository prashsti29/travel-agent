from datetime import date
from decimal import Decimal
from typing import Callable

from pydantic import BaseModel, ConfigDict, Field

from src.models.trip import Traveler, TripRequest


class IntakeDraft(BaseModel):
    model_config = ConfigDict(extra="ignore")

    destination: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    traveler_name: str | None = None
    traveler_budget_inr: Decimal | None = Field(default=None, gt=0)
    total_budget_inr: Decimal | None = Field(default=None, gt=0)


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
        if not self.draft.traveler_name:
            missing.append("traveler_name")
        if self.draft.traveler_budget_inr is None:
            missing.append("traveler_budget_inr")
        if self.draft.total_budget_inr is None:
            missing.append("total_budget_inr")
        return missing

    def validate(self) -> TripRequest:
        missing = self.missing_fields()
        if missing:
            raise ValueError(f"Missing required fields: {', '.join(missing)}")

        draft = self.draft
        traveler = Traveler(
            name=draft.traveler_name,
            budget_inr=draft.traveler_budget_inr,
        )
        return TripRequest(
            destination=draft.destination,
            start_date=draft.start_date,
            end_date=draft.end_date,
            travelers=[traveler],
            total_budget_inr=draft.total_budget_inr,
        )


def ask_missing_fields(
    draft: IntakeDraft,
    ask: Callable[[str], str],
) -> IntakeSession:
    """Ask for missing values one at a time, returning a validated intake session."""
    session = IntakeSession(draft)

    while session.missing_fields():
        field = session.missing_fields()[0]

        if field == "destination":
            draft.destination = ask("Destination")
        elif field == "start_date":
            draft.start_date = date.fromisoformat(ask("Start date (YYYY-MM-DD)"))
        elif field == "end_date":
            draft.end_date = date.fromisoformat(ask("End date (YYYY-MM-DD)"))
        elif field == "traveler_name":
            draft.traveler_name = ask("Traveler name")
        elif field == "traveler_budget_inr":
            draft.traveler_budget_inr = Decimal(ask("Traveler budget in INR"))
        elif field == "total_budget_inr":
            draft.total_budget_inr = Decimal(ask("Total trip budget in INR"))

    return session
