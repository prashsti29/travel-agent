from datetime import date
from decimal import Decimal

from src.models.trip import Activity, DiningOption, FlightOption, StayOption


class MockFlightTool:
    def search(
        self,
        origin: str,
        destination: str,
        start_date: date,
        end_date: date,
        broadening_level: int = 0,
    ) -> list[FlightOption]:
        del end_date
        count = broadening_level + 1
        return [
            FlightOption(
                origin=origin,
                destination=destination,
                departure=f"{start_date}T{8 + index:02}:00:00",
                arrival=f"{start_date}T{10 + index:02}:15:00",
                price_inr=Decimal("9500.00") + (Decimal("500.00") * index),
                duration_minutes=135 + (30 * index),
                layovers=0 if index == 0 else index,
            )
            for index in range(count)
        ]


class MockStayTool:
    def search(
        self,
        destination: str,
        budget_inr: float,
        group_size: int,
        start_date: date,
        end_date: date,
        broadening_level: int = 0,
    ) -> list[StayOption]:
        del budget_inr
        del group_size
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
    def search(self, destination: str, broadening_level: int = 0) -> list[Activity]:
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
    def search(
        self,
        destination: str,
        party_size: int | None = None,
        broadening_level: int = 0,
    ) -> list[DiningOption]:
        del destination
        del party_size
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
