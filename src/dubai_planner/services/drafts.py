"""Unreviewed construction output shared by services and graph nodes."""

from uuid import UUID

from dubai_planner.domain.common import Assumption, DomainModel, PlanningStatus
from dubai_planner.domain.evidence import SourceReference
from dubai_planner.domain.itinerary import AccommodationStay, BudgetSummary, CostLine, DayPlan
from dubai_planner.domain.requirements import TravelRequirements
from dubai_planner.domain.result import PlanningResult
from dubai_planner.domain.review import ReviewReport, RevisionRecord, ValidationIssue


class ConstructedDraft(DomainModel):
    run_id: UUID
    dataset_version: str
    requirements: TravelRequirements
    days: tuple[DayPlan, ...]
    cost_lines: tuple[CostLine, ...]
    accommodation: AccommodationStay | None
    sources: tuple[SourceReference, ...]
    assumptions: tuple[Assumption, ...]
    initial_issues: tuple[ValidationIssue, ...] = ()


def assemble_result(
    draft: ConstructedDraft,
    budget: BudgetSummary,
    review: ReviewReport,
    revisions: tuple[RevisionRecord, ...] = (),
) -> PlanningResult:
    result = PlanningResult(
        run_id=draft.run_id,
        dataset_version=draft.dataset_version,
        status=PlanningStatus.COMPLETED if review.passed else PlanningStatus.CONSTRAINTS_UNRESOLVED,
        requirements=draft.requirements,
        days=draft.days,
        accommodation=draft.accommodation,
        sources=draft.sources,
        assumptions=draft.assumptions,
        cost_lines=draft.cost_lines,
        budget=budget,
        review=review,
        revisions=revisions,
    )
    return PlanningResult.model_validate(result.model_dump())
