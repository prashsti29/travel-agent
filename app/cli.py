"""Command-line entry point for the travel planning prototype."""

from datetime import date

import typer
from rich.console import Console
from rich.table import Table

from src.graph.travel_graph import run_sample_trip
from src.models.trip import Traveler, TripRequest

app = typer.Typer(add_completion=False)
console = Console()


@app.callback()
def main() -> None:
    """Group travel planning CLI commands."""


def create_goa_sample() -> TripRequest:
    return TripRequest.model_validate(
        {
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
    result = run_sample_trip(trip_request, approved=approved)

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


if __name__ == "__main__":
    app()
