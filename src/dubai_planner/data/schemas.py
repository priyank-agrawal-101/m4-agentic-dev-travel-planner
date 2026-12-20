"""Storage records reference canonical prices; runtime models are hydrated once."""

from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import Field, model_validator

from dubai_planner.domain.catalog import Coordinates, Place, PriceEstimate
from dubai_planner.domain.common import (
    CostCategory,
    DomainModel,
    DurationRange,
    Identifier,
    Money,
    NonEmpty,
    TransportMode,
)
from dubai_planner.domain.evidence import EvidenceMetadata, SourceReference

DATA_FILES = (
    "areas.json",
    "places.json",
    "prices.json",
    "accommodation.json",
    "routes.json",
    "transport_fares.json",
    "sources.json",
)


class Eligibility(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    DISCOVERY_ONLY = "discovery_only"


class AreaRecord(DomainModel):
    area_id: Identifier
    name: NonEmpty
    context: NonEmpty
    evidence: EvidenceMetadata
    coordinates: Coordinates | None = None


class PlaceRecord(Place):
    eligibility: Eligibility = Eligibility.ACTIVE
    exclusion_reason: NonEmpty | None = None

    @model_validator(mode="after")
    def excluded_with_reason(self) -> "PlaceRecord":
        if self.eligibility != Eligibility.ACTIVE and not self.exclusion_reason:
            raise ValueError("Excluded places need a reason")
        return self


class PriceRecord(PriceEstimate):
    category: CostCategory


class AccommodationRecord(DomainModel):
    option_id: Identifier
    area_id: Identifier
    name: NonEmpty
    nightly_price_id: Identifier
    max_guests_per_room: Annotated[int, Field(strict=True, ge=1)]
    fee_price_ids: tuple[Identifier, ...] = ()
    fee_assumptions: tuple[NonEmpty, ...] = ()


class RouteRecord(DomainModel):
    route_id: Identifier
    origin_id: Identifier
    destination_id: Identifier
    mode: TransportMode
    duration_minutes: DurationRange
    evidence: EvidenceMetadata
    price_id: Identifier | None = None


class TransportFareRecord(DomainModel):
    fare_id: Identifier
    product: NonEmpty
    mode: TransportMode
    zone_count: Annotated[int, Field(strict=True, ge=1, le=3)] | None = None
    price_id: Identifier
    acquisition_price_id: Identifier | None = None
    cash_purchase_aed: Money | None = None
    included_credit_aed: Money = Decimal("0")
    conditions: tuple[NonEmpty, ...] = ()
    evidence: EvidenceMetadata


class SourceRecord(SourceReference):
    reviewed_fields: Annotated[tuple[NonEmpty, ...], Field(min_length=1)]
    limitations: tuple[NonEmpty, ...] = ()


class DatasetEnvelope[T](DomainModel):
    schema_version: Literal["1.1.0"] = "1.1.0"
    dataset_version: Identifier
    records: tuple[T, ...]


class DatasetFile(DomainModel):
    name: NonEmpty
    record_count: Annotated[int, Field(strict=True, ge=0)]
    sha256: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class DatasetManifest(DomainModel):
    schema_version: Literal["1.1.0"] = "1.1.0"
    dataset_version: Identifier
    published_on: date
    files: tuple[DatasetFile, ...]
    coverage: tuple[NonEmpty, ...]
    limitations: tuple[NonEmpty, ...] = ()

    @model_validator(mode="after")
    def exact_files(self) -> "DatasetManifest":
        names = tuple(item.name for item in self.files)
        if len(names) != len(set(names)) or set(names) != set(DATA_FILES):
            raise ValueError("Manifest must contain each canonical data file exactly once")
        return self
