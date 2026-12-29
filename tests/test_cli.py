from typer.testing import CliRunner
from decimal import Decimal

import app.cli as cli_module
from app.cli import app, create_goa_sample
from src.models.trip import BudgetReport, TripRequest


runner = CliRunner()


def test_create_goa_sample():
    trip_request = create_goa_sample()

    assert isinstance(trip_request, TripRequest)
    assert trip_request.destination == "Goa"
    assert len(trip_request.travelers) == 1
    assert trip_request.total_budget_inr == 40000


def test_plan_command_accepts_blank_optional_answers(monkeypatch):
    monkeypatch.setattr(cli_module, "groq_llm_provider", lambda: None)

    result = runner.invoke(
        app,
        ["plan", "--destination", "Jaipur"],
        input=(
            "Mumbai\n"
            "2027-02-10\n"
            "2027-02-13\n"
            "35000\n"
            "1, 5\n"
            "0\n"
            "0\n"
            "2\n"
            "0\n"
            "\n"
        ),
    )

    assert result.exit_code == 0, result.output
    assert "Mock Trip Plan" in result.output
    assert "Destination: Jaipur" in result.output
    assert "Flight options" in result.output
    assert "Mumbai" in result.output and "Jaipur" in result.output
    assert "Outbound" in result.output
    assert "Return" in result.output
    assert "→" in result.output
    assert "in flight" not in result.output
    assert "ORG" in result.output and "DST" in result.output
    assert "round trip INR" in result.output
    assert "Food (3 meals/day estimate)" in result.output
    assert "Miscellaneous contingency (5%)" in result.output
    assert "Flights search:" not in result.output
    assert "Stays search:" not in result.output
    assert "Planning approach:" not in result.output
    assert "Named traveler profiles" not in result.output
    assert "Mock booking confirmed: no" in result.output


def test_plan_command_explains_when_flights_are_missing(monkeypatch):
    monkeypatch.setattr(cli_module, "groq_llm_provider", lambda: None)
    monkeypatch.setattr(
        cli_module,
        "run_sample_trip",
        lambda *args, **kwargs: {
            "flight_options": [],
            "stay_options": [],
            "activities": [],
            "dining_options": [],
            "budget": BudgetReport(
                flights_inr=Decimal("0.00"),
                total_estimated_inr=Decimal("0.00"),
                total_budget_inr=Decimal("35000.00"),
                remaining_inr=Decimal("35000.00"),
            ),
            "booking_confirmed": False,
            "search_status": {},
        },
    )

    result = runner.invoke(
        app,
        ["plan", "--destination", "Jaipur"],
        input=(
            "Mumbai\n2027-02-10\n2027-02-13\n35000\n1, 5\n"
            "0\n0\n2\n0\n\n"
        ),
    )

    assert result.exit_code == 0, result.output
    assert "Flight options (fictional estimates)" in result.output
    assert "No flight options were returned." in result.output
