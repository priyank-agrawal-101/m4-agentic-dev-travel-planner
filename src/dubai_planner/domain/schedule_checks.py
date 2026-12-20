"""Evidence, availability, and applicable stop-price checks."""

from datetime import date, time

from dubai_planner.domain.catalog import Place
from dubai_planner.domain.common import CostBasis, CostCategory
from dubai_planner.domain.errors import RecordNotFoundError
from dubai_planner.domain.evidence import (
    EvidenceKind,
    EvidenceMetadata,
    EvidenceReviewStatus,
    FreshnessStatus,
)
from dubai_planner.domain.itinerary import CostLine, ScheduledStop, StopRole
from dubai_planner.domain.ports import ReviewCatalog
from dubai_planner.domain.requirements import TravelRequirements
from dubai_planner.domain.review import IssueCode, Severity, ValidationIssue


def _minutes(value: time) -> float:
    return value.hour * 60 + value.minute + value.second / 60


def _issue(code: IssueCode, message: str, *ids: str, warning: bool = False) -> ValidationIssue:
    return ValidationIssue(
        code=code,
        severity=Severity.WARNING if warning else Severity.BLOCKING,
        message=message[:500],
        affected_ids=ids,
    )


def _evidence_issues(
    evidence: EvidenceMetadata,
    owner: str,
    catalog: ReviewCatalog,
) -> list[ValidationIssue]:
    issues = []
    usable = (
        evidence.review_status != EvidenceReviewStatus.UNVERIFIED
        and evidence.last_reviewed_at is not None
    )
    if evidence.kind in (EvidenceKind.PRIMARY_SOURCE, EvidenceKind.API_DERIVED):
        usable = usable and bool(evidence.source_ids) and evidence.retrieved_at is not None
    else:
        usable = usable and bool(evidence.estimate_method) and bool(evidence.assumptions)
    for source_id in evidence.source_ids:
        try:
            source = catalog.get_source(source_id)
            usable = (
                usable and source.retrieved_at is not None and bool(source.license_or_usage_note)
            )
        except RecordNotFoundError:
            usable = False
    if not usable:
        issues.append(
            _issue(IssueCode.EVIDENCE_GAP, "Evidence or supported estimate is missing", owner)
        )
    if evidence.freshness == FreshnessStatus.STALE:
        issues.append(
            _issue(IssueCode.STALE_EVIDENCE, "Evidence needs a fresh review", owner, warning=True)
        )
    if evidence.review_status == EvidenceReviewStatus.PROVISIONAL:
        issues.append(
            _issue(
                IssueCode.EVIDENCE_GAP,
                "Provisional planning estimate; confirm before travel",
                owner,
                warning=True,
            )
        )
    return issues


def _hours_issues(
    place: Place, stop: ScheduledStop, day_date: date | None
) -> list[ValidationIssue]:
    hours = place.opening_hours
    if hours is None:
        return [
            _issue(IssueCode.UNKNOWN_HOURS, "Opening hours are unknown", stop.stop_id, warning=True)
        ]
    if day_date:
        for exception in hours.date_exceptions:
            if exception.start_date <= day_date <= exception.end_date:
                if exception.closed:
                    return [_issue(IssueCode.KNOWN_CLOSURE, exception.reason, stop.stop_id)]
                if exception.window and (
                    stop.start < exception.window.start or stop.end > exception.window.end
                ):
                    return [
                        _issue(
                            IssueCode.KNOWN_CLOSURE,
                            "Stop is outside date-specific opening hours",
                            stop.stop_id,
                        )
                    ]
                return []
        windows = tuple(w for w in hours.weekly if w.weekday == day_date.weekday())
    else:
        windows = hours.weekly
    if not any(w.start <= stop.start and stop.end <= w.end for w in windows):
        return [
            _issue(IssueCode.KNOWN_CLOSURE, "Stop is outside known operating windows", stop.stop_id)
        ]
    if day_date is None:
        return [
            _issue(
                IssueCode.UNKNOWN_HOURS,
                "Undated trip: weekday and closure exceptions cannot be confirmed",
                stop.stop_id,
                warning=True,
            )
        ]
    return []


