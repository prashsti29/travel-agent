from datetime import date
from decimal import Decimal

import pytest

from src.tools.mock import (
    MockActivityTool,
    MockDiningTool,
    MockFlightTool,
    MockStayTool,
)


def test_mock_flight_tool():
    options = MockFlightTool(mode="normal").search(
        "Mumbai",
        "Goa",
        date(2027, 1, 10),
        date(2027, 1, 13),
        broadening_level=2,
    )

    assert len(options) == 3
    assert options[0].destination == "Goa"
    assert options[0].layovers == 0
    assert options[0].outbound.airports[0] == "BOM"
    assert options[0].outbound.airports[-1] == "GOI"
    assert options[0].returning.airports[0] == "GOI"
    assert options[0].returning.airports[-1] == "BOM"
    assert options[1].outbound_stops == 1
    assert options[2].outbound_stops == 2
    assert options[2].outbound_duration_minutes > options[0].outbound_duration_minutes


def test_mock_flight_tool_uses_real_city_gateway_for_roorkee():
    options = MockFlightTool(mode="normal").search(
        "Roorkee",
        "Paris",
        date(2027, 8, 25),
        date(2027, 9, 3),
    )

    assert options[0].outbound.airports[0] == "DEL"
    assert options[0].outbound.airports[-1] == "CDG"
    assert options[0].returning.airports[0] == "CDG"
    assert options[0].returning.airports[-1] == "DEL"
    assert "Roorkee has no commercial airport" in options[0].ground_transfer_note


def test_mock_stay_tool():
    options = MockStayTool(mode="normal").search(
        "Goa",
        40000,
        start_date=date(2027, 1, 10),
        end_date=date(2027, 1, 13),
        broadening_level=2,
    )

    assert len(options) == 3
    assert options[0].rating == 4.2
    assert options[0].check_in == "2027-01-10T14:00:00"
    assert options[0].check_out == "2027-01-13T11:00:00"


def test_mock_activity_tool():
    options = MockActivityTool(mode="normal").search("Goa", broadening_level=2)

    assert len(options) == 5
    assert all(activity.cost_inr >= Decimal("0") for activity in options)


def test_mock_dining_tool():
    options = MockDiningTool(mode="normal").search("Goa", broadening_level=2)

    assert len(options) == 5
    assert "vegetarian" in options[0].suitable_diets


@pytest.mark.parametrize("mode", ["timeout", "malformed"])
def test_mock_flight_tool_fault_modes(mode):
    tool = MockFlightTool(mode=mode)

    with pytest.raises((TimeoutError, ValueError)):
        tool.search(
            "Mumbai",
            "Goa",
            date(2027, 1, 10),
            date(2027, 1, 13),
        )


def test_mock_flight_tool_empty_mode():
    assert MockFlightTool(mode="empty").search(
        "Mumbai",
        "Goa",
        date(2027, 1, 10),
        date(2027, 1, 13),
    ) == []
