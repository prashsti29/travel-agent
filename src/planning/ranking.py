from decimal import Decimal

from src.models.trip import Activity, DiningOption, FlightOption, StayOption, TripRequest


def rank_flights(options: list[FlightOption], trip: TripRequest) -> list[FlightOption]:
    dealbreakers = {value.lower() for value in trip.dealbreakers}

    def score(option: FlightOption) -> tuple[int, int, Decimal, str]:
        hard_layover = "layovers" in dealbreakers or "long transfers" in dealbreakers
        layover_penalty = option.layovers if hard_layover else 0
        departure_hour = int(option.departure.split("T")[-1].split(":")[0])
        early_penalty = 1 if "early starts" in dealbreakers and departure_hour < 9 else 0
        return (
            -layover_penalty - early_penalty,
            -option.duration_minutes,
            -option.price_inr,
            option.departure,
        )

    return sorted(options, key=score, reverse=True)


def rank_stays(
    options: list[StayOption],
    trip: TripRequest,
) -> list[StayOption]:
    night_count = max((trip.end_date - trip.start_date).days, 1)

    def score(option: StayOption) -> tuple[bool, float, Decimal]:
        within_budget = (
            option.price_per_night_inr * night_count * trip.group_size
            <= trip.total_budget_inr
        )
        rating = option.rating or 0.0
        return within_budget, rating, -option.price_per_night_inr

    return sorted(options, key=score, reverse=True)


def rank_activities(options: list[Activity], trip: TripRequest) -> list[Activity]:
    interests = {value.lower() for value in trip.interests}
    dealbreakers = {value.lower() for value in trip.dealbreakers}

    def score(option: Activity) -> tuple[int, int, Decimal, str]:
        forbidden = "adventure activities" in dealbreakers and option.category.lower() in {
            "adventure",
            "trekking",
        }
        interest_match = sum(
            1
            for interest in interests
            if interest in option.category.lower()
            or interest in option.name.lower()
        )

        pace_penalty = 0
        if trip.pace.value == "relaxed" and option.duration_minutes > 120:
            pace_penalty = -1
        if trip.pace.value == "packed" and option.duration_minutes >= 90:
            pace_penalty = 1

        return (
            -1 if forbidden else 1,
            interest_match + pace_penalty,
            -option.cost_inr,
            option.name,
        )

    return sorted(options, key=score, reverse=True)


def rank_dining(options: list[DiningOption], trip: TripRequest) -> list[DiningOption]:
    diets = {value.lower() for value in trip.dietary_needs}

    def matches_hard_diet(option: DiningOption) -> bool:
        if not diets:
            return True
        suitable = {value.lower() for value in option.suitable_diets}
        return diets.issubset(suitable) or "other" in diets

    eligible = [option for option in options if matches_hard_diet(option)]

    return sorted(
        eligible,
        key=lambda option: (
            len(set(option.cuisine).intersection(diets)),
            -option.estimated_price_per_person_inr,
            option.name,
        ),
        reverse=True,
    )
