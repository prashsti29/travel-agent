from typer.testing import CliRunner

import app.cli as cli_module
from app.cli import app, create_goa_sample
from src.llm import MockLLMProvider
from src.models.trip import TripRequest


runner = CliRunner()


def test_create_goa_sample():
    trip_request = create_goa_sample()

    assert isinstance(trip_request, TripRequest)
    assert trip_request.destination == "Goa"
    assert len(trip_request.travelers) == 1
    assert trip_request.total_budget_inr == 40000


def test_plan_command_accepts_blank_optional_answers(monkeypatch):
    monkeypatch.setattr(cli_module, "groq_llm_provider", MockLLMProvider)

    result = runner.invoke(
        app,
        ["plan", "--destination", "Jaipur", "--traveler-count", "5"],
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
    assert "Group size: 5" in result.output
    assert "Named traveler profiles" not in result.output
    assert "Mock booking confirmed: no" in result.output
