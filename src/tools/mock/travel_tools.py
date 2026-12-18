from decimal import Decimal

from src.models.trip import Activity, DiningOption, FlightOption, StayOption


class MockFlightTool:
    def search(self, origin: str, destination: str) -> list[FlightOption]:
        return [
            FlightOption(
                origin=origin,
                destination=destination,
                departure="2027-01-10T08:00:00",
                arrival="2027-01-10T10:15:00",
                price_inr=Decimal("9500.00"),
                duration_minutes=135,
                layovers=0,
            )
        ]


class MockStayTool:
    def search(
        self,
        destination: str,
        budget_inr: float,
        group_size: int,
    ) -> list[StayOption]:
        del budget_inr
        del group_size
        return [
            StayOption(
                name=f"Mock Hotel {destination}",
                area="City Center",
                check_in="2027-01-10T14:00:00",
                check_out="2027-01-13T11:00:00",
                price_per_night_inr=Decimal("4200.00"),
                rating=4.2,
            )
        ]


class MockActivityTool:
    def search(self, destination: str) -> list[Activity]:
        del destination
        return [
            Activity(
                name="Old Quarter Walk",
                area="City Center",
                category="culture",
                duration_minutes=120,
                cost_inr=Decimal("600.00"),
                opening_hours="09:00-18:00",
            ),
            Activity(
                name="Sunset Viewpoint",
                area="Coastal Road",
                category="sightseeing",
                duration_minutes=90,
                cost_inr=Decimal("300.00"),
                opening_hours="16:00-19:30",
            ),
        ]


class MockDiningTool:
    def search(self, destination: str, party_size: int) -> list[DiningOption]:
        del destination
        del party_size
        return [
            DiningOption(
                name="The Local Table",
                area="City Center",
                cuisine=["regional", "vegetarian"],
                suitable_diets=["vegetarian"],
                estimated_price_per_person_inr=Decimal("850.00"),
            )
        ]
