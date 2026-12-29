from datetime import date
from decimal import Decimal

from src.models.trip import FlightOption, FlightRoute


_CITY_AIRPORTS = {
    "Mumbai": "BOM",
    "Goa": "GOI",
    "Delhi": "DEL",
    "Roorkee": "DEL",
    "Jaipur": "JAI",
    "Paris": "CDG",
    "Bali": "DPS",
    "bali": "DPS",
    "Jaipur": "JAI",
}


def make_flight_option(
    origin: str = "Mumbai",
    destination: str = "Goa",
    *,
    outbound_stops: int = 0,
    return_stops: int = 0,
    price_inr: Decimal = Decimal("9500.00"),
    departure_date: date = date(2027, 1, 10),
    return_date: date = date(2027, 1, 13),
) -> FlightOption:
    origin_airport = _CITY_AIRPORTS[origin]
    destination_airport = _CITY_AIRPORTS[destination]
    return FlightOption(
        origin=origin,
        destination=destination,
        outbound=FlightRoute(
            airports=[origin_airport, *["ZRH", "IST"][:outbound_stops], destination_airport],
            duration_minutes=360 + (150 * outbound_stops),
        ),
        returning=FlightRoute(
            airports=[destination_airport, *reversed(["ZRH", "IST"][:return_stops]), origin_airport],
            duration_minutes=360 + (150 * return_stops),
        ),
        price_inr=price_inr,
    )
