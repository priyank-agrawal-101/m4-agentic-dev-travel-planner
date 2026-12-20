"""Shared types, monetary precision, and execution statuses."""

from datetime import time
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, model_validator

SCHEMA_VERSION = "1.1.0"
DUBAI_TIMEZONE = ZoneInfo("Asia/Dubai")
NonEmpty = Annotated[str, Field(min_length=1, max_length=500, pattern=r"\S")]
Identifier = Annotated[str, Field(min_length=1, max_length=120, pattern=r"^[A-Za-z0-9_.:-]+$")]


def serialize_money(value: Decimal) -> str:
    """Preserve AED precision in JSON without binary floating-point conversion."""
    return format(value, ".2f")


Money = Annotated[
    Decimal,
    Field(ge=0, max_digits=12, decimal_places=2, allow_inf_nan=False),
    PlainSerializer(serialize_money, return_type=str, when_used="json"),
]
PositiveMoney = Annotated[
    Decimal,
    Field(gt=0, max_digits=12, decimal_places=2, allow_inf_nan=False),
    PlainSerializer(serialize_money, return_type=str, when_used="json"),
]
SignedMoney = Annotated[
    Decimal,
    Field(max_digits=12, decimal_places=2, allow_inf_nan=False),
    PlainSerializer(serialize_money, return_type=str, when_used="json"),
]


class DomainModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)


class PlanningStatus(StrEnum):
    COMPLETED = "completed"
    CLARIFICATION_REQUIRED = "clarification_required"
    CONSTRAINTS_UNRESOLVED = "constraints_unresolved"
    UNSUPPORTED_REQUEST = "unsupported_request"
    FAILED = "failed"


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    AWAITING_INPUT = "awaiting_input"
    COMPLETED = "completed"
    CONSTRAINTS_UNRESOLVED = "constraints_unresolved"
    UNSUPPORTED_REQUEST = "unsupported_request"
    FAILED = "failed"


class Interest(StrEnum):
    CULTURE = "culture"
    LOCAL_FOOD = "local_food"
    BEACHES = "beaches"
    SHOPPING = "shopping"
    ARCHITECTURE = "architecture"
    OUTDOORS = "outdoors"


class TransportMode(StrEnum):
    WALKING = "walking"
    PUBLIC_TRANSPORT = "public_transport"
    TAXI = "taxi"


class Pace(StrEnum):
    RELAXED = "relaxed"
    BALANCED = "balanced"
    ACTIVE = "active"


class CostCategory(StrEnum):
    ACCOMMODATION = "accommodation"
    FOOD = "food"
    TRANSPORT = "transport"
    ACTIVITIES = "activities"
    FEES = "fees"


class CostBasis(StrEnum):
    PER_PERSON = "per_person"
    PER_ROOM_NIGHT = "per_room_night"
    PER_VEHICLE = "per_vehicle"
    PER_GROUP = "per_group"
    PER_MEAL = "per_meal"


class AgentRole(StrEnum):
    ORCHESTRATOR = "orchestrator"
    DESTINATION = "destination"
    LOGISTICS = "logistics"
    BUDGET = "budget"
    REVIEW = "review"


class MoneyRange(DomainModel):
    low: Money
    high: Money
    currency: Literal["AED"] = "AED"

    @model_validator(mode="after")
    def ordered(self) -> "MoneyRange":
        if self.low > self.high:
            raise ValueError("Money range low must not exceed high")
        return self


class DurationRange(DomainModel):
    low: Annotated[int, Field(strict=True, ge=0)]
    high: Annotated[int, Field(strict=True, ge=0)]

    @model_validator(mode="after")
    def ordered(self) -> "DurationRange":
        if self.low > self.high:
            raise ValueError("Duration range low must not exceed high")
        return self


class LocalTimeWindow(DomainModel):
    start: time
    end: time

    @model_validator(mode="after")
    def same_day(self) -> "LocalTimeWindow":
        if self.start.tzinfo is not None or self.end.tzinfo is not None:
            raise ValueError("Use local Asia/Dubai times without a time-only UTC offset")
        if self.start >= self.end:
            raise ValueError("Time windows must be ordered within the same Dubai-local day")
        return self


class Assumption(DomainModel):
    code: Identifier
    message: NonEmpty
    field: Identifier | None = None


class ClarificationQuestion(DomainModel):
    question_id: Identifier
    field: Identifier
    question: NonEmpty
