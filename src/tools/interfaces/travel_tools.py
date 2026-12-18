from typing import Protocol

from src.models.trip import Activity, DiningOption, FlightOption, StayOption


class FlightTool(Protocol):
    def search(self, origin: str, destination: str) -> list[FlightOption]: ...


class StayTool(Protocol):
    def search(
        self,
        destination: str,
        budget_inr: float,
        group_size: int,
    ) -> list[StayOption]: ...


class ActivityTool(Protocol):
    def search(self, destination: str) -> list[Activity]: ...


class DiningTool(Protocol):
    def search(self, destination: str, party_size: int) -> list[DiningOption]: ...
