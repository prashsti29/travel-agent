from datetime import date
from decimal import Decimal
from typing import Literal

from src.models.trip import Activity, DiningOption, FlightOption, FlightRoute, StayOption

MockFaultMode = Literal["normal", "empty", "timeout", "malformed"]


def _apply_mock_mode(mode: MockFaultMode) -> None:
    if mode == "timeout":
        raise TimeoutError("mock provider timed out")
    if mode == "malformed":
        raise ValueError("mock provider returned malformed data")


class MockFlightTool:
    def __init__(self, mode: MockFaultMode) -> None:
        self.mode = mode

    def search(
        self,
        origin: str,
        destination: str,
        start_date: date,
        end_date: date,
        broadening_level: int = 0,
    ) -> list[FlightOption]:
        _apply_mock_mode(self.mode)
        if self.mode == "empty":
            return []
        count = broadening_level + 1
        options = []
        for index in range(count):
            stops = min(index, 2)
            hubs = ["HUB", "CON"][:stops]
            outbound_route = ["ORG", *hubs, "DST"]
            return_route = list(reversed(outbound_route))
            # Total flight time must not decrease as stops increase;
            # each additional hop adds flying time plus layover minutes.
            outbound_total_minutes = 510 + 60 * stops
            return_total_minutes = 480 + 60 * stops
            options.append(
                FlightOption(
                    origin=origin,
                    destination=destination,
                    outbound=FlightRoute(
                        airports=outbound_route,
                        duration_minutes=outbound_total_minutes,
                    ),
                    returning=FlightRoute(
                        airports=return_route,
                        duration_minutes=return_total_minutes,
                    ),
                    price_inr=Decimal("95000.00") + (Decimal("5000.00") * index),
                    ground_transfer_note=(
                        "Synthetic mock route only; real airports and transfers are not resolved."
                    ),
                )
            )
        return options


class MockStayTool:
    def __init__(self, mode: MockFaultMode) -> None:
        self.mode = mode

    def search(
        self,
        destination: str,
        budget_inr: float,
        start_date: date,
        end_date: date,
        broadening_level: int = 0,
    ) -> list[StayOption]:
        _apply_mock_mode(self.mode)
        if self.mode == "empty":
            return []
        del budget_inr
        areas = ["City Center", "Old Town", "Beachfront"]
        return [
            StayOption(
                name=f"Mock Hotel {destination} {index + 1}",
                area=areas[index % len(areas)],
                check_in=f"{start_date}T14:00:00",
                check_out=f"{end_date}T11:00:00",
                price_per_night_inr=Decimal("4200.00") + (Decimal("300.00") * index),
                rating=4.2 - (0.1 * index),
            )
            for index in range(broadening_level + 1)
        ]


class MockActivityTool:
    def __init__(self, mode: MockFaultMode) -> None:
        self.mode = mode

    def search(self, destination: str, broadening_level: int = 0) -> list[Activity]:
        _apply_mock_mode(self.mode)
        if self.mode == "empty":
            return []
        del destination
        categories = [
            ("Old Quarter Walk", "culture", "City Center", 120, "600.00"),
            ("Sunset Viewpoint", "sightseeing", "Coastal Road", 90, "300.00"),
            ("Local History Museum", "culture", "Old Town", 100, "450.00"),
            ("Botanical Garden", "nature", "North District", 150, "250.00"),
            ("Craft Market", "shopping", "City Center", 90, "0.00"),
        ]
        count = min(2 + (broadening_level * 2), len(categories))
        return [
            Activity(
                name=name,
                area=area,
                category=category,
                duration_minutes=duration,
                cost_inr=Decimal(cost),
                opening_hours="09:00-18:00",
            )
            for name, category, area, duration, cost in categories[:count]
        ]


class MockDiningTool:
    def __init__(self, mode: MockFaultMode) -> None:
        self.mode = mode

    def search(
        self,
        destination: str,
        broadening_level: int = 0,
    ) -> list[DiningOption]:
        _apply_mock_mode(self.mode)
        if self.mode == "empty":
            return []
        del destination
        restaurants = [
            ("The Local Table", ["regional", "vegetarian"], ["vegetarian"], "850.00"),
            ("Spice Route", ["Indian"], ["vegetarian", "vegan"], "900.00"),
            ("Harbor Kitchen", ["seafood"], [], "1200.00"),
            ("Green Bowl", ["healthy", "international"], ["vegetarian", "vegan", "gluten-free"], "700.00"),
            ("Market Street Cafe", ["cafe", "regional"], ["vegetarian"], "500.00"),
        ]
        areas = ["City Center", "Old Town", "Market District", "Harborfront", "North District"]
        counts = [1, 3, 5]
        count = counts[min(broadening_level, len(counts) - 1)]
        return [
            DiningOption(
                name=name,
                area=areas[index],
                cuisine=cuisine,
                suitable_diets=diets,
                estimated_price_per_person_inr=Decimal(price),
            )
            for index, (name, cuisine, diets, price) in enumerate(restaurants[:count])
        ]
