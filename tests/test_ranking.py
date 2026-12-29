from datetime import date
from decimal import Decimal

from src.models.trip import (
    Activity,
    DiningOption,
    FlightOption,
    Pace,
    StayOption,
    TripRequest,
)
from src.planning.ranking import (
    RankingProfile,
    build_explicit_profile,
    rank_activities,
    rank_dining,
    rank_flights,
    rank_stays,
)
from tests.flight_factory import make_flight_option


def make_trip(**overrides):
    data = {
        "origin": "Mumbai",
        "destination": "Goa",
        "start_date": date(2027, 1, 10),
        "end_date": date(2027, 1, 13),
        "total_budget_inr": "30000.00",
        "interests": ["culture"],
        "dietary_needs": ["vegetarian"],
        "dealbreakers": [],
        "pace": Pace.MODERATE,
    }
    data.update(overrides)
    return TripRequest.model_validate(data)


def test_explicit_interests_award_points_without_hardcoded_category_rules():
    trip = make_trip()
    options = [
        Activity(
            name="Beach Visit",
            area="Coast",
            category="nature",
            duration_minutes=60,
            cost_inr=Decimal("200.00"),
        ),
        Activity(
            name="Heritage Museum",
            area="Old Town",
            category="culture",
            duration_minutes=90,
            cost_inr=Decimal("400.00"),
        ),
    ]

    ranked = rank_activities(options, trip)

    assert ranked[0].name == "Heritage Museum"


def test_explicit_dealbreaker_penalizes_matching_text_generically():
    trip = make_trip(dealbreakers=["crowded places"])
    options = [
        Activity(
            name="Crowded Market",
            area="Central",
            category="shopping",
            duration_minutes=60,
            cost_inr=Decimal("100.00"),
        ),
        Activity(
            name="Garden Walk",
            area="North",
            category="nature",
            duration_minutes=60,
            cost_inr=Decimal("100.00"),
        ),
    ]

    ranked = rank_activities(options, trip)

    assert ranked[0].name == "Garden Walk"


def test_learned_profile_can_penalize_a_structured_flight_feature():
    trip = make_trip()
    profile = RankingProfile(feature_penalties={"layovers:2": -80.0})
    options = [
        make_flight_option(),
        make_flight_option(outbound_stops=1, return_stops=1, price_inr=Decimal("8000.00")),
    ]

    ranked = rank_flights(options, trip, profile)

    assert ranked[0].layovers == 0


def test_stay_budget_is_a_hard_filter():
    trip = make_trip(total_budget_inr="7000.00")
    options = [
        StayOption(
            name="Expensive",
            area="Beach",
            check_in="2027-01-10T14:00:00",
            check_out="2027-01-13T11:00:00",
            price_per_night_inr=Decimal("2000.00"),
        ),
        StayOption(
            name="Over Budget",
            area="Center",
            check_in="2027-01-10T14:00:00",
            check_out="2027-01-13T11:00:00",
            price_per_night_inr=Decimal("3000.00"),
        ),
    ]

    ranked = rank_stays(options, trip)

    assert [option.name for option in ranked] == ["Expensive"]


def test_dining_filters_unsupported_diets_instead_of_hardcoding_cuisines():
    trip = make_trip(dietary_needs=["vegan"])
    options = [
        DiningOption(
            name="Vegan Kitchen",
            area="Central",
            cuisine=["healthy"],
            suitable_diets=["vegan", "vegetarian"],
            estimated_price_per_person_inr=Decimal("700.00"),
        ),
        DiningOption(
            name="Seafood Place",
            area="Harbor",
            cuisine=["seafood"],
            suitable_diets=[],
            estimated_price_per_person_inr=Decimal("800.00"),
        ),
    ]

    ranked = rank_dining(options, trip)

    assert [option.name for option in ranked] == ["Vegan Kitchen"]


def test_explicit_profile_contains_only_user_supplied_signals():
    trip = make_trip(
        interests=["culture"],
        dietary_needs=["vegetarian"],
        dealbreakers=["crowds"],
    )

    profile = build_explicit_profile(trip)

    assert profile.feature_bonuses == {"culture": 20.0, "vegetarian": 15.0}
    assert profile.hard_exclusions == ("crowds",)
