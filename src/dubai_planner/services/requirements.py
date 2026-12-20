"""Normalize validated requirements without inventing missing essential inputs."""

from dataclasses import dataclass
from datetime import date, timedelta
from re import fullmatch
from typing import Annotated

from pydantic import Field

from dubai_planner.domain.common import Assumption, DomainModel, Identifier, TransportMode
from dubai_planner.domain.requirements import TravelRequirements


class PlanningOptions(DomainModel):
    candidate_ids: tuple[Identifier, ...] | None = None
    required_place_ids: tuple[Identifier, ...] = ()
    excluded_place_ids: tuple[Identifier, ...] = ()
    accommodation_area_id: Identifier | None = None
    hotel_nights: Annotated[int, Field(strict=True, ge=0, le=7)] | None = None


@dataclass(frozen=True)
class NormalizedRequirements:
    requirements: TravelRequirements
    options: PlanningOptions
    nights: int
    dates: tuple[date | None, ...]
    modes: tuple[TransportMode, ...]
    required_ids: tuple[str, ...]
    excluded_ids: tuple[str, ...]
    assumptions: tuple[Assumption, ...]


def constraint_place_id(constraint: str) -> str | None:
    if not constraint.casefold().startswith(("include:", "exclude:")):
        return None
    key = constraint.split(":", 1)[1].strip()
    return key if fullmatch(r"[A-Za-z0-9_.:-]{1,120}", key) else None


def normalize_requirements(
    requirements: TravelRequirements,
    options: PlanningOptions | None = None,
) -> NormalizedRequirements:
    # Revalidation also protects callers that used Pydantic's unchecked model_copy.
    requirements = TravelRequirements.model_validate(requirements.model_dump())
    options = PlanningOptions.model_validate((options or PlanningOptions()).model_dump())
    requirements = requirements.model_copy(
        update={
            field: tuple(dict.fromkeys(getattr(requirements, field)))
            for field in (
                "interests",
                "hard_constraints",
                "soft_preferences",
                "transport_preferences",
            )
        }
    )
    if options.candidate_ids is not None:
        options = options.model_copy(
            update={"candidate_ids": tuple(dict.fromkeys(options.candidate_ids))}
        )
    nights = (
        options.hotel_nights if options.hotel_nights is not None else requirements.duration_days - 1
    )
    modes = tuple(dict.fromkeys((TransportMode.WALKING, *requirements.transport_preferences)))
    if not requirements.transport_preferences:
        modes = tuple(TransportMode)
    hard = {constraint.casefold().strip() for constraint in requirements.hard_constraints}
    if "no taxis" in hard:
        modes = tuple(mode for mode in modes if mode != TransportMode.TAXI)
    if "walking only" in hard:
        modes = (TransportMode.WALKING,)
    required = list(options.required_place_ids)
    excluded = list(options.excluded_place_ids)
    for constraint in requirements.hard_constraints:
        key = constraint_place_id(constraint)
        if key is None:
            continue
        if constraint.casefold().startswith("include:"):
            required.append(key)
        if constraint.casefold().startswith("exclude:"):
            excluded.append(key)
    start = requirements.start_date
    if start is None and requirements.end_date:
        start = requirements.end_date - timedelta(days=requirements.duration_days - 1)
    dates = tuple(
        start + timedelta(days=i) if start else None for i in range(requirements.duration_days)
    )
    assumptions = list(requirements.assumptions)
    assumptions.extend(
        (
            Assumption(
                code="PARTY_BUDGET",
                message="AED budget is for the entire party; flights are excluded.",
            ),
            Assumption(
                code="HOTEL_NIGHTS",
                message=(
                    f"Budget {nights} hotel nights; default is travel days minus one "
                    "unless explicitly overridden."
                ),
            ),
            Assumption(
                code="ADULT_PARTY",
                message=(
                    "Traveler count is treated as adults; no child/student discounts are inferred."
                ),
            ),
            Assumption(
                code="ESTIMATED_ACCESS",
                message=(
                    "Area accommodation, local meal locations and last-mile walking are"
                    " estimates, not booked properties or navigation."
                ),
            ),
        )
    )
    if start is None:
        assumptions.append(
            Assumption(
                code="UNDATED_TRIP",
                message=(
                    "Weekday closures and date-specific availability cannot be fully confirmed."
                ),
            )
        )
    return NormalizedRequirements(
        requirements,
        options,
        nights,
        dates,
        modes,
        tuple(dict.fromkeys(required)),
        tuple(dict.fromkeys(excluded)),
        tuple(dict.fromkeys(assumptions)),
    )
