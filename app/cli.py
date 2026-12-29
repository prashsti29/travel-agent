"""Command-line entry point for the travel planning prototype."""

from datetime import date
from decimal import Decimal

import typer
from rich.console import Console
from rich.table import Table

from src.agents.intake import IntakeDraft, TravelerDraft, ask_missing_fields
from src.graph.travel_graph import run_sample_trip
from src.llm import GroqLLMProvider
from src.models.trip import BudgetReport, Traveler, TripRequest

app = typer.Typer(add_completion=False)
console = Console()


def groq_llm_provider() -> GroqLLMProvider:
    return GroqLLMProvider()


def _print_budget_summary(budget: BudgetReport) -> None:
    budget_table = Table(title="Trip budget estimate (INR)")
    budget_table.add_column("Category")
    budget_table.add_column("Estimated amount", justify="right")
    budget_table.add_row("Flights (round trip)", f"{budget.flights_inr:,.2f}")
    budget_table.add_row("Stay", f"{budget.stay_inr:,.2f}")
    budget_table.add_row("Activities", f"{budget.activities_inr:,.2f}")
    budget_table.add_row("Food (3 meals/day estimate)", f"{budget.food_inr:,.2f}")
    budget_table.add_row(
        "Miscellaneous contingency (5%)", f"{budget.miscellaneous_inr:,.2f}"
    )
    budget_table.add_row("Estimated trip cost", f"{budget.total_estimated_inr:,.2f}")
    budget_table.add_row("Total budget", f"{budget.total_budget_inr:,.2f}")
    budget_table.add_row("Remaining", f"{budget.remaining_inr:,.2f}")
    console.print(budget_table)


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
    _print_budget_summary(budget)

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

    provider = groq_llm_provider()
    session = ask_missing_fields(
        draft,
        lambda prompt: typer.prompt(prompt, default="", show_default=False),
        interest_provider=provider,
    )
    trip_request = session.validate()
    result = run_sample_trip(
        trip_request,
        "normal",
        specialist_llm_provider=provider,
    )

    console.print("[bold]Mock Trip Plan[/bold]")
    console.print(f"Destination: {trip_request.destination}")
    console.print(f"Origin: {trip_request.origin}")
    console.print(f"Dates: {trip_request.start_date} to {trip_request.end_date}")
    console.print("[bold]Flight options (fictional estimates)[/bold]")
    if result["flight_options"]:
        for index, option in enumerate(result["flight_options"], start=1):
            console.print(f"\n[bold]Option {index} · round trip INR {option.price_inr:,.2f}[/bold]")
            for label, route, duration in (
                ("Outbound", option.outbound, option.outbound_duration_minutes),
                ("Return", option.returning, option.return_duration_minutes),
            ):
                route_text = " → ".join(route.airports)
                console.print(
                    f"  {label}: {route_text} · {duration // 60}h "
                    f"{duration % 60:02}m · {route.stops} stop(s)"
                )
            if option.ground_transfer_note:
                console.print(f"  Ground transfer: {option.ground_transfer_note}")
    else:
        flight_status = result.get("search_status", {}).get("flights")
        if flight_status is None:
            console.print("No flight options were returned.")
        else:
            detail = f"{flight_status.status} after {flight_status.attempts} attempt(s)"
            if flight_status.error:
                detail += f" ({flight_status.error})"
            console.print(f"No flight options were returned; flight search was {detail}.")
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
    _print_budget_summary(budget)
    if not result["flight_options"]:
        console.print(
            "[yellow]Budget warning:[/yellow] airfare was unavailable and is excluded "
            "from the estimate; remaining budget is before flights."
        )
    console.print(f"Mock booking confirmed: {'yes' if result['booking_confirmed'] else 'no'}")


if __name__ == "__main__":
    app()
