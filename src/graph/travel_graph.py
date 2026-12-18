from datetime import timedelta
from decimal import Decimal
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from src.llm import LLMProvider, MockLLMProvider
from src.models.trip import (
    Activity,
    BudgetReport,
    CriticIssue,
    DayPlan,
    DiningOption,
    FlightOption,
    Itinerary,
    StayOption,
    TripRequest,
)
from src.tools.mock import (
    MockActivityTool,
    MockDiningTool,
    MockFlightTool,
    MockStayTool,
)


class TravelGraphState(TypedDict, total=False):
    trip_request: TripRequest
    flight_options: list[FlightOption]
    stay_options: list[StayOption]
    activities: list[Activity]
    dining_options: list[DiningOption]
    specialist_results_ready: bool
    budget: BudgetReport
    issues: list[CriticIssue]
    planning_note: str
    critic_note: str
    itinerary: Itinerary
    approved: bool
    booking_confirmed: bool


def build_travel_graph(llm_provider: LLMProvider | None = None):
    flight_tool = MockFlightTool()
    stay_tool = MockStayTool()
    activity_tool = MockActivityTool()
    dining_tool = MockDiningTool()
    llm = llm_provider or MockLLMProvider()

    graph = StateGraph(TravelGraphState)

    def intake(state: TravelGraphState) -> TravelGraphState:
        prompt = f"Intake: validate {state['trip_request'].destination} trip request"
        return {
            "trip_request": state["trip_request"],
            "planning_note": llm.generate(prompt),
        }

    def planner(state: TravelGraphState) -> TravelGraphState:
        trip = state["trip_request"]
        if trip.group_size == 1:
            approach = "solo planning strategy: closely match stated interests and minimize deviations"
        else:
            approach = "group planning strategy: balance interests, offer variety, and keep events flexible"
        prompt = (
            f"Supervisor plan: {approach}; run parallel searches for {trip.destination} "
            f"for a group of {trip.group_size}. Interests: {trip.interests}. "
            f"Dietary needs: {trip.dietary_needs}. Mobility needs: {trip.mobility_needs}. "
            f"Pace: {trip.pace.value}. Dealbreakers: {trip.dealbreakers}."
        )
        return {"planning_note": llm.generate(prompt)}

    def find_flights(state: TravelGraphState) -> TravelGraphState:
        trip = state["trip_request"]
        origin = "Mumbai"
        options = flight_tool.search(origin, trip.destination)
        return {"flight_options": options}

    def find_stays(state: TravelGraphState) -> TravelGraphState:
        trip = state["trip_request"]
        options = stay_tool.search(
            trip.destination,
            float(trip.total_budget_inr),
            trip.group_size,
        )
        return {"stay_options": options}

    def find_activities(state: TravelGraphState) -> TravelGraphState:
        trip = state["trip_request"]
        options = activity_tool.search(trip.destination)
        return {"activities": options}

    def find_dining(state: TravelGraphState) -> TravelGraphState:
        trip = state["trip_request"]
        options = dining_tool.search(trip.destination, trip.group_size)
        return {"dining_options": options}

    def merge_specialists(state: TravelGraphState) -> TravelGraphState:
        required_results = (
            state.get("flight_options"),
            state.get("stay_options"),
            state.get("activities"),
            state.get("dining_options"),
        )
        if any(result is None or len(result) == 0 for result in required_results):
            raise RuntimeError("One or more specialist branches did not return results")
        return {"specialist_results_ready": True}

    def calculate_budget(state: TravelGraphState) -> TravelGraphState:
        trip = state["trip_request"]
        flight = state["flight_options"][0]
        stay = state["stay_options"][0]
        night_count = max((trip.end_date - trip.start_date).days, 1)
        activity_cost = sum(
            (activity.cost_inr for activity in state["activities"]),
            Decimal("0"),
        )
        estimated = (
            flight.price_inr
            + (stay.price_per_night_inr * night_count)
            + activity_cost
        )

        report = BudgetReport(
            total_estimated_inr=estimated,
            total_budget_inr=trip.total_budget_inr,
            remaining_inr=trip.total_budget_inr - estimated,
            per_person_remaining_inr={},
        )
        return {"budget": report}

    def critic(state: TravelGraphState) -> TravelGraphState:
        issues: list[CriticIssue] = []
        if state["budget"].remaining_inr < 0:
            issues.append(
                CriticIssue(
                    category="budget",
                    description="Estimated trip cost exceeds the total budget.",
                    severity="error",
                )
            )

        prompt = "Critic: review the feasibility, budget, and itinerary constraints"
        return {
            "issues": issues,
            "critic_note": llm.generate(prompt),
        }

    def schedule(state: TravelGraphState) -> TravelGraphState:
        trip = state["trip_request"]
        days: list[DayPlan] = []
        activities = state["activities"]
        dining = state["dining_options"]

        for day_index in range((trip.end_date - trip.start_date).days + 1):
            day = trip.start_date + timedelta(days=day_index)
            days.append(DayPlan(date=day, activities=[], dining=dining))

        itinerary = Itinerary(
            trip=trip,
            flight=state["flight_options"][0],
            stay=state["stay_options"][0],
            days=days,
        )
        del activities
        return {"itinerary": itinerary}

    def approval(state: TravelGraphState) -> TravelGraphState:
        return {"approved": state.get("approved", False)}

    def booking(state: TravelGraphState) -> TravelGraphState:
        if not state["approved"]:
            return {"booking_confirmed": False}
        return {"booking_confirmed": True}

    graph.add_node("intake", intake)
    graph.add_node("planner", planner)
    graph.add_node("find_flights", find_flights)
    graph.add_node("find_stays", find_stays)
    graph.add_node("find_activities", find_activities)
    graph.add_node("find_dining", find_dining)
    graph.add_node("merge_specialists", merge_specialists)
    graph.add_node("budget", calculate_budget)
    graph.add_node("critic", critic)
    graph.add_node("schedule", schedule)
    graph.add_node("approval", approval)
    graph.add_node("booking", booking)

    graph.add_edge(START, "intake")
    graph.add_edge("intake", "planner")
    graph.add_edge("planner", "find_flights")
    graph.add_edge("planner", "find_stays")
    graph.add_edge("planner", "find_activities")
    graph.add_edge("planner", "find_dining")
    graph.add_edge("find_flights", "merge_specialists")
    graph.add_edge("find_stays", "merge_specialists")
    graph.add_edge("find_activities", "merge_specialists")
    graph.add_edge("find_dining", "merge_specialists")
    graph.add_edge("merge_specialists", "budget")
    graph.add_edge("budget", "critic")
    graph.add_edge("critic", "schedule")
    graph.add_edge("schedule", "approval")
    graph.add_edge("approval", "booking")
    graph.add_edge("booking", END)

    return graph.compile()


def run_sample_trip(
    trip_request: TripRequest,
    approved: bool = False,
    llm_provider: LLMProvider | None = None,
) -> dict:
    graph = build_travel_graph(llm_provider)
    return graph.invoke({"trip_request": trip_request, "approved": approved})
