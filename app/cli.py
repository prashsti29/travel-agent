"""Command-line entry point for the travel planning prototype."""

from datetime import date
from decimal import Decimal

import typer
from rich.console import Console
from rich.table import Table

from src.agents.intake import IntakeDraft, TravelerDraft, ask_missing_fields
from src.graph.travel_graph import run_sample_trip
from src.llm import GroqLLMProvider
from src.models.trip import Traveler, TripRequest

app = typer.Typer(add_completion=False)
console = Console()


def groq_llm_provider() -> GroqLLMProvider:
    return GroqLLMProvider()


@app.callback()
def main() -> None:
    """Group travel planning CLI commands."""


def create_goa_sample() -> TripRequest:
    return TripRequest.model_validate(
        {
            "origin": "Mumbai",
            "destination": "Goa",
            "start_date": date(2027, 1, 10),
            "end_date": date(2027, 1, 13),
            "travelers": [
                Traveler(
                    name="Asha",
                    budget_inr="30000.00",
                    interests=["beaches", "food"],
                    dietary_needs=["vegetarian"],
                    pace="relaxed",
                )
            ],
            "total_budget_inr": "40000.00",
        }
    )


@app.command()
def sample(
    approved: bool = typer.Option(
        False,
        "--approved",
        help="Simulate explicit human approval before mock booking.",
    ),
) -> None:
    """Run one complete sample trip through the mock LangGraph workflow."""
    trip_request = create_goa_sample()
    result = run_sample_trip(
        trip_request,
        "normal",
        approved=approved,
        llm_provider=groq_llm_provider(),
    )

    console.print("[bold]Travel Planning Sample[/bold]")
    console.print(f"Destination: {trip_request.destination}")
    console.print(f"Dates: {trip_request.start_date} to {trip_request.end_date}")

    budget = result["budget"]
    budget_table = Table(title="Budget")
    budget_table.add_column("Item")
    budget_table.add_column("Amount (INR)")
    budget_table.add_row("Estimated cost", str(budget.total_estimated_inr))
    budget_table.add_row("Total budget", str(budget.total_budget_inr))
    budget_table.add_row("Remaining", str(budget.remaining_inr))
    console.print(budget_table)

    itinerary = result["itinerary"]
    console.print(f"Flight: {itinerary.flight.origin} -> {itinerary.flight.destination}")
    console.print(f"Stay: {itinerary.stay.name}")
    console.print(f"Planning note: {result['planning_note']}")
    console.print(f"Critic note: {result['critic_note']}")
    console.print(f"Approved: {'yes' if result['approved'] else 'no'}")
    console.print(
        f"Mock booking confirmed: {'yes' if result['booking_confirmed'] else 'no'}"
    )


@app.command()
def plan(
    origin: str | None = typer.Option(None, "--origin"),
    destination: str | None = typer.Option(None, "--destination"),
    start_date: date | None = typer.Option(None, "--start-date"),
    end_date: date | None = typer.Option(None, "--end-date"),
    traveler_count: int | None = typer.Option(None, "--traveler-count", min=1, max=6),
    traveler_name: str | None = typer.Option(None, "--traveler-name"),
    traveler_budget: Decimal | None = typer.Option(None, "--traveler-budget"),
    total_budget: Decimal | None = typer.Option(None, "--total-budget"),
) -> None:
    """Collect missing trip details one prompt at a time, then run a mock trip."""
    travelers: list[TravelerDraft] = []
    if traveler_name or traveler_budget is not None:
        travelers.append(
            TravelerDraft(
                name=traveler_name,
                budget_inr=traveler_budget,
            )
        )

    draft = IntakeDraft(
        origin=origin,
        destination=destination,
        start_date=start_date,
        end_date=end_date,
        total_budget_inr=total_budget,
        group_size=traveler_count,
        travelers=travelers,
    )

    session = ask_missing_fields(
        draft,
        lambda prompt: typer.prompt(prompt, default="", show_default=False),
    )
    trip_request = session.validate()
    result = run_sample_trip(trip_request, "normal", llm_provider=groq_llm_provider())

    console.print("[bold]Mock Trip Plan[/bold]")
    console.print(f"Destination: {trip_request.destination}")
    console.print(f"Origin: {trip_request.origin}")
    console.print(f"Dates: {trip_request.start_date} to {trip_request.end_date}")
    console.print(f"Group size: {trip_request.group_size}")
    console.print(f"Planning approach: {result['planning_note']}")
    console.print(f"Interests: {', '.join(trip_request.interests) or 'not specified'}")
    console.print(f"Dietary needs: {', '.join(trip_request.dietary_needs) or 'none specified'}")
    console.print(f"Mobility needs: {', '.join(trip_request.mobility_needs) or 'none specified'}")
    console.print(f"Preferred pace: {trip_request.pace.value}")
    console.print(f"Dealbreakers: {', '.join(trip_request.dealbreakers) or 'none specified'}")
    if trip_request.travelers:
        console.print(f"Named traveler profiles: {', '.join(traveler.name for traveler in trip_request.travelers)}")
    if result["flight_options"]:
        console.print(
            f"Flight option: {result['flight_options'][0].origin} -> "
            f"{result['flight_options'][0].destination}"
        )
    if result["stay_options"]:
        console.print(f"Stay option: {result['stay_options'][0].name}")
    console.print(
        "Activity options (not scheduled yet): "
        + ", ".join(activity.name for activity in result["activities"])
    )
    console.print(
        "Dining options: "
        + ", ".join(option.name for option in result["dining_options"])
    )
    for tool_name, status in result["search_status"].items():
        console.print(
            f"{tool_name.title()} search: {status.status} "
            f"({status.returned_options}/{status.minimum_options} options, "
            f"{status.attempts} attempt(s))"
        )
    budget = result["budget"]
    console.print(
        f"Estimated cost: INR {budget.total_estimated_inr} / "
        f"INR {budget.total_budget_inr} (remaining INR {budget.remaining_inr})"
    )
    console.print(f"Mock booking confirmed: {'yes' if result['booking_confirmed'] else 'no'}")


if __name__ == "__main__":
    app()
