from decimal import Decimal

from src.models.trip import FlightOption, FlightRoute


def make_flight_option(
    origin: str = "Mumbai",
    destination: str = "Goa",
    *,
    origin_airport: str = "ORG",
    destination_airport: str = "DST",
    outbound_stops: int = 0,
    return_stops: int = 0,
    price_inr: Decimal = Decimal("9500.00"),
) -> FlightOption:
    return FlightOption(
        origin=origin,
        destination=destination,
        outbound=FlightRoute(
            airports=[origin_airport, *["HUB", "CON"][:outbound_stops], destination_airport],
            duration_minutes=360 + (150 * outbound_stops),
        ),
        returning=FlightRoute(
            airports=[destination_airport, *reversed(["HUB", "CON"][:return_stops]), origin_airport],
            duration_minutes=360 + (150 * return_stops),
        ),
        price_inr=price_inr,
    )
