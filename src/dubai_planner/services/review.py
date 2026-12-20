"""Review the assembled draft, costs, interest coverage and explicit constraints."""

from decimal import Decimal

from dubai_planner.domain.budget import budget_issues, calculate_budget
from dubai_planner.domain.common import Interest, TransportMode
from dubai_planner.domain.itinerary import BudgetSummary, CostLine, DayPlan
from dubai_planner.domain.review import IssueCode, ReviewReport, Severity, ValidationIssue
from dubai_planner.domain.schedule import ConstraintCoverage, review_schedule
from dubai_planner.services.requirements import NormalizedRequirements, constraint_place_id
from dubai_planner.services.routing import PlanningCatalog


def constraint_coverage(
    normalized: NormalizedRequirements, days: tuple[DayPlan, ...], catalog: PlanningCatalog
) -> tuple[ConstraintCoverage, ...]:
    stops = tuple(stop for day in days for stop in day.stops)
    place_ids = {stop.place_id for stop in stops if stop.place_id}
    all_ids = tuple(stop.stop_id for stop in stops)
    result = []
    interest_names = {
        "include beach time": Interest.BEACHES,
        "include culture": Interest.CULTURE,
        "include local food": Interest.LOCAL_FOOD,
    }
    for constraint in normalized.requirements.hard_constraints:
        text = constraint.casefold().strip()
        satisfied = False
        ids: tuple[str, ...] = ()
        if text.startswith("include:"):
            key = constraint_place_id(constraint)
            ids = tuple(s.stop_id for s in stops if key is not None and s.place_id == key)
            satisfied = bool(ids)
        elif text.startswith("exclude:"):
            key = constraint_place_id(constraint)
            satisfied = key is not None and key not in place_ids
            ids = all_ids
        elif text in interest_names:
            ids = tuple(
                s.stop_id
                for s in stops
                if s.place_id and interest_names[text] in catalog.get_place(s.place_id).interests
            )
            satisfied = bool(ids)
        elif text in ("no taxis", "walking only"):
            allowed = (
                (TransportMode.WALKING,)
                if text == "walking only"
                else (TransportMode.WALKING, TransportMode.PUBLIC_TRANSPORT)
            )
            satisfied = all(
                leg.estimate.mode in allowed for day in days for leg in day.transit_legs
            )
            ids = all_ids
        result.append(
            ConstraintCoverage(
                constraint=constraint,
                satisfied=satisfied,
                affected_stop_ids=ids,
                explanation="Verified against scheduled IDs/modes"
                if satisfied
                else (
                    "Constraint is unmet or cannot be verified by the supported deterministic rules"
                ),
            )
        )
    return tuple(result)


def review_draft(
    normalized: NormalizedRequirements,
    days: tuple[DayPlan, ...],
    costs: tuple[CostLine, ...],
    catalog: PlanningCatalog,
    *,
    buffer: int,
    contingency_rate: Decimal,
    initial_issues: tuple[ValidationIssue, ...] = (),
) -> tuple[BudgetSummary, ReviewReport]:
    budget = calculate_budget(costs, normalized.requirements, contingency_rate=contingency_rate)
    issues = [*initial_issues, *budget_issues(budget)]
    scheduled = {s.place_id for d in days for s in d.stops if s.place_id}
    for key in normalized.required_ids:
        if key not in scheduled:
            issues.append(
                ValidationIssue(
                    code=IssueCode.HARD_CONSTRAINT_UNMET,
                    severity=Severity.BLOCKING,
                    message=f"Required place is not scheduled: {key}",
                    affected_ids=(key,),
                    suggested_action="Use an available alternative or revise the required place",
                )
            )
    interests = {interest for key in scheduled for interest in catalog.get_place(key).interests}
    for preference in normalized.requirements.soft_preferences:
        issues.append(
            ValidationIssue(
                code=IssueCode.SOFT_PREFERENCE_GAP,
                severity=Severity.WARNING,
                message=(f"Free-text preference is not independently verified: {preference}")[:500],
                suggested_action="Use a structured constraint or confirm the preference manually",
            )
        )
    for interest in normalized.requirements.interests:
        if interest not in interests:
            issues.append(
                ValidationIssue(
                    code=IssueCode.SOFT_PREFERENCE_GAP,
                    severity=Severity.WARNING,
                    message=f"Requested interest is not covered: {interest.value}",
                    suggested_action="Expand supported candidates or allow more time",
                )
            )
    report = review_schedule(
        normalized.requirements,
        days,
        catalog,
        cost_lines=costs,
        transition_buffer_minutes=buffer,
        constraint_coverage=constraint_coverage(normalized, days, catalog),
        additional_issues=tuple(issues),
    )
    actions = {
        IssueCode.KNOWN_CLOSURE: "Choose another date or an open supported alternative",
        IssueCode.UNSUPPORTED_ROUTE: "Choose a connected cluster or permit another supported mode",
        IssueCode.BUDGET_EXCEEDED: "Choose cheaper supported stays, meal allowances or attractions",
        IssueCode.EVIDENCE_GAP: (
            "Confirm the provisional estimate or obtain applicable primary evidence"
        ),
        IssueCode.HARD_CONSTRAINT_UNMET: "Provide a verifiable constraint or revise it",
    }
    enriched = tuple(
        issue
        if issue.suggested_action
        else issue.model_copy(
            update={
                "suggested_action": actions.get(
                    issue.code, "Adjust the affected schedule or obtain the missing evidence"
                )
            }
        )
        for issue in report.issues
    )
    return budget, report.model_copy(update={"issues": enriched})
