"""JSON-safe project-model checkpoints without pickle or dynamic type imports."""

from enum import StrEnum

from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from pydantic import BaseModel

from dubai_planner.agents.state import (
    CandidateSelection,
    DestinationFindings,
    LogisticsFindings,
    ParsedRequirements,
    QualitativeReview,
)
from dubai_planner.api.contracts import ExecutionEvent, StartRunRequest, StructuredInputs
from dubai_planner.domain.common import ClarificationQuestion, Interest, Pace, TransportMode
from dubai_planner.domain.errors import FailureDetail
from dubai_planner.domain.itinerary import BudgetSummary
from dubai_planner.domain.requirements import TravelRequirements
from dubai_planner.domain.result import PlanningResult
from dubai_planner.domain.review import IssueCode, ReviewReport, RevisionRecord, ValidationIssue
from dubai_planner.services.drafts import ConstructedDraft
from dubai_planner.services.requirements import PlanningOptions

MODELS = {
    model.__module__ + "." + model.__name__: model
    for model in (
        ClarificationQuestion,
        ValidationIssue,
        CandidateSelection,
        DestinationFindings,
        LogisticsFindings,
        ParsedRequirements,
        QualitativeReview,
        ExecutionEvent,
        StartRunRequest,
        StructuredInputs,
        FailureDetail,
        BudgetSummary,
        TravelRequirements,
        PlanningResult,
        ReviewReport,
        RevisionRecord,
        ConstructedDraft,
        PlanningOptions,
    )
}

ENUMS = {
    enum.__module__ + "." + enum.__name__: enum
    for enum in (Interest, Pace, TransportMode, IssueCode)
}


def _encode(value: object) -> object:
    if isinstance(value, StrEnum):
        name = type(value).__module__ + "." + type(value).__name__
        if name not in ENUMS:
            raise ValueError("Unregistered project checkpoint enum")
        return {"__planner_enum__": name, "value": value.value}
    if isinstance(value, BaseModel):
        name = type(value).__module__ + "." + type(value).__name__
        if name not in MODELS:
            raise ValueError("Unregistered project checkpoint model")
        return {"__planner_model__": name, "payload": value.model_dump(mode="json")}
    if isinstance(value, dict):
        return {key: _encode(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return {"__planner_tuple__": [_encode(item) for item in value]}
    if isinstance(value, list):
        return [_encode(item) for item in value]
    return value


def _decode(value: object) -> object:
    if isinstance(value, dict):
        if "__planner_enum__" in value:
            name = str(value["__planner_enum__"])
            if name not in ENUMS:
                raise ValueError("Unregistered checkpoint enum type")
            return ENUMS[name](value["value"])
        if "__planner_model__" in value:
            name = str(value["__planner_model__"])
            if name not in MODELS:
                raise ValueError("Unregistered checkpoint model type")
            return MODELS[name].model_validate(value["payload"])
        if "__planner_tuple__" in value:
            return tuple(_decode(item) for item in value["__planner_tuple__"])
        return {key: _decode(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_decode(item) for item in value]
    return value


class ProjectCheckpointSerializer(JsonPlusSerializer):
    def __init__(self) -> None:
        super().__init__(allowed_msgpack_modules=[(IssueCode.__module__, IssueCode.__name__)])

    def dumps_typed(self, obj: object) -> tuple[str, bytes]:
        return super().dumps_typed(_encode(obj))

    def loads_typed(self, data: tuple[str, bytes]) -> object:
        return _decode(super().loads_typed(data))
