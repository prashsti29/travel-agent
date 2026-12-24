from datetime import timedelta
from decimal import Decimal
from operator import add, or_
from time import perf_counter
from typing import Annotated, Callable, Literal, TypeVar, TypedDict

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
    SearchStatus,
    StayOption,
    ToolTrace,
    TripRequest,
)
from src.planning.ranking import (
    rank_activities,
    rank_dining,
    rank_flights,
    rank_stays,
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
    search_status: Annotated[dict[str, SearchStatus], or_]
    tool_traces: Annotated[list[ToolTrace], add]
    specialist_results_ready: bool
    budget: BudgetReport
    issues: list[CriticIssue]
    planning_note: str
    critic_note: str
    itinerary: Itinerary | None
    approved: bool
    booking_confirmed: bool


T = TypeVar("T")
MAX_SEARCH_ATTEMPTS = 3
MockFaultMode = Literal["normal", "empty", "timeout", "malformed"]


def _search_with_broadening(
    search: Callable[[int], list[T]],
    minimum_options: int,
    broadenings: list[str],
    *,
    tool_name: str | None = None,
    trace_output: list[ToolTrace] | None = None,
) -> tuple[list[T], SearchStatus]:
    options: list[T] = []
    error: str | None = None
    attempts = 0
    started = perf_counter()

    for attempt in range(MAX_SEARCH_ATTEMPTS):
        attempts += 1
        try:
            options = search(attempt)
            error = None
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"

        if len(options) >= minimum_options:
            break

    status = "success" if len(options) >= minimum_options else "insufficient"
    if error is not None and not options:
        status = "failed"

    search_status = SearchStatus(
        status=status,
        attempts=attempts,
        minimum_options=minimum_options,
        returned_options=len(options),
        broadened_with=broadenings[: max(attempts - 1, 0)],
        error=error,
    )

    if tool_name is not None and trace_output is not None:
        trace_output.append(
            ToolTrace(
                tool_name=tool_name,
                attempts=attempts,
                returned_options=len(options),
                duration_ms=(perf_counter() - started) * 1000,
                status=status,
                error=error,
            )
        )

    return options, search_status


def build_travel_graph(
    llm_provider: LLMProvider | None = None,
    mock_fault_mode: MockFaultMode = "normal",
):
    flight_tool = MockFlightTool(mock_fault_mode)
    stay_tool = MockStayTool(mock_fault_mode)
    activity_tool = MockActivityTool(mock_fault_mode)
    dining_tool = MockDiningTool(mock_fault_mode)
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
        traces: list[ToolTrace] = []
        options, status = _search_with_broadening(
            lambda level: flight_tool.search(
                trip.origin,
                trip.destination,
                trip.start_date,
                trip.end_date,
                level,
            ),
            minimum_options=3,
            broadenings=[
                "included additional flight itinerary combinations",
                "included itineraries with layovers",
            ],
            tool_name="flights",
            trace_output=traces,
        )
        options = rank_flights(options, trip)
        return {
            "flight_options": options,
            "search_status": {"flights": status},
            "tool_traces": traces,
        }

    def find_stays(state: TravelGraphState) -> TravelGraphState:
        trip = state["trip_request"]
        traces: list[ToolTrace] = []
        options, status = _search_with_broadening(
            lambda level: stay_tool.search(
                trip.destination,
                float(trip.total_budget_inr),
                trip.group_size,
                trip.start_date,
                trip.end_date,
                level,
            ),
            minimum_options=3,
            broadenings=[
                "expanded accommodation search to nearby areas",
                "included lower-rated accommodation options",
            ],
            tool_name="stays",
            trace_output=traces,
        )
        options = rank_stays(options, trip)
        return {
            "stay_options": options,
            "search_status": {"stays": status},
            "tool_traces": traces,
        }

    def find_activities(state: TravelGraphState) -> TravelGraphState:
        trip = state["trip_request"]
        traces: list[ToolTrace] = []
        options, status = _search_with_broadening(
            lambda level: activity_tool.search(trip.destination, level),
            minimum_options=5,
            broadenings=[
                "expanded beyond the closest interest categories",
                "expanded activity search to nearby areas",
            ],
            tool_name="activities",
            trace_output=traces,
        )
        options = rank_activities(options, trip)
        return {
            "activities": options,
            "search_status": {"activities": status},
            "tool_traces": traces,
        }

    def find_dining(state: TravelGraphState) -> TravelGraphState:
        trip = state["trip_request"]
        traces: list[ToolTrace] = []
        options, status = _search_with_broadening(
            lambda level: dining_tool.search(trip.destination, trip.group_size, level),
            minimum_options=5,
            broadenings=[
                "expanded beyond the closest cuisine matches",
                "expanded dining search to nearby areas",
            ],
            tool_name="dining",
            trace_output=traces,
        )
        options = rank_dining(options, trip)
        return {
            "dining_options": options,
            "search_status": {"dining": status},
            "tool_traces": traces,
        }

    def merge_specialists(state: TravelGraphState) -> TravelGraphState:
        statuses = state.get("search_status", {})
        ready = all(
            statuses.get(tool) is not None and statuses[tool].status == "success"
            for tool in ("flights", "stays", "activities", "dining")
        )
        return {"specialist_results_ready": ready}

    def calculate_budget(state: TravelGraphState) -> TravelGraphState:
        trip = state["trip_request"]
        flights = state.get("flight_options", [])
        stays = state.get("stay_options", [])
        night_count = max((trip.end_date - trip.start_date).days, 1)
        activity_cost = sum(
            (activity.cost_inr for activity in state["activities"]),
            Decimal("0"),
        )
        estimated = (
            (flights[0].price_inr if flights else Decimal("0"))
            + ((stays[0].price_per_night_inr * night_count) if stays else Decimal("0"))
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

        for tool, status in state.get("search_status", {}).items():
            if status.status != "success":
                issues.append(
                    CriticIssue(
                        category="search",
                        description=(
                            f"{tool.title()} search returned {status.returned_options} of "
                            f"{status.minimum_options} requested options after "
                            f"{status.attempts} attempts."
                        ),
                        severity="warning",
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

        flights = state.get("flight_options", [])
        stays = state.get("stay_options", [])
        if not flights or not stays:
            return {"itinerary": None}

        itinerary = Itinerary(
            trip=trip,
            flight=flights[0],
            stay=stays[0],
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
