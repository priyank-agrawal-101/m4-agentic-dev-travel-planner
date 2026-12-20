"""Construct complete days from supported candidates and transactional insertions."""

from dubai_planner.domain.catalog import Place
from dubai_planner.domain.common import LocalTimeWindow
from dubai_planner.domain.errors import RecordNotFoundError
from dubai_planner.domain.itinerary import CostLine, DayPlan, StopRole
from dubai_planner.domain.review import IssueCode, Severity, ValidationIssue
from dubai_planner.services.day_builder import DayBuilder, local_time, minutes, opening_start
from dubai_planner.services.requirements import NormalizedRequirements
from dubai_planner.services.routing import PlanningCatalog
from dubai_planner.services.selection import applicable_price


def construct_day(
    catalog: PlanningCatalog,
    normalized: NormalizedRequirements,
    day: int,
    group: tuple[Place, ...],
    base_area: str,
    buffer: int,
    *,
    restaurant: Place | None = None,
    economical: bool = False,
) -> tuple[DayPlan, tuple[CostLine, ...], tuple[ValidationIssue, ...]]:
    req = normalized.requirements
    start = (
        max(7 * 60 + 30, minutes(req.arrival_time))
        if day == 1 and req.arrival_time
        else 7 * 60 + 30
    )
    end = (
        min(21 * 60 + 30, minutes(req.departure_time))
        if day == req.duration_days and req.departure_time
        else 21 * 60 + 30
    )
    if start >= end:
        issue = ValidationIssue(
            code=IssueCode.DAY_WINDOW_EXCEEDED,
            severity=Severity.BLOCKING,
            message="Arrival/departure leaves no usable day window",
            affected_ids=(f"day.{day}",),
        )
        return (
            DayPlan(day=day, theme="No usable travel window", date=normalized.dates[day - 1]),
            (),
            (issue,),
        )
    builder = DayBuilder(catalog, normalized, day, base_area, buffer, start, end)
    builder.append(
        "Accommodation area departure" if normalized.nights else "Day-trip starting area",
        StopRole.REST,
        base_area,
        5,
    )
    breakfast = builder.meal("breakfast", economical=economical)
    lunch = False
    ordered = sorted(
        group,
        key=lambda p: (
            min((minutes(w.start) for w in p.opening_hours.weekly), default=0)
            if p.opening_hours
            else 0,
            sum(minutes(w.end) - minutes(w.start) for w in p.opening_hours.weekly)
            if p.opening_hours
            else 10_000,
        ),
    )
    for place in ordered:
        duration = place.visit_duration_minutes.high if place.visit_duration_minutes else 60
        opened = opening_start(place, normalized.dates[day - 1], builder.clock, duration)
        if not lunch and max(builder.clock, opened or builder.clock) + duration + 60 > 13 * 60:
            lunch = builder.meal("lunch", economical=economical)
            if lunch:
                builder.append(
                    "Rest after lunch", StopRole.REST, catalog.area(builder.location), 20
                )
        try:
            price = applicable_price(catalog, place, normalized.dates[day - 1])
        except RecordNotFoundError:
            continue
        builder.append(
            place.name,
            StopRole.ATTRACTION,
            place.place_id,
            duration,
            price=price,
            place=place,
            latest=end - 100,
        )
    if not lunch:
        lunch = builder.meal("lunch", economical=economical)
        if lunch:
            builder.append("Rest after lunch", StopRole.REST, catalog.area(builder.location), 20)
    checkpoint = (len(builder.stops), len(builder.legs), len(builder.costs))
    dinner = (
        builder.meal("dinner", restaurant=restaurant, economical=economical)
        if restaurant
        else False
    )
    returned = False
    if dinner:
        returned = builder.append(
            "Return to accommodation area" if normalized.nights else "Day-trip finishing area",
            StopRole.REST,
            base_area,
            5,
        )
        if not returned:
            del builder.stops[checkpoint[0] :]
            del builder.legs[checkpoint[1] :]
            del builder.costs[checkpoint[2] :]
            dinner = False
    if not dinner:
        returned = builder.append(
            "Return to accommodation area" if normalized.nights else "Day-trip finishing area",
            StopRole.REST,
            base_area,
            5,
        )
        dinner = builder.meal("dinner", economical=economical)
        if returned and dinner:
            builder.append("Rest at finishing area", StopRole.REST, base_area, 5)
    for label, okay in (
        ("breakfast", breakfast),
        ("lunch", lunch),
        ("dinner", dinner),
        ("return to starting area", returned),
    ):
        if not okay:
            builder.issues.append(
                ValidationIssue(
                    code=IssueCode.DAY_WINDOW_EXCEEDED,
                    severity=Severity.BLOCKING,
                    message=f"Cannot fit {label} with supported travel times",
                    affected_ids=(f"day.{day}",),
                    suggested_action="Widen the window or choose closer supported activities",
                )
            )
    if not any(stop.role == StopRole.ATTRACTION for stop in builder.stops):
        builder.issues.append(
            ValidationIssue(
                code=IssueCode.DAY_COUNT_INVALID,
                severity=Severity.BLOCKING,
                message="No supported attraction fits this day",
                affected_ids=(f"day.{day}",),
                suggested_action="Expand catalog coverage or reduce requested duration",
            )
        )
    return (
        DayPlan(
            day=day,
            theme=group[0].area_id.replace("_", " ").title()
            if group
            else "Insufficient supported activities",
            date=normalized.dates[day - 1],
            available_window=LocalTimeWindow(start=local_time(start), end=local_time(end)),
            stops=tuple(builder.stops),
            transit_legs=tuple(builder.legs),
            notes=(
                (
                    "Meal allowances use a dated Al Fanar menu reference; generic vendor"
                    " locations are estimates."
                ),
            ),
        ),
        tuple(builder.costs),
        tuple(builder.issues),
    )
