from datetime import date
from decimal import Decimal

from src.tools.mock import (
    MockActivityTool,
    MockDiningTool,
    MockFlightTool,
    MockStayTool,
)


def test_mock_flight_tool():
    options = MockFlightTool().search(
        "Mumbai",
        "Goa",
        date(2027, 1, 10),
        date(2027, 1, 13),
        broadening_level=2,
    )

    assert len(options) == 3
    assert options[0].destination == "Goa"
    assert options[0].layovers == 0


def test_mock_stay_tool():
    options = MockStayTool().search(
        "Goa",
        40000,
        group_size=5,
        start_date=date(2027, 1, 10),
        end_date=date(2027, 1, 13),
        broadening_level=2,
    )

    assert len(options) == 3
    assert options[0].rating == 4.2
    assert options[0].check_in == "2027-01-10T14:00:00"
    assert options[0].check_out == "2027-01-13T11:00:00"


def test_mock_activity_tool():
    options = MockActivityTool().search("Goa", broadening_level=2)

    assert len(options) == 5
    assert all(activity.cost_inr >= Decimal("0") for activity in options)


def test_mock_dining_tool():
    options = MockDiningTool().search("Goa", party_size=5, broadening_level=2)

    assert len(options) == 5
    assert "vegetarian" in options[0].suitable_diets
