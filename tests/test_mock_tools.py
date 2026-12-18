from decimal import Decimal

from src.tools.mock import (
    MockActivityTool,
    MockDiningTool,
    MockFlightTool,
    MockStayTool,
)


def test_mock_flight_tool():
    options = MockFlightTool().search("Mumbai", "Goa")

    assert len(options) == 1
    assert options[0].destination == "Goa"
    assert options[0].layovers == 0


def test_mock_stay_tool():
    options = MockStayTool().search("Goa", 40000, group_size=5)

    assert len(options) == 1
    assert options[0].rating == 4.2


def test_mock_activity_tool():
    options = MockActivityTool().search("Goa")

    assert len(options) == 2
    assert all(activity.cost_inr >= Decimal("0") for activity in options)


def test_mock_dining_tool():
    options = MockDiningTool().search("Goa", party_size=5)

    assert len(options) == 1
    assert "vegetarian" in options[0].suitable_diets
