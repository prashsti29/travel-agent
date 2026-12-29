from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from operator import add, or_
from time import perf_counter
from typing import Annotated, Callable, Literal, TypeVar, TypedDict

from langgraph.graph import END, START, StateGraph

from src.llm import LLMHarness, LLMProvider, MockLLMProvider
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
from src.tools.llm import (
    LLMActivityTool,
    LLMDiningTool,
    LLMFlightTool,
    LLMStayTool,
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


@dataclass(frozen=True)
class SearchBroadeningPlan:
    tool_name: str
    state_key: str
    minimum_options: int
    broadening_steps: tuple[str, ...]


FLIGHT_SEARCH_PLAN = SearchBroadeningPlan(
    tool_name="flights",
    state_key="flight_options",
    minimum_options=3,
    broadening_steps=(
        "include additional flight itinerary combinations",
        "include itineraries with layovers",
    ),
)

STAY_SEARCH_PLAN = SearchBroadeningPlan(
    tool_name="stays",
    state_key="stay_options",
    minimum_options=3,
    broadening_steps=(
        "expand accommodation search to nearby areas",
        "include lower-rated accommodation options",
    ),
)

ACTIVITY_SEARCH_PLAN = SearchBroadeningPlan(
    tool_name="activities",
    state_key="activities",
    minimum_options=5,
    broadening_steps=(
        "expand beyond the closest interest categories",
        "expand activity search to nearby areas",
    ),
)

DINING_SEARCH_PLAN = SearchBroadeningPlan(
    tool_name="dining",
    state_key="dining_options",
    minimum_options=5,
    broadening_steps=(
        "expand beyond the closest cuisine matches",
        "expand dining search to nearby areas",
    ),
)


def _search_with_broadening(
    search: Callable[[int], list[T]],
    plan: SearchBroadeningPlan,
    *,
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

        if len(options) >= plan.minimum_options:
            break

    status = "success" if len(options) >= plan.minimum_options else "insufficient"
    if error is not None and not options:
        status = "failed"

    search_status = SearchStatus(
        status=status,
        attempts=attempts,
        minimum_options=plan.minimum_options,
        returned_options=len(options),
        broadened_with=list(plan.broadening_steps[: max(attempts - 1, 0)]),
        error=error,
    )

    if trace_output is not None:
        trace_output.append(
            ToolTrace(
                tool_name=plan.tool_name,
                attempts=attempts,
                returned_options=len(options),
                duration_ms=(perf_counter() - started) * 1000,
                status=status,
                error=error,
            )
        )

    return options, search_status


def build_travel_graph(
    mock_fault_mode: MockFaultMode,
    llm_provider: LLMProvider | None = None,
    specialist_llm_provider: LLMProvider | None = None,
):
    llm = llm_provider or MockLLMProvider()
    if specialist_llm_provider is not None and mock_fault_mode == "normal":
        specialist_harness = LLMHarness(specialist_llm_provider)
        flight_tool = LLMFlightTool(specialist_harness)
        stay_tool = LLMStayTool(specialist_harness)
        activity_tool = LLMActivityTool(specialist_harness)
        dining_tool = LLMDiningTool(specialist_harness)
    else:
        flight_tool = MockFlightTool(mock_fault_mode)
        stay_tool = MockStayTool(mock_fault_mode)
        activity_tool = MockActivityTool(mock_fault_mode)
        dining_tool = MockDiningTool(mock_fault_mode)

    graph = StateGraph(TravelGraphState)

    def intake(state: TravelGraphState) -> TravelGraphState:
        prompt = f"Intake: validate {state['trip_request'].destination} trip request"
        return {
            "trip_request": state["trip_request"],
            "planning_note": llm.generate(prompt),
        }

    def planner(state: TravelGraphState) -> TravelGraphState:
        trip = state["trip_request"]
        approach = "individual travel plan: closely match the traveler's stated interests and constraints"
        prompt = (
            f"Supervisor plan: {approach}; run parallel searches for {trip.destination} "
            f"for one traveler. Interests: {trip.interests}. "
            f"Dietary needs: {trip.dietary_needs}. Mobility needs: {trip.mobility_needs}. "
            f"Pace: {trip.pace.value}. Dealbreakers: {trip.dealbreakers}."
        )
        return {"planning_note": llm.generate(prompt)}

    def execute_specialist_search(
        plan: SearchBroadeningPlan,
        search: Callable[[int], list[T]],
        rank: Callable[[list[T], TripRequest], list[T]],
        trip: TripRequest,
    ) -> dict:
        traces: list[ToolTrace] = []
        options, status = _search_with_broadening(
            search,
            plan,
            trace_output=traces,
        )
        ranked_options = rank(options, trip)
        return {
            plan.state_key: ranked_options,
            "search_status": {plan.tool_name: status},
            "tool_traces": traces,
        }

    def find_flights(state: TravelGraphState) -> TravelGraphState:
        trip = state["trip_request"]

        def search_flights(level: int) -> list[FlightOption]:
            if isinstance(flight_tool, LLMFlightTool):
                return flight_tool.search(
                    trip.origin,
                    trip.destination,
                    trip.start_date,
                    trip.end_date,
                    level,
                    minimum_options=FLIGHT_SEARCH_PLAN.minimum_options,
                    trip_budget_inr=float(trip.total_budget_inr),
                )

            return flight_tool.search(
                trip.origin,
                trip.destination,
                trip.start_date,
                trip.end_date,
                level,
            )

        return execute_specialist_search(
            FLIGHT_SEARCH_PLAN,
            search_flights,
            rank_flights,
            trip,
        )

    def find_stays(state: TravelGraphState) -> TravelGraphState:
        trip = state["trip_request"]
        return execute_specialist_search(
            STAY_SEARCH_PLAN,
            lambda level: stay_tool.search(
                trip.destination,
                float(trip.total_budget_inr),
                trip.start_date,
                trip.end_date,
                level,
                **(
                    {"minimum_options": STAY_SEARCH_PLAN.minimum_options}
                    if isinstance(stay_tool, LLMStayTool)
                    else {}
                ),
            ),
            rank_stays,
            trip,
        )

    def find_activities(state: TravelGraphState) -> TravelGraphState:
        trip = state["trip_request"]

        def search_activities(level: int) -> list[Activity]:
            if isinstance(activity_tool, LLMActivityTool):
                return activity_tool.search(
                    trip.destination,
                    trip.interests,
                    trip.mobility_needs,
                    level,
                    minimum_options=ACTIVITY_SEARCH_PLAN.minimum_options,
                    trip_budget_inr=float(trip.total_budget_inr),
                    trip_days=max((trip.end_date - trip.start_date).days, 1),
                )
            return activity_tool.search(trip.destination, level)

        return execute_specialist_search(
            ACTIVITY_SEARCH_PLAN,
            search_activities,
            rank_activities,
            trip,
        )

    def find_dining(state: TravelGraphState) -> TravelGraphState:
        trip = state["trip_request"]

        def search_dining(level: int) -> list[DiningOption]:
            if isinstance(dining_tool, LLMDiningTool):
                return dining_tool.search(
                    trip.destination,
                    trip.dietary_needs,
                    trip_budget_inr=float(trip.total_budget_inr),
                    trip_days=max((trip.end_date - trip.start_date).days, 1),
                    broadening_level=level,
                    minimum_options=DINING_SEARCH_PLAN.minimum_options,
                )
            return dining_tool.search(trip.destination, level)

        return execute_specialist_search(
            DINING_SEARCH_PLAN,
            search_dining,
            rank_dining,
            trip,
        )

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
        stay_nights = max((trip.end_date - trip.start_date).days, 1)
        trip_days = max((trip.end_date - trip.start_date).days + 1, 1)
        flight_cost = flights[0].price_inr if flights else Decimal("0.00")
        stay_cost = (
            stays[0].price_per_night_inr * stay_nights if stays else Decimal("0.00")
        )
        activity_cost = sum(
            (activity.cost_inr for activity in state["activities"][:trip_days]),
            Decimal("0.00"),
        )
        dining_options = state.get("dining_options", [])
        average_meal_cost = (
            sum(
                (option.estimated_price_per_person_inr for option in dining_options),
                Decimal("0"),
            )
            / len(dining_options)
            if dining_options
            else Decimal("0")
        )
        food_cost = (
            (average_meal_cost * 3 * trip_days)
            if dining_options
            else trip.total_budget_inr * Decimal("0.20")
        ).quantize(Decimal("0.01"))
        miscellaneous_cost = (trip.total_budget_inr * Decimal("0.05")).quantize(
            Decimal("0.01")
        )
        estimated = (
            flight_cost + stay_cost + activity_cost + food_cost + miscellaneous_cost
        )

        report = BudgetReport(
            flights_inr=flight_cost,
            stay_inr=stay_cost,
            activities_inr=activity_cost,
            food_inr=food_cost,
            miscellaneous_inr=miscellaneous_cost,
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
    mock_fault_mode: MockFaultMode,
    approved: bool = False,
    llm_provider: LLMProvider | None = None,
    specialist_llm_provider: LLMProvider | None = None,
) -> dict:
    graph = build_travel_graph(
        mock_fault_mode,
        llm_provider=llm_provider,
        specialist_llm_provider=specialist_llm_provider,
    )
    return graph.invoke({"trip_request": trip_request, "approved": approved})
