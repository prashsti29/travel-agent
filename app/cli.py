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
    """Individual travel planning CLI commands."""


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
    """Run a sample trip with Groq-generated simulated search options."""
    trip_request = create_goa_sample()
    result = run_sample_trip(
        trip_request,
        "normal",
        specialist_llm_provider=groq_llm_provider(),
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
    traveler_name: str | None = typer.Option(None, "--traveler-name"),
    traveler_budget: Decimal | None = typer.Option(None, "--traveler-budget"),
    total_budget: Decimal | None = typer.Option(None, "--total-budget"),
) -> None:
    """Collect missing trip details, then run the simulated specialist searches."""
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
        travelers=travelers,
    )

    session = ask_missing_fields(
        draft,
        lambda prompt: typer.prompt(prompt, default="", show_default=False),
    )
    trip_request = session.validate()
    result = run_sample_trip(
        trip_request,
        "normal",
        specialist_llm_provider=groq_llm_provider(),
    )

    console.print("[bold]Mock Trip Plan[/bold]")
    console.print(f"Destination: {trip_request.destination}")
    console.print(f"Origin: {trip_request.origin}")
    console.print(f"Dates: {trip_request.start_date} to {trip_request.end_date}")
    if result["flight_options"]:
        flight_table = Table(title="Flight options (fictional estimates)")
        flight_table.add_column("#")
        flight_table.add_column("Route")
        flight_table.add_column("Depart")
        flight_table.add_column("Arrive")
        flight_table.add_column("Duration")
        flight_table.add_column("Stops")
        flight_table.add_column("Price (INR)", justify="right")
        for index, option in enumerate(result["flight_options"], start=1):
            flight_table.add_row(
                str(index),
                f"{option.origin} → {option.destination}",
                option.departure.replace("T", " "),
                option.arrival.replace("T", " "),
                f"{option.duration_minutes} min",
                str(option.layovers),
                f"{option.price_inr:,.2f}",
            )
        console.print(flight_table)
    if result["stay_options"]:
        stay_table = Table(title="Stay options (fictional estimates)")
        stay_table.add_column("#")
        stay_table.add_column("Property")
        stay_table.add_column("Area")
        stay_table.add_column("Per night (INR)", justify="right")
        stay_table.add_column("Stay total (INR)", justify="right")
        nights = max((trip_request.end_date - trip_request.start_date).days, 1)
        for index, option in enumerate(result["stay_options"], start=1):
            stay_table.add_row(
                str(index),
                option.name,
                option.area,
                f"{option.price_per_night_inr:,.2f}",
                f"{option.price_per_night_inr * nights:,.2f}",
            )
        console.print(stay_table)
    console.print(
        "Activity options (not scheduled yet): "
        + ", ".join(activity.name for activity in result["activities"])
    )
    console.print(
        "Dining options: "
        + ", ".join(option.name for option in result["dining_options"])
    )
    budget = result["budget"]
    console.print(
        f"Estimated trip cost: INR {budget.total_estimated_inr:,.2f} / "
        f"INR {budget.total_budget_inr:,.2f} "
        f"(remaining INR {budget.remaining_inr:,.2f})"
    )
    console.print(f"Mock booking confirmed: {'yes' if result['booking_confirmed'] else 'no'}")


if __name__ == "__main__":
    app()