def _stop_issues(
    stop: ScheduledStop,
    day_date: date | None,
    catalog: ReviewCatalog,
    cost_index: dict[str, CostLine],
    requirements: TravelRequirements,
) -> tuple[list[ValidationIssue], Place | None]:
    issues: list[ValidationIssue] = []
    if stop.area_id and not catalog.area_exists(stop.area_id):
        issues.append(
            _issue(
                IssueCode.UNSUPPORTED_PLACE,
                "Scheduled area is unsupported",
                stop.stop_id,
                stop.area_id,
            )
        )
    for cost_id in stop.cost_line_ids:
        if cost_id not in cost_index:
            issues.append(
                _issue(
                    IssueCode.MISSING_COST_BASIS,
                    "Stop references a missing cost line",
                    stop.stop_id,
                    cost_id,
                )
            )
    if stop.place_id is None:
        if stop.role == StopRole.MEAL and not any(
            (line := cost_index.get(cost_id)) is not None
            and line.category == CostCategory.FOOD
            and line.basis in (CostBasis.PER_MEAL, CostBasis.PER_PERSON, CostBasis.PER_GROUP)
            for cost_id in stop.cost_line_ids
        ):
            issues.append(
                _issue(
                    IssueCode.MISSING_COST_BASIS,
                    "Meal needs a supported food allowance with an applicable unit",
                    stop.stop_id,
                )
            )
        return issues, None
    try:
        place = catalog.get_place(stop.place_id)
    except RecordNotFoundError:
        return [
            *issues,
            _issue(
                IssueCode.UNSUPPORTED_PLACE,
                "Place is absent or excluded from the active catalog",
                stop.stop_id,
                stop.place_id,
            ),
        ], None
    issues.extend(_evidence_issues(place.evidence, stop.stop_id, catalog))
    if stop.area_id and stop.area_id != place.area_id:
        issues.append(
            _issue(
                IssueCode.UNSUPPORTED_PLACE,
                "Stop area conflicts with its catalog place",
                stop.stop_id,
            )
        )
    issues.extend(_hours_issues(place, stop, day_date))
    if place.opening_hours:
        issues.extend(_evidence_issues(place.opening_hours.evidence, stop.stop_id, catalog))
        if day_date:
            for exception in place.opening_hours.date_exceptions:
                if exception.start_date <= day_date <= exception.end_date:
                    issues.extend(_evidence_issues(exception.evidence, stop.stop_id, catalog))
    if (
        place.visit_duration_minutes
        and _minutes(stop.end) - _minutes(stop.start) < place.visit_duration_minutes.low
    ):
        issues.append(
            _issue(
                IssueCode.DAY_WINDOW_EXCEEDED,
                "Visit duration is shorter than the supported minimum",
                stop.stop_id,
            )
        )
    applicable_prices = []
    for price_id in place.price_ids:
        try:
            price = catalog.get_price(price_id)
        except RecordNotFoundError:
            issues.append(
                _issue(
                    IssueCode.MISSING_COST_BASIS,
                    "Place price cannot be resolved",
                    stop.stop_id,
                    price_id,
                )
            )
            continue
        applicability = price.applicability
        if (
            day_date
            and applicability
            and (
                (applicability.valid_from and day_date < applicability.valid_from)
                or (applicability.valid_to and day_date > applicability.valid_to)
            )
        ):
            continue
        applicable_prices.append(price)
    if not applicable_prices:
        issues.append(
            _issue(
                IssueCode.PRICE_NOT_APPLICABLE,
                "No applicable supported price for the stop",
                stop.stop_id,
            )
        )
    paid = any(p.amount.high > 0 for p in applicable_prices)
    if paid and not stop.cost_line_ids:
        issues.append(
            _issue(IssueCode.MISSING_COST_BASIS, "Paid stop is missing its cost", stop.stop_id)
        )
    if (
        paid
        and stop.cost_line_ids
        and not any(
            line.unit_price == price.amount
            and line.basis == price.basis
            and line.evidence == price.evidence
            and line.quantity
            >= (
                requirements.travelers
                if price.basis in (CostBasis.PER_PERSON, CostBasis.PER_MEAL)
                else 1
            )
            for price in applicable_prices
            for cost_id in stop.cost_line_ids
            if (line := cost_index.get(cost_id)) is not None
        )
    ):
        issues.append(
            _issue(
                IssueCode.MISSING_COST_BASIS,
                "Stop costs do not match its applicable party price",
                stop.stop_id,
            )
        )
    for price in applicable_prices:
        issues.extend(_evidence_issues(price.evidence, stop.stop_id, catalog))
    return issues, place
