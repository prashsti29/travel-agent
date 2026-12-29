from datetime import date
from decimal import Decimal
from typing import Literal

from src.models.trip import Activity, DiningOption, FlightOption, FlightRoute, StayOption

_MOCK_CITY_AIRPORTS = {
    "mumbai": ("BOM", "IN", None),
    "goa": ("GOI", "IN", None),
    "delhi": ("DEL", "IN", None),
    "new delhi": ("DEL", "IN", None),
    "bengaluru": ("BLR", "IN", None),
    "bangalore": ("BLR", "IN", None),
    "kochi": ("COK", "IN", None),
    "roorkee": ("DEL", "IN", "Roorkee has no commercial airport; use Delhi (DEL) as the air gateway."),
    "rishikesh": ("DED", "IN", "Use Dehradun (DED) as Rishikesh's air gateway."),
    "jaipur": ("JAI", "IN", None),
    "varanasi": ("VNS", "IN", None),
    "paris": ("CDG", "FR", None),
}

# Configurable hub airports for fictional flight options
# Primary hubs by destination region; secondary hub used across all routes
PRIMARY_HUBS = {"CDG": "ZRH", "DEL": "ZRH", "BOM": "ZRH"}
SECONDARY_HUB = "IST"
DXB_PRIMARY_HUB = "DXB"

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
        origin_gateway = _MOCK_CITY_AIRPORTS.get(origin.casefold().strip())
        destination_gateway = _MOCK_CITY_AIRPORTS.get(destination.casefold().strip())
        if origin_gateway is None or destination_gateway is None:
            return []
        count = broadening_level + 1
        options = []
        origin_airport, origin_country, origin_transfer = origin_gateway
        destination_airport, destination_country, destination_transfer = destination_gateway
        hub = "ZRH" if destination_airport in {"CDG", "DEL", "BOM"} else "DXB"
        base_price = (
            Decimal("85000.00")
            if origin_country != destination_country
            else Decimal("9500.00")
        )
        for index in range(count):
            stops = min(index, 2)
            hubs = [hub, "IST"][:stops]
            outbound_route = [origin_airport, *hubs, destination_airport]
            return_route = [destination_airport, *reversed(hubs), origin_airport]
            # Total flight time must not decrease as stops increase;
            # each additional hop adds flying time plus layover minutes.
            outbound_total_minutes = 510 + 60 * stops
            return_total_minutes = 480 + 60 * stops
            transfer_notes = [
                note for note in (origin_transfer, destination_transfer) if note
            ]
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
                    price_inr=base_price + (Decimal("5000.00") * index),
                    ground_transfer_note=" ".join(transfer_notes) or None,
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
