"""Validated requirements once essential travel constraints are known."""

from datetime import date, time
from typing import Annotated, Literal

from pydantic import Field, model_validator

from dubai_planner.domain.common import (
    Assumption,
    CostCategory,
    DomainModel,
    Interest,
    NonEmpty,
    Pace,
    PositiveMoney,
    TransportMode,
)


class BudgetScope(DomainModel):
    included_categories: tuple[CostCategory, ...] = tuple(CostCategory)
    flights_excluded: Literal[True] = True

    @model_validator(mode="after")
    def unique_categories(self) -> "BudgetScope":
        if not self.included_categories or len(set(self.included_categories)) != len(
            self.included_categories
        ):
            raise ValueError("Budget scope requires non-duplicate included categories")
        return self


class TravelRequirements(DomainModel):
    destination: Literal["Dubai"] = "Dubai"
    duration_days: Annotated[int, Field(strict=True, ge=1, le=7)]
    total_budget_aed: PositiveMoney
    travelers: Annotated[int, Field(strict=True, ge=1, le=50)] = 1
    start_date: date | None = None
    end_date: date | None = None
    arrival_time: time | None = None
    departure_time: time | None = None
    interests: tuple[Interest, ...] = ()
    hard_constraints: tuple[NonEmpty, ...] = ()
    soft_preferences: tuple[NonEmpty, ...] = ()
    accommodation_preference: NonEmpty | None = None
    transport_preferences: tuple[TransportMode, ...] = ()
    pace: Pace = Pace.BALANCED
    budget_scope: BudgetScope = Field(default_factory=BudgetScope)
    assumptions: tuple[Assumption, ...] = ()

    @model_validator(mode="after")
    def coherent_dates(self) -> "TravelRequirements":
        if self.start_date is not None and self.end_date is not None:
            inclusive_days = (self.end_date - self.start_date).days + 1
            if inclusive_days != self.duration_days:
                raise ValueError("Inclusive date range must match duration_days")
        for value in (self.arrival_time, self.departure_time):
            if value is not None and value.tzinfo is not None:
                raise ValueError("Arrival/departure times must be Dubai-local times")
        return self
