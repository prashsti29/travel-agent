from dataclasses import dataclass, field
from decimal import Decimal
from typing import Iterable, Mapping, TypeVar, cast

from src.models.trip import Activity, DiningOption, FlightOption, StayOption, TripRequest


@dataclass(frozen=True)
class ScoreComponent:
    reason: str
    points: float


@dataclass(frozen=True)
class RankedOption:
    option: object
    score: float
    components: tuple[ScoreComponent, ...]


@dataclass
class RankingProfile:
    """Generic explicit/learned preference weights. No destination or pace assumptions."""

    feature_bonuses: dict[str, float] = field(default_factory=dict)
    feature_penalties: dict[str, float] = field(default_factory=dict)
    hard_exclusions: tuple[str, ...] = ()


T = TypeVar("T")


def _normalize(value: object) -> str:
    return " ".join(str(value).lower().replace("_", " ").split())


def build_explicit_profile(trip: TripRequest) -> RankingProfile:
    bonuses: dict[str, float] = {}

    for interest in trip.interests:
        key = _normalize(interest)
        if key:
            bonuses[key] = 20.0

    for diet in trip.dietary_needs:
        key = _normalize(diet)
        if key:
            bonuses[key] = 15.0

    exclusions = tuple(
        normalized
        for dealbreaker in trip.dealbreakers
        if (normalized := _normalize(dealbreaker))
    )
    return RankingProfile(feature_bonuses=bonuses, hard_exclusions=exclusions)


def _score(
    features: Iterable[str],
    searchable_text: Iterable[str],
    profile: RankingProfile,
) -> tuple[float, tuple[ScoreComponent, ...]]:
    normalized_features = {_normalize(feature) for feature in features}
    normalized_text = " ".join(_normalize(value) for value in searchable_text)
    components: list[ScoreComponent] = []

    for exclusion in profile.hard_exclusions:
        matched = exclusion in normalized_text or exclusion in normalized_features
        if matched:
            components.append(ScoreComponent(f"hard exclusion matched: {exclusion}", -100.0))

    for feature, points in profile.feature_penalties.items():
        normalized_feature = _normalize(feature)
        if normalized_feature in normalized_text or normalized_feature in normalized_features:
            components.append(ScoreComponent(f"learned penalty: {feature}", points))

    for feature, points in profile.feature_bonuses.items():
        normalized_feature = _normalize(feature)
        if normalized_feature in normalized_text or normalized_feature in normalized_features:
            components.append(ScoreComponent(f"matched preference: {feature}", points))

    total = sum(component.points for component in components)
    return total, tuple(components)


def rank_with_profile(
    options: Iterable[T],
    profile: RankingProfile,
    feature_factory,
) -> list[T]:
    ranked: list[RankedOption] = []

    for option in options:
        features, text = feature_factory(option)
        score, components = _score(features, text, profile)
        ranked.append(RankedOption(option=option, score=score, components=components))

    ranked.sort(key=lambda result: (result.score, str(result.option)), reverse=True)
    return [result.option for result in ranked]


def rank_flights(
    options: list[FlightOption],
    trip: TripRequest,
    profile: RankingProfile | None = None,
) -> list[FlightOption]:
    active_profile = profile or build_explicit_profile(trip)

    def features(option: FlightOption) -> tuple[Iterable[str], Iterable[str]]:
        feature_keys = (
            f"origin:{option.origin}",
            f"destination:{option.destination}",
            f"layovers:{option.layovers}",
            f"duration_minutes:{option.duration_minutes}",
            f"price_inr:{option.price_inr}",
        )
        text = (
            option.origin,
            option.destination,
            *option.outbound.airports,
            *option.returning.airports,
        )
        return feature_keys, text

    ranked = ranked_explanation(options, active_profile, features)
    ranked.sort(
        key=lambda result: (
            -result.score,
            cast(FlightOption, result.option).duration_minutes,
            cast(FlightOption, result.option).layovers,
            cast(FlightOption, result.option).price_inr,
        )
    )
    return [cast(FlightOption, result.option) for result in ranked]


def rank_stays(
    options: list[StayOption],
    trip: TripRequest,
    profile: RankingProfile | None = None,
) -> list[StayOption]:
    active_profile = profile or build_explicit_profile(trip)
    night_count = max((trip.end_date - trip.start_date).days, 1)

    eligible = [
        option
        for option in options
        if option.price_per_night_inr * night_count <= trip.total_budget_inr
    ]

    def features(option: StayOption) -> tuple[Iterable[str], Iterable[str]]:
        feature_keys = (
            f"area:{option.area}",
            f"rating:{option.rating or 0}",
            f"price_per_night_inr:{option.price_per_night_inr}",
        )
        text = (option.name, option.area)
        return feature_keys, text

    return rank_with_profile(eligible, active_profile, features)


def rank_activities(
    options: list[Activity],
    trip: TripRequest,
    profile: RankingProfile | None = None,
) -> list[Activity]:
    active_profile = profile or build_explicit_profile(trip)

    def features(option: Activity) -> tuple[Iterable[str], Iterable[str]]:
        feature_keys = (
            f"category:{option.category}",
            f"area:{option.area}",
            f"duration_minutes:{option.duration_minutes}",
            f"cost_inr:{option.cost_inr}",
        )
        text = (
            option.name,
            option.category,
            option.area,
        )
        return feature_keys, text

    return rank_with_profile(options, active_profile, features)


def rank_dining(
    options: list[DiningOption],
    trip: TripRequest,
    profile: RankingProfile | None = None,
) -> list[DiningOption]:
    active_profile = profile or build_explicit_profile(trip)

    required_diets = {_normalize(diet) for diet in trip.dietary_needs}

    eligible = []
    for option in options:
        suitable = {_normalize(diet) for diet in option.suitable_diets}
        if not required_diets or required_diets.issubset(suitable):
            eligible.append(option)

    def features(option: DiningOption) -> tuple[Iterable[str], Iterable[str]]:
        cuisines = tuple(f"cuisine:{cuisine}" for cuisine in option.cuisine)
        diets = tuple(f"diet:{diet}" for diet in option.suitable_diets)
        feature_keys = (*cuisines, *diets, f"area:{option.area}")
        text = (*option.cuisine, *option.suitable_diets, option.name, option.area)
        return feature_keys, text

    return rank_with_profile(eligible, active_profile, features)


def ranked_explanation(
    options: Iterable[T],
    profile: RankingProfile,
    feature_factory,
) -> list[RankedOption]:
    ranked: list[RankedOption] = []
    for option in options:
        features, text = feature_factory(option)
        score, components = _score(features, text, profile)
        ranked.append(RankedOption(option=option, score=score, components=components))
    ranked.sort(key=lambda result: (result.score, str(result.option)), reverse=True)
    return ranked
