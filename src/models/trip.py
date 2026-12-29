from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator


def _collect_miscellaneous(data: object, known_fields: set[str]) -> object:
    if not isinstance(data, dict):
        return data

    result = dict(data)
    existing = result.get("miscellaneous")

    if existing is not None and not isinstance(existing, dict):
        raise ValueError("miscellaneous must be a JSON object or null")

    captured = dict(existing or {})
    unknown_fields = {
        key: value
        for key, value in result.items()
        if key not in known_fields and key != "miscellaneous"
    }
    captured.update(unknown_fields)

    for key in unknown_fields:
        result.pop(key)

    result["miscellaneous"] = captured or None
    return result


class Pace(str, Enum):
    RELAXED = "relaxed"
    MODERATE = "moderate"
    PACKED = "packed"


class Traveler(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)
    budget_inr: Optional[Decimal] = Field(default=None, gt=0, decimal_places=2)
    interests: list[str] = Field(default_factory=list)
    dietary_needs: list[str] = Field(default_factory=list)
    mobility_needs: list[str] = Field(default_factory=list)
    pace: Pace = Pace.MODERATE
    dealbreakers: list[str] = Field(default_factory=list)
    miscellaneous: Optional[dict[str, JsonValue]] = None

    @model_validator(mode="before")
    @classmethod
    def collect_miscellaneous(cls, data: object) -> object:
        known_fields = {
            "name",
            "budget_inr",
            "interests",
            "dietary_needs",
            "mobility_needs",
            "pace",
            "dealbreakers",
            "miscellaneous",
        }
        return _collect_miscellaneous(data, known_fields)


class TripRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    origin: str = Field(min_length=1, max_length=150)
    destination: str = Field(min_length=1, max_length=150)
    start_date: date
    end_date: date
    travelers: list[Traveler] = Field(default_factory=list, max_length=1)
    total_budget_inr: Decimal = Field(gt=0, decimal_places=2)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    interests: list[str] = Field(default_factory=list)
    dietary_needs: list[str] = Field(default_factory=list)
    mobility_needs: list[str] = Field(default_factory=list)
    dealbreakers: list[str] = Field(default_factory=list)
    pace: Pace = Pace.MODERATE
    miscellaneous: Optional[dict[str, JsonValue]] = None

    @model_validator(mode="before")
    @classmethod
    def collect_miscellaneous(cls, data: object) -> object:
        known_fields = {
            "origin",
            "destination",
            "start_date",
            "end_date",
            "travelers",
            "total_budget_inr",
            "currency",
            "interests",
            "dietary_needs",
            "mobility_needs",
            "dealbreakers",
            "pace",
            "miscellaneous",
        }
        return _collect_miscellaneous(data, known_fields)

    @model_validator(mode="after")
    def validate_dates_and_budget(self) -> "TripRequest":
        if self.end_date < self.start_date:
            raise ValueError("end_date must not be before start_date")

        traveler_budget = sum(
            (traveler.budget_inr or Decimal("0") for traveler in self.travelers),
            Decimal("0"),
        )
        if traveler_budget > self.total_budget_inr:
            raise ValueError("optional traveler budgets must not exceed the total trip budget")

        return self


class FlightRoute(BaseModel):
    model_config = ConfigDict(extra="forbid")

    airports: list[str] = Field(min_length=2, max_length=4)
    duration_minutes: int = Field(gt=0, le=2880)

    @model_validator(mode="after")
    def validate_airport_codes(self) -> "FlightRoute":
        invalid_codes = any(
            len(code) != 3
            or not code.isascii()
            or not code.isalpha()
            or not code.isupper()
            for code in self.airports
        )
        if invalid_codes:
            raise ValueError("route airports must be three-letter uppercase IATA codes")
        if any(first == second for first, second in zip(self.airports, self.airports[1:])):
            raise ValueError("consecutive route airports must be different")
        return self

    @property
    def stops(self) -> int:
        return len(self.airports) - 2


