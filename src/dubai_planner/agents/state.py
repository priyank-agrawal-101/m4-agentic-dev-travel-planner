"""Serializable role-owned state and idempotent shared-history reducers."""

from decimal import Decimal
from typing import Annotated, TypedDict
from uuid import UUID

from pydantic import Field

from dubai_planner.api.contracts import ExecutionEvent, StartRunRequest, StructuredInputs
from dubai_planner.domain.common import ClarificationQuestion, DomainModel, Identifier, NonEmpty
from dubai_planner.domain.errors import FailureDetail
from dubai_planner.domain.itinerary import BudgetSummary
from dubai_planner.domain.requirements import TravelRequirements
from dubai_planner.domain.result import PlanningResult
from dubai_planner.domain.review import IssueCode, ReviewReport, RevisionRecord, ValidationIssue
from dubai_planner.services.drafts import ConstructedDraft
from dubai_planner.services.requirements import PlanningOptions


class ParsedRequirements(StructuredInputs):
    destination: NonEmpty | None = None
    duration_days: Annotated[int, Field(strict=True)] | None = None
    total_budget_aed: Annotated[Decimal, Field(allow_inf_nan=False, decimal_places=2)] | None = None


class CandidateSelection(DomainModel):
    candidate_ids: Annotated[tuple[Identifier, ...], Field(min_length=1, max_length=30)]
    economical: bool = False
    summary: NonEmpty


class DestinationFindings(DomainModel):
    attempt: int
    selection: CandidateSelection


class LogisticsFindings(DomainModel):
    attempt: int
    accommodation_id: Identifier
    economical: bool
    summary: NonEmpty


class QualitativeReview(DomainModel):
    notes: Annotated[tuple[NonEmpty, ...], Field(max_length=5)] = ()
    suggestions: Annotated[tuple[NonEmpty, ...], Field(max_length=5)] = ()


def merge_events(
    left: tuple[ExecutionEvent, ...], right: tuple[ExecutionEvent, ...]
) -> tuple[ExecutionEvent, ...]:
    records = {item.event_id: item for item in (*left, *right)}
    return tuple(sorted(records.values(), key=lambda item: item.sequence))


def merge_revisions(
    left: tuple[RevisionRecord, ...], right: tuple[RevisionRecord, ...]
) -> tuple[RevisionRecord, ...]:
    records = {item.revision: item for item in (*left, *right)}
    return tuple(records[key] for key in sorted(records))


def merge_failure(left: FailureDetail | None, right: FailureDetail | None) -> FailureDetail | None:
    if left is None:
        return right
    if right is None:
        return left
    return min((left, right), key=lambda value: (value.code.value, value.message))


class GraphState(TypedDict, total=False):
    run_id: UUID
    dataset_version: str
    catalog_snapshot_id: str
    request: StartRunRequest
    options: PlanningOptions
    attempt: int
    clarification_round: int
    parsed: ParsedRequirements
    requirements: TravelRequirements | None
    questions: tuple[ClarificationQuestion, ...]
    corrections: dict[str, object]
    destination: DestinationFindings | None
    logistics: LogisticsFindings | None
    selected_options: PlanningOptions
    economical: bool
    draft: ConstructedDraft | None
    budget: BudgetSummary | None
    review: ReviewReport | None
    previous_draft: ConstructedDraft | None
    previous_budget: BudgetSummary | None
    directives: tuple[IssueCode, ...]
    revision_issues: tuple[ValidationIssue, ...]
    prior_candidate_ids: tuple[Identifier, ...]
    fingerprints: tuple[str, ...]
    repeated: bool
    events: Annotated[tuple[ExecutionEvent, ...], merge_events]
    revisions: Annotated[tuple[RevisionRecord, ...], merge_revisions]
    failure: Annotated[FailureDetail | None, merge_failure]
    unsupported: str | None
    result: PlanningResult | None
    model_calls: int
