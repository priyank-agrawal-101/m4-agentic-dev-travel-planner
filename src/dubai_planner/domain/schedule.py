"""Pure schedule review using only a pinned, read-only catalog."""

from datetime import timedelta

from dubai_planner.domain.common import DomainModel, Identifier, NonEmpty
from dubai_planner.domain.itinerary import CostLine, DayPlan, ScheduledStop, StopRole, TransitLeg
from dubai_planner.domain.ports import ReviewCatalog
from dubai_planner.domain.requirements import TravelRequirements
from dubai_planner.domain.review import IssueCode, ReviewReport, Severity, ValidationIssue
from dubai_planner.domain.schedule_checks import _evidence_issues, _issue, _stop_issues
from dubai_planner.domain.schedule_transfers import _transfer_issues


class ConstraintCoverage(DomainModel):
    constraint: NonEmpty
    satisfied: bool
    affected_stop_ids: tuple[Identifier, ...] = ()
    explanation: NonEmpty


def review_schedule(
    requirements: TravelRequirements,
    days: tuple[DayPlan, ...],
    catalog: ReviewCatalog,
    *,
    cost_lines: tuple[CostLine, ...] = (),
    transition_buffer_minutes: int = 15,
    constraint_coverage: tuple[ConstraintCoverage, ...] = (),
    additional_issues: tuple[ValidationIssue, ...] = (),
) -> ReviewReport:
    if type(transition_buffer_minutes) is not int or transition_buffer_minutes < 0:
        raise ValueError("Transition buffer must be a non-negative integer")
    issues = list(additional_issues)
    if sorted(d.day for d in days) != list(range(1, requirements.duration_days + 1)) or any(
        not d.stops for d in days
    ):
        issues.append(
            _issue(
                IssueCode.DAY_COUNT_INVALID,
                "Days must cover the requested duration with nonempty schedules",
            )
        )
    cost_index = {line.cost_line_id: line for line in cost_lines}
    if len(cost_index) != len(cost_lines):
        issues.append(_issue(IssueCode.COST_TOTAL_MISMATCH, "Cost IDs must be unique"))
    for line in cost_lines:
        issues.extend(_evidence_issues(line.evidence, line.cost_line_id, catalog))
    seen_ids: set[str] = set()
    seen_attractions: set[str] = set()
    all_stop_ids: set[str] = set()
    used_cost_ids: set[str] = set()
    for day in days:
        day_date = day.date
        expected = (
            requirements.start_date + timedelta(days=day.day - 1)
            if requirements.start_date
            else requirements.end_date - timedelta(days=requirements.duration_days - day.day)
            if requirements.end_date
            else None
        )
        if expected and day_date and day_date != expected:
            issues.append(
                _issue(IssueCode.DAY_COUNT_INVALID, "Day date conflicts with travel dates")
            )
        day_date = day_date or expected
        start, end = day.available_window.start, day.available_window.end
        if day.day == 1 and requirements.arrival_time:
            start = max(start, requirements.arrival_time)
        if day.day == requirements.duration_days and requirements.departure_time:
            end = min(end, requirements.departure_time)
        events: list[ScheduledStop | TransitLeg] = sorted(
            (*day.stops, *day.transit_legs), key=lambda event: event.start
        )
        for event in events:
            event_id = event.stop_id if isinstance(event, ScheduledStop) else event.leg_id
            if event_id in seen_ids:
                issues.append(
                    _issue(IssueCode.DUPLICATE_ACTIVITY, "Schedule IDs must be unique", event_id)
                )
            seen_ids.add(event_id)
            for cost_id in event.cost_line_ids:
                if cost_id in used_cost_ids:
                    issues.append(
                        _issue(
                            IssueCode.COST_TOTAL_MISMATCH,
                            "A cost line is reused by multiple scheduled events",
                            event_id,
                            cost_id,
                        )
                    )
                used_cost_ids.add(cost_id)
            if event.start < start or event.end > end:
                issues.append(
                    _issue(
                        IssueCode.DAY_WINDOW_EXCEEDED,
                        "Event is outside the available day window",
                        event_id,
                    )
                )
        for first, second in zip(events, events[1:], strict=False):
            if first.end > second.start:
                first_id = first.stop_id if isinstance(first, ScheduledStop) else first.leg_id
                second_id = second.stop_id if isinstance(second, ScheduledStop) else second.leg_id
                issues.append(
                    _issue(IssueCode.TIME_OVERLAP, "Scheduled events overlap", first_id, second_id)
                )
        places = {}
        for stop in day.stops:
            all_stop_ids.add(stop.stop_id)
            stop_issues, place = _stop_issues(stop, day_date, catalog, cost_index, requirements)
            issues.extend(stop_issues)
            if place:
                places[stop.stop_id] = place
            if stop.role == StopRole.ATTRACTION and stop.place_id:
                if stop.place_id in seen_attractions:
                    issues.append(
                        _issue(
                            IssueCode.DUPLICATE_ACTIVITY,
                            "Attraction is repeated across the itinerary",
                            stop.stop_id,
                            stop.place_id,
                        )
                    )
                seen_attractions.add(stop.place_id)
        issues.extend(
            _transfer_issues(
                day, places, catalog, transition_buffer_minutes, cost_index, requirements.travelers
            )
        )
    for constraint in requirements.hard_constraints:
        matches = tuple(c for c in constraint_coverage if c.constraint == constraint)
        if (
            len(matches) != 1
            or not matches[0].satisfied
            or not matches[0].affected_stop_ids
            or not set(matches[0].affected_stop_ids).issubset(all_stop_ids)
        ):
            issues.append(
                _issue(
                    IssueCode.HARD_CONSTRAINT_UNMET,
                    f"Hard constraint lacks explicit supported coverage: {constraint}",
                )
            )
    return ReviewReport(
        passed=not any(i.severity == Severity.BLOCKING for i in issues),
        issues=tuple(issues),
        checks_performed=(
            "day_count",
            "day_window",
            "overlap",
            "transfers",
            "availability",
            "prices",
            "evidence",
            "duplicates",
            "hard_constraints",
        ),
    )