class FlightOption(BaseModel):
    model_config = ConfigDict(extra="forbid")

    origin: str = Field(min_length=1)
    destination: str = Field(min_length=1)
    outbound: FlightRoute
    returning: FlightRoute
    price_inr: Decimal = Field(gt=0, decimal_places=2)
    ground_transfer_note: str | None = None

    @model_validator(mode="after")
    def validate_flight_routes(self) -> "FlightOption":
        if self.outbound.airports[0] == self.outbound.airports[-1]:
            raise ValueError("outbound route must travel between different airports")
        if self.returning.airports[0] != self.outbound.airports[-1]:
            raise ValueError("return route must start at the outbound destination airport")
        if self.returning.airports[-1] != self.outbound.airports[0]:
            raise ValueError("return route must end at the outbound origin airport")
        return self

    @property
    def outbound_stops(self) -> int:
        return self.outbound.stops

    @property
    def return_stops(self) -> int:
        return self.returning.stops

    @property
    def outbound_duration_minutes(self) -> int:
        return self.outbound.duration_minutes

    @property
    def return_duration_minutes(self) -> int:
        return self.returning.duration_minutes

    @property
    def duration_minutes(self) -> int:
        return self.outbound_duration_minutes + self.return_duration_minutes

    @property
    def layovers(self) -> int:
        return self.outbound_stops + self.return_stops


class StayOption(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    area: str = Field(min_length=1)
    check_in: str
    check_out: str
    price_per_night_inr: Decimal = Field(gt=0, decimal_places=2)
    rating: Optional[float] = Field(default=None, ge=0, le=5)


class DiningOption(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    area: str = Field(min_length=1)
    cuisine: list[str] = Field(default_factory=list)
    suitable_diets: list[str] = Field(default_factory=list)
    estimated_price_per_person_inr: Decimal = Field(gt=0, decimal_places=2)


class Activity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    area: str = Field(min_length=1)
    category: str = Field(min_length=1)
    duration_minutes: int = Field(gt=0)
    cost_inr: Decimal = Field(ge=0, decimal_places=2)
    opening_hours: Optional[str] = None


class PlannedActivity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    activity: Activity
    start_time: str
    end_time: str


class DayPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    date: date
    activities: list[PlannedActivity] = Field(default_factory=list)
    dining: list[DiningOption] = Field(default_factory=list)


class Itinerary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trip: TripRequest
    flight: FlightOption
    stay: StayOption
    days: list[DayPlan] = Field(default_factory=list)
    approved: bool = False


class BudgetReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    flights_inr: Decimal = Field(default=Decimal("0.00"), ge=0, decimal_places=2)
    stay_inr: Decimal = Field(default=Decimal("0.00"), ge=0, decimal_places=2)
    activities_inr: Decimal = Field(default=Decimal("0.00"), ge=0, decimal_places=2)
    food_inr: Decimal = Field(default=Decimal("0.00"), ge=0, decimal_places=2)
    miscellaneous_inr: Decimal = Field(default=Decimal("0.00"), ge=0, decimal_places=2)
    total_estimated_inr: Decimal = Field(ge=0, decimal_places=2)
    total_budget_inr: Decimal = Field(gt=0, decimal_places=2)
    remaining_inr: Decimal = Field(decimal_places=2)
    per_person_remaining_inr: dict[str, Decimal] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_totals(self) -> "BudgetReport":
        expected_total = (
            self.flights_inr
            + self.stay_inr
            + self.activities_inr
            + self.food_inr
            + self.miscellaneous_inr
        )
        if self.total_estimated_inr != expected_total:
            raise ValueError("total_estimated_inr must equal the sum of budget categories")
        expected_remaining = self.total_budget_inr - self.total_estimated_inr
        if self.remaining_inr != expected_remaining:
            raise ValueError("remaining_inr must equal total_budget minus total_estimated")
        return self


class CriticIssue(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: str = Field(min_length=1)
    description: str = Field(min_length=1)
    severity: str = Field(pattern="^(info|warning|error)$")
    affected_day: Optional[date] = None


class SearchStatus(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str = Field(pattern="^(success|insufficient|failed)$")
    attempts: int = Field(ge=0, le=3)
    minimum_options: int = Field(gt=0)
    returned_options: int = Field(ge=0)
    broadened_with: list[str] = Field(default_factory=list)
    error: Optional[str] = None


class ToolTrace(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool_name: str = Field(min_length=1)
    attempts: int = Field(ge=1, le=3)
    returned_options: int = Field(ge=0)
    duration_ms: float = Field(ge=0)
    status: str = Field(pattern="^(success|insufficient|failed)$")
    error: Optional[str] = None
