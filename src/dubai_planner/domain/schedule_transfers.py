"""Directional route, transfer-buffer, and fare checks."""

from dubai_planner.domain.catalog import Place
from dubai_planner.domain.common import CostBasis
from dubai_planner.domain.errors import RecordNotFoundError
from dubai_planner.domain.evidence import EvidenceKind
from dubai_planner.domain.itinerary import CostLine, DayPlan
from dubai_planner.domain.ports import ReviewCatalog
from dubai_planner.domain.review import IssueCode, ValidationIssue
from dubai_planner.domain.schedule_checks import _evidence_issues, _issue, _minutes


def _transfer_issues(
    day: DayPlan,
    places: dict[str, Place],
    catalog: ReviewCatalog,
    buffer_minutes: int,
    cost_index: dict[str, CostLine],
    travelers: int,
) -> list[ValidationIssue]:
    issues = []
    stops = {s.stop_id: s for s in day.stops}
    ordered = sorted(day.stops, key=lambda s: s.start)
    pairs = {(a.stop_id, b.stop_id) for a, b in zip(ordered, ordered[1:], strict=False)}
    seen_pairs: set[tuple[str, str]] = set()
    for leg in day.transit_legs:
        pair = (leg.origin_stop_id, leg.destination_stop_id)
        if pair not in pairs or pair in seen_pairs:
            issues.append(
                _issue(
                    IssueCode.UNSUPPORTED_ROUTE,
                    "Transit leg must connect consecutive stops once",
                    leg.leg_id,
                )
            )
        seen_pairs.add(pair)
        origin, destination = stops.get(leg.origin_stop_id), stops.get(leg.destination_stop_id)
        if origin is None or destination is None:
            issues.append(
                _issue(IssueCode.UNSUPPORTED_ROUTE, "Transit endpoints do not resolve", leg.leg_id)
            )
            continue
        source_place, target_place = places.get(origin.stop_id), places.get(destination.stop_id)
        source_locations = (
            (source_place.place_id, source_place.area_id) if source_place else (origin.area_id,)
        )
        target_locations = (
            (target_place.place_id, target_place.area_id)
            if target_place
            else (destination.area_id,)
        )
        if (
            leg.estimate.origin_id not in source_locations
            or leg.estimate.destination_id not in target_locations
        ):
            issues.append(
                _issue(
                    IssueCode.UNSUPPORTED_ROUTE,
                    "Route does not match the scheduled locations",
                    leg.leg_id,
                )
            )
        try:
            canonical = catalog.estimate(
                leg.estimate.origin_id, leg.estimate.destination_id, leg.estimate.mode
            )
            if canonical.model_dump(mode="json") != leg.estimate.model_dump(mode="json"):
                issues.append(
                    _issue(
                        IssueCode.UNSUPPORTED_ROUTE,
                        "Route differs from the pinned estimate",
                        leg.leg_id,
                    )
                )
        except RecordNotFoundError:
            issues.append(
                _issue(
                    IssueCode.UNSUPPORTED_ROUTE,
                    "Route is unsupported by the pinned catalog",
                    leg.leg_id,
                )
            )
        duration = leg.estimate.duration_minutes.high
        if (
            _minutes(leg.end) - _minutes(leg.start) < duration
            or _minutes(destination.start) - _minutes(origin.end) < duration + buffer_minutes
            or leg.start < origin.end
            or leg.end > destination.start
        ):
            issues.append(
                _issue(
                    IssueCode.TRANSFER_TOO_SHORT,
                    "Transfer needs the high duration plus the transition buffer",
                    leg.leg_id,
                    origin.stop_id,
                    destination.stop_id,
                )
            )
        issues.extend(_evidence_issues(leg.estimate.evidence, leg.leg_id, catalog))
        if leg.estimate.evidence.kind == EvidenceKind.CURATED_ESTIMATE:
            issues.append(
                _issue(
                    IssueCode.ESTIMATED_ROUTE,
                    "Travel duration is an estimate, not live routing",
                    leg.leg_id,
                    warning=True,
                )
            )
        if leg.estimate.price:
            price = leg.estimate.price
            capacity = (
                price.applicability.max_travelers_per_vehicle if price.applicability else None
            )
            minimum_quantity = (
                travelers
                if price.basis == CostBasis.PER_PERSON
                else (travelers + capacity - 1) // capacity
                if capacity
                else 1
            )
            if not any(
                (line := cost_index.get(cost_id)) is not None
                and line.unit_price == price.amount
                and line.basis == price.basis
                and line.evidence == price.evidence
                and line.quantity >= minimum_quantity
                for cost_id in leg.cost_line_ids
            ):
                issues.append(
                    _issue(
                        IssueCode.MISSING_COST_BASIS,
                        "Paid transit leg needs its supported cost",
                        leg.leg_id,
                    )
                )
        for cost_id in leg.cost_line_ids:
            if cost_id not in cost_index:
                issues.append(
                    _issue(
                        IssueCode.MISSING_COST_BASIS,
                        "Transit references a missing cost",
                        leg.leg_id,
                        cost_id,
                    )
                )
    for origin, destination in zip(ordered, ordered[1:], strict=False):
        origin_location = origin.place_id or origin.area_id
        destination_location = destination.place_id or destination.area_id
        if (
            origin_location
            and destination_location
            and origin_location != destination_location
            and (origin.stop_id, destination.stop_id) not in seen_pairs
        ):
            issues.append(
                _issue(
                    IssueCode.UNSUPPORTED_ROUTE,
                    "Consecutive locations need a supported transit leg",
                    origin.stop_id,
                    destination.stop_id,
                )
            )
    return issues
