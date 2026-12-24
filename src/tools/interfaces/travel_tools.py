from datetime import date
from typing import Protocol

from src.models.trip import Activity, DiningOption, FlightOption, StayOption


class FlightTool(Protocol):
    def search(
        self,
        origin: str,
        destination: str,
        start_date: date,
        end_date: date,
        broadening_level: int = 0,
    ) -> list[FlightOption]: ...


class StayTool(Protocol):
    def search(
        self,
        destination: str,
        budget_inr: float,
        group_size: int,
        start_date: date,
        end_date: date,
        broadening_level: int = 0,
    ) -> list[StayOption]: ...


class ActivityTool(Protocol):
    def search(self, destination: str, broadening_level: int = 0) -> list[Activity]: ...


class DiningTool(Protocol):
    def search(
        self,
        destination: str,
        party_size: int | None = None,
        broadening_level: int = 0,
    ) -> list[DiningOption]: ...
