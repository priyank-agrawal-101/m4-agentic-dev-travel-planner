"""Structured drafts and cost contracts; planning arithmetic is a later service."""

from datetime import date as Date
from datetime import time
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import Field, model_validator

from dubai_planner.domain.catalog import AccommodationOption, RouteEstimate
from dubai_planner.domain.common import (
    CostBasis,
    CostCategory,
    DomainModel,
    Identifier,
    LocalTimeWindow,
    Money,
    MoneyRange,
    NonEmpty,
    PositiveMoney,
    SignedMoney,
)
from dubai_planner.domain.evidence import EvidenceMetadata


class StopRole(StrEnum):
    ATTRACTION = "attraction"
    MEAL = "meal"
    REST = "rest"


class ScheduledStop(LocalTimeWindow):
    stop_id: Identifier
    name: NonEmpty
    role: StopRole
    place_id: Identifier | None = None
    area_id: Identifier | None = None
    cost_line_ids: tuple[Identifier, ...] = ()
    reason: NonEmpty | None = None

    @model_validator(mode="after")
    def attraction_has_place(self) -> "ScheduledStop":
        if self.role == StopRole.ATTRACTION and self.place_id is None:
            raise ValueError("An attraction stop needs a place ID")
        return self


class TransitLeg(LocalTimeWindow):
    leg_id: Identifier
    origin_stop_id: Identifier
    destination_stop_id: Identifier
    estimate: RouteEstimate
    cost_line_ids: tuple[Identifier, ...] = ()


class DayPlan(DomainModel):
    day: Annotated[int, Field(strict=True, ge=1, le=7)]
    theme: NonEmpty
    date: Date | None = None
    available_window: LocalTimeWindow = Field(
        default_factory=lambda: LocalTimeWindow(start=time(9), end=time(20))
    )
    stops: tuple[ScheduledStop, ...] = ()
    transit_legs: tuple[TransitLeg, ...] = ()
    notes: tuple[NonEmpty, ...] = ()


class AccommodationStay(DomainModel):
    option: AccommodationOption
    nights: Annotated[int, Field(strict=True, ge=0, le=7)]
    rooms: Annotated[int, Field(strict=True, ge=1)]
    cost_line_ids: tuple[Identifier, ...] = ()


class CostLine(DomainModel):
    cost_line_id: Identifier
    category: CostCategory
    description: NonEmpty
    unit_price: MoneyRange
    basis: CostBasis
    quantity: Annotated[Decimal, Field(gt=0, allow_inf_nan=False)]
    total: MoneyRange
    evidence: EvidenceMetadata


class CategoryTotal(DomainModel):
    category: CostCategory
    amount: MoneyRange


class BudgetSummary(DomainModel):
    categories: tuple[CategoryTotal, ...]
    subtotal: MoneyRange
    contingency_aed: Money
    planning_total_aed: Money
    requested_budget_aed: PositiveMoney
    remaining_aed: SignedMoney

    @model_validator(mode="after")
    def unique_categories(self) -> "BudgetSummary":
        categories = tuple(item.category for item in self.categories)
        if len(set(categories)) != len(categories):
            raise ValueError("Budget categories must be unique")
        return self
