"""The single output shape used by the future graph, API, and exports."""

from typing import Literal
from uuid import UUID

from pydantic import model_validator

from dubai_planner.domain.common import (
    Assumption,
    ClarificationQuestion,
    DomainModel,
    NonEmpty,
    PlanningStatus,
)
from dubai_planner.domain.errors import FailureDetail
from dubai_planner.domain.evidence import SourceReference
from dubai_planner.domain.itinerary import AccommodationStay, BudgetSummary, CostLine, DayPlan
from dubai_planner.domain.requirements import TravelRequirements
from dubai_planner.domain.review import ReviewReport, RevisionRecord


class PlanningResult(DomainModel):
    schema_version: Literal["1.1.0"] = "1.1.0"
    run_id: UUID
    dataset_version: NonEmpty | None = None
    timezone: Literal["Asia/Dubai"] = "Asia/Dubai"
    status: PlanningStatus
    requirements: TravelRequirements | None = None
    days: tuple[DayPlan, ...] = ()
    accommodation: AccommodationStay | None = None
    budget: BudgetSummary | None = None
    cost_lines: tuple[CostLine, ...] = ()
    sources: tuple[SourceReference, ...] = ()
    assumptions: tuple[Assumption, ...] = ()
    review: ReviewReport | None = None
    revisions: tuple[RevisionRecord, ...] = ()
    clarification_questions: tuple[ClarificationQuestion, ...] = ()
    failure: FailureDetail | None = None

    @model_validator(mode="after")
    def honest_status(self) -> "PlanningResult":
        if self.status == PlanningStatus.COMPLETED:
            if (
                self.requirements is None
                or self.budget is None
                or self.review is None
                or not self.review.passed
                or self.dataset_version is None
                or self.failure is not None
                or self.clarification_questions
            ):
                raise ValueError("Completed results need requirements, budget, dataset, and review")
            if tuple(day.day for day in self.days) != tuple(
                range(1, self.requirements.duration_days + 1)
            ) or any(not day.stops for day in self.days):
                raise ValueError("Completed results need consecutive, non-empty requested days")
            if (
                self.budget.requested_budget_aed != self.requirements.total_budget_aed
                or self.budget.planning_total_aed > self.requirements.total_budget_aed
            ):
                raise ValueError("Completed result must respect the unchanged requested budget")
        if self.status == PlanningStatus.CLARIFICATION_REQUIRED:
            if not self.clarification_questions:
                raise ValueError("Clarification results need specific questions")
        if self.status == PlanningStatus.CONSTRAINTS_UNRESOLVED:
            if self.requirements is None or self.review is None or self.review.passed:
                raise ValueError("Unresolved results need requirements and blocking review issues")
        if self.status in (PlanningStatus.FAILED, PlanningStatus.UNSUPPORTED_REQUEST):
            if self.failure is None:
                raise ValueError("Failed or unsupported results need an actionable explanation")
        return self
