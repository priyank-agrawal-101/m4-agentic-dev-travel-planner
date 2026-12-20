"""Validated start, progress, clarification, and error DTOs."""

from datetime import date, time
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, model_validator

from dubai_planner.domain.common import (
    AgentRole,
    ClarificationQuestion,
    DomainModel,
    Identifier,
    Interest,
    JobStatus,
    NonEmpty,
    Pace,
    PlanningStatus,
    PositiveMoney,
    TransportMode,
)
from dubai_planner.domain.errors import FailureDetail
from dubai_planner.domain.review import ValidationIssue

TERMINAL_JOB_STATUSES = frozenset(
    {
        JobStatus.COMPLETED,
        JobStatus.CONSTRAINTS_UNRESOLVED,
        JobStatus.UNSUPPORTED_REQUEST,
        JobStatus.FAILED,
    }
)


class StructuredInputs(DomainModel):
    duration_days: Annotated[int, Field(strict=True, ge=1, le=7)] | None = None
    total_budget_aed: PositiveMoney | None = None
    travelers: Annotated[int, Field(strict=True, ge=1, le=50)] | None = None
    start_date: date | None = None
    end_date: date | None = None
    arrival_time: time | None = None
    departure_time: time | None = None
    interests: tuple[Interest, ...] = ()
    hard_constraints: tuple[NonEmpty, ...] = ()
    soft_preferences: tuple[NonEmpty, ...] = ()
    accommodation_preference: NonEmpty | None = None
    transport_preferences: tuple[TransportMode, ...] = ()
    pace: Pace | None = None


class StartRunRequest(DomainModel):
    submission_id: UUID
    request_text: Annotated[str, Field(min_length=1, max_length=8000, pattern=r"\S")]
    structured_inputs: StructuredInputs = Field(default_factory=StructuredInputs)


class StartRunResponse(DomainModel):
    run_id: UUID
    submission_id: UUID
    status: JobStatus


class SubmissionResponse(StartRunResponse):
    """Read-only resolution of a possibly lost start response."""


class RunStatusResponse(DomainModel):
    run_id: UUID
    status: JobStatus
    run_version: Annotated[int, Field(strict=True, ge=1)]
    attempt: Annotated[int, Field(strict=True, ge=0, le=2)] = 0
    current_agent: AgentRole | None = None
    current_node: Identifier | None = None
    result_available: bool = False
    clarification_questions: tuple[ClarificationQuestion, ...] = ()
    failure: FailureDetail | None = None

    @model_validator(mode="after")
    def coherent_status(self) -> "RunStatusResponse":
        if self.result_available and self.status not in TERMINAL_JOB_STATUSES:
            raise ValueError("Only terminal jobs expose a final result")
        if self.status == JobStatus.COMPLETED and not self.result_available:
            raise ValueError("Completed jobs must expose their stored result")
        if self.status == JobStatus.AWAITING_INPUT and not self.clarification_questions:
            raise ValueError("Awaiting-input jobs need clarification questions")
        return self


class EventType(StrEnum):
    NODE_STARTED = "node_started"
    NODE_COMPLETED = "node_completed"
    DATA_FALLBACK = "data_fallback"
    REVIEW_ISSUE = "review_issue"
    REVISION_STARTED = "revision_started"
    RUN_COMPLETED = "run_completed"
    RUN_FINISHED = "run_finished"


class ExecutionEvent(DomainModel):
    event_id: UUID
    run_id: UUID
    sequence: Annotated[int, Field(strict=True, ge=1)]
    attempt: Annotated[int, Field(strict=True, ge=0, le=2)]
    event_type: EventType
    timestamp: AwareDatetime
    summary: NonEmpty
    agent_role: AgentRole | None = None
    node: Identifier | None = None
    duration_ms: Annotated[float, Field(ge=0, allow_inf_nan=False)] | None = None
    affected_ids: tuple[Identifier, ...] = ()
    issues: tuple[ValidationIssue, ...] = ()
    outcome: PlanningStatus | None = None

    @model_validator(mode="after")
    def honest_event(self) -> "ExecutionEvent":
        if self.event_type == EventType.RUN_COMPLETED and self.outcome != PlanningStatus.COMPLETED:
            raise ValueError("run_completed must describe a completed planning result")
        if self.event_type == EventType.REVISION_STARTED and self.attempt == 0:
            raise ValueError("A revision event cannot describe the initial attempt")
        return self


class EventsResponse(DomainModel):
    run_id: UUID
    events: Annotated[tuple[ExecutionEvent, ...], Field(max_length=100)] = ()
    next_cursor: Annotated[int, Field(strict=True, ge=0)] = 0
    has_more: bool = False

    @model_validator(mode="after")
    def ordered_owned_events(self) -> "EventsResponse":
        if any(event.run_id != self.run_id for event in self.events):
            raise ValueError("An event page must contain only the requested run")
        sequences = tuple(event.sequence for event in self.events)
        if sequences != tuple(sorted(set(sequences))):
            raise ValueError("Event sequences must increase without duplicates")
        if sequences and self.next_cursor < sequences[-1]:
            raise ValueError("Event cursor cannot precede the last returned event")
        return self


class ClarificationAnswer(DomainModel):
    question_id: Identifier
    answer: NonEmpty


class ClarificationRequest(DomainModel):
    submission_id: UUID
    run_version: Annotated[int, Field(strict=True, ge=1)]
    answers: Annotated[tuple[ClarificationAnswer, ...], Field(min_length=1, max_length=20)]

    @model_validator(mode="after")
    def unique_questions(self) -> "ClarificationRequest":
        ids = tuple(answer.question_id for answer in self.answers)
        if len(set(ids)) != len(ids):
            raise ValueError("Clarification answers must have unique question IDs")
        return self


class ClarificationResponse(DomainModel):
    run_id: UUID
    run_version: Annotated[int, Field(strict=True, ge=1)]
    status: JobStatus


class ErrorResponse(DomainModel):
    error: FailureDetail


class HealthResponse(DomainModel):
    status: Literal["ok", "unavailable"]
    version: NonEmpty
    execution_mode: Literal["fixture", "live"] = "fixture"
