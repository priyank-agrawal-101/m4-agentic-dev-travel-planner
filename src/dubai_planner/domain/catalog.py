"""Place, price, accommodation, and route contract models."""

from datetime import date, time
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import Field, model_validator

from dubai_planner.domain.common import (
    CostBasis,
    DomainModel,
    DurationRange,
    Identifier,
    Interest,
    LocalTimeWindow,
    MoneyRange,
    NonEmpty,
    TransportMode,
)
from dubai_planner.domain.evidence import EvidenceMetadata


class Coordinates(DomainModel):
    latitude: Annotated[float, Field(ge=-90, le=90, allow_inf_nan=False)]
    longitude: Annotated[float, Field(ge=-180, le=180, allow_inf_nan=False)]


class PlaceCategory(StrEnum):
    ATTRACTION = "attraction"
    RESTAURANT = "restaurant"
    BEACH = "beach"
    NEIGHBORHOOD = "neighborhood"


class PriceApplicability(DomainModel):
    product: NonEmpty
    valid_from: date | None = None
    valid_to: date | None = None
    adult_only: bool = False
    max_guests_per_room: Annotated[int, Field(strict=True, ge=1)] | None = None
    max_travelers_per_vehicle: Annotated[int, Field(strict=True, ge=1)] | None = None
    fees_included: bool | None = None

    @model_validator(mode="after")
    def ordered_dates(self) -> "PriceApplicability":
        if self.valid_from and self.valid_to and self.valid_from > self.valid_to:
            raise ValueError("Price applicability dates must be ordered")
        return self


class PriceEstimate(DomainModel):
    price_id: Identifier
    amount: MoneyRange
    basis: CostBasis
    evidence: EvidenceMetadata
    conditions: tuple[NonEmpty, ...] = ()
    applicability: PriceApplicability | None = None


class OpeningWindow(LocalTimeWindow):
    weekday: Annotated[int, Field(strict=True, ge=0, le=6)]
    start: time
    end: time


class DateException(DomainModel):
    start_date: date
    end_date: date
    closed: bool = True
    window: LocalTimeWindow | None = None
    reason: NonEmpty
    evidence: EvidenceMetadata

    @model_validator(mode="after")
    def coherent_exception(self) -> "DateException":
        if self.start_date > self.end_date:
            raise ValueError("Availability exception dates must be ordered")
        if self.closed == (self.window is not None):
            raise ValueError("An open exception needs a window; a closure cannot have one")
        return self


class OpeningHours(DomainModel):
    weekly: Annotated[tuple[OpeningWindow, ...], Field(min_length=1)]
    evidence: EvidenceMetadata
    exceptions: tuple[NonEmpty, ...] = ()
    date_exceptions: tuple[DateException, ...] = ()


class Place(DomainModel):
    place_id: Identifier
    name: NonEmpty
    category: PlaceCategory
    area_id: Identifier
    evidence: EvidenceMetadata
    interests: tuple[Interest, ...] = ()
    coordinates: Coordinates | None = None
    visit_duration_minutes: DurationRange | None = None
    opening_hours: OpeningHours | None = None
    price_ids: tuple[Identifier, ...] = ()
    accessibility_notes: tuple[NonEmpty, ...] = ()


class AccommodationOption(DomainModel):
    option_id: Identifier
    area_id: Identifier
    name: NonEmpty
    nightly_price: PriceEstimate
    max_guests_per_room: Annotated[int, Field(strict=True, ge=1)]
    fee_assumptions: tuple[NonEmpty, ...] = ()


class RouteEstimate(DomainModel):
    route_id: Identifier
    origin_id: Identifier
    destination_id: Identifier
    mode: TransportMode
    duration_minutes: DurationRange
    evidence: EvidenceMetadata
    distance_km: Annotated[Decimal, Field(ge=0, allow_inf_nan=False)] | None = None
    price: PriceEstimate | None = None
