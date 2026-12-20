from dataclasses import replace
from datetime import date, time
from pathlib import Path
from types import MappingProxyType

import pytest

from dubai_planner.adapters.json_catalog import CatalogSnapshot, JsonCatalog
from dubai_planner.domain.budget import make_cost_line
from dubai_planner.domain.catalog import DateException, PriceApplicability
from dubai_planner.domain.common import CostCategory, TransportMode
from dubai_planner.domain.itinerary import DayPlan, ScheduledStop, StopRole, TransitLeg
from dubai_planner.domain.requirements import TravelRequirements
from dubai_planner.domain.review import IssueCode, ReviewReport, Severity
from dubai_planner.domain.schedule import ConstraintCoverage, review_schedule


@pytest.fixture
def catalog() -> CatalogSnapshot:
    return JsonCatalog.load(Path(__file__).resolve().parents[1] / "data/curated")


def stop(
    place_id: str, start: time, end: time, *, stop_id: str = "s1", costs: tuple[str, ...] = ()
) -> ScheduledStop:
    return ScheduledStop(
        stop_id=stop_id,
        place_id=place_id,
        name=place_id,
        role=StopRole.ATTRACTION,
        start=start,
        end=end,
        cost_line_ids=costs,
    )


def codes(report: ReviewReport) -> set[IssueCode]:
    return {issue.code for issue in report.issues if issue.severity == Severity.BLOCKING}


def requirements(**updates: object) -> TravelRequirements:
    return TravelRequirements.model_validate(
        {"duration_days": 1, "total_budget_aed": "500", "start_date": "2026-12-20", **updates}
    )


def beach_day(catalog: CatalogSnapshot) -> DayPlan:
    first = stop("kite_beach", time(9), time(10))
    second = stop("sunset_beach", time(12), time(13), stop_id="s2")
    return DayPlan(
        day=1,
        theme="Coast",
        stops=(first, second),
        transit_legs=(
            TransitLeg(
                leg_id="walk",
                origin_stop_id="s1",
                destination_stop_id="s2",
                start=time(10),
                end=time(10, 40),
                estimate=catalog.estimate("kite_beach", "sunset_beach", TransportMode.WALKING),
            ),
        ),
    )


def test_supported_schedule_passes_with_visible_estimate_warnings(catalog: CatalogSnapshot) -> None:
    report = review_schedule(requirements(), (beach_day(catalog),), catalog)
    assert report.passed
    assert IssueCode.ESTIMATED_ROUTE in {issue.code for issue in report.issues}
    assert all(issue.severity == Severity.WARNING for issue in report.issues)


def test_overlap_and_inadequate_transfer_are_blocking(catalog: CatalogSnapshot) -> None:
    day = beach_day(catalog)
    changed = day.model_copy(
        update={"stops": (day.stops[0], stop("sunset_beach", time(9, 30), time(11), stop_id="s2"))}
    )
    report = review_schedule(requirements(), (changed,), catalog)
    assert {IssueCode.TIME_OVERLAP, IssueCode.TRANSFER_TOO_SHORT}.issubset(codes(report))


def test_transition_buffer_is_additional_to_route_high_estimate(catalog: CatalogSnapshot) -> None:
    day = beach_day(catalog)
    changed = day.model_copy(
        update={"stops": (day.stops[0], stop("sunset_beach", time(10, 45), time(12), stop_id="s2"))}
    )
    assert IssueCode.TRANSFER_TOO_SHORT in codes(
        review_schedule(requirements(), (changed,), catalog)
    )
    assert review_schedule(requirements(), (changed,), catalog, transition_buffer_minutes=5).passed


def test_missing_route_is_not_zero_travel_time(catalog: CatalogSnapshot) -> None:
    day = beach_day(catalog).model_copy(update={"transit_legs": ()})
    assert IssueCode.UNSUPPORTED_ROUTE in codes(review_schedule(requirements(), (day,), catalog))


def test_altered_route_or_reversed_endpoints_is_rejected(catalog: CatalogSnapshot) -> None:
    day = beach_day(catalog)
    route = catalog.estimate("sunset_beach", "kite_beach", TransportMode.WALKING)
    leg = day.transit_legs[0].model_copy(update={"estimate": route})
    assert IssueCode.UNSUPPORTED_ROUTE in codes(
        review_schedule(requirements(), (day.model_copy(update={"transit_legs": (leg,)}),), catalog)
    )


@pytest.mark.parametrize("place_id", ["invented", "museum_future", "dubai_frame"])
def test_unsupported_or_excluded_places_block(catalog: CatalogSnapshot, place_id: str) -> None:
    day = DayPlan(day=1, theme="Unsupported", stops=(stop(place_id, time(9), time(10)),))
    assert IssueCode.UNSUPPORTED_PLACE in codes(review_schedule(requirements(), (day,), catalog))


def test_known_friday_mosque_closure_is_checked(catalog: CatalogSnapshot) -> None:
    price = catalog.get_price("entry_mosque")
    cost = make_cost_line(
        price,
        cost_line_id="mosque-cost",
        category=CostCategory.ACTIVITIES,
        description="Mosque public visit",
    )
    day = DayPlan(
        day=1,
        theme="Culture",
        stops=(stop("mosque", time(10), time(11, 15), costs=("mosque-cost",)),),
    )
    assert IssueCode.KNOWN_CLOSURE in codes(
        review_schedule(requirements(start_date="2026-12-25"), (day,), catalog, cost_lines=(cost,))
    )
    assert review_schedule(requirements(), (day,), catalog, cost_lines=(cost,)).passed


def test_structured_closure_exception_overrides_weekly_hours(catalog: CatalogSnapshot) -> None:
    place = catalog.places["kite_beach"]
    assert place.opening_hours is not None
    exception = DateException(
        start_date=date(2026, 12, 20),
        end_date=date(2026, 12, 20),
        reason="Controlled fixture: closure notice",
        evidence=place.evidence,
    )
    hours = place.opening_hours.model_copy(update={"date_exceptions": (exception,)})
    modified = replace(
        catalog,
        places=MappingProxyType(
            {**catalog.places, "kite_beach": place.model_copy(update={"opening_hours": hours})}
        ),
    )
    assert IssueCode.KNOWN_CLOSURE in codes(
        review_schedule(requirements(), (beach_day(catalog),), modified)
    )


def test_open_date_exception_can_supply_a_different_window(catalog: CatalogSnapshot) -> None:
    place = catalog.places["kite_beach"]
    assert place.opening_hours is not None
    from dubai_planner.domain.common import LocalTimeWindow

    exception = DateException(
        start_date=date(2026, 12, 20),
        end_date=date(2026, 12, 20),
        closed=False,
        window=LocalTimeWindow(start=time(8), end=time(14)),
        reason="Controlled fixture: extended opening",
        evidence=place.evidence,
    )
    modified = replace(
        catalog,
        places=MappingProxyType(
            {
                **catalog.places,
                "kite_beach": place.model_copy(
                    update={
                        "opening_hours": place.opening_hours.model_copy(
                            update={"date_exceptions": (exception,)}
                        )
                    }
                ),
            }
        ),
    )
    assert review_schedule(requirements(), (beach_day(catalog),), modified).passed


def test_undated_hours_are_visible_uncertainty(catalog: CatalogSnapshot) -> None:
    report = review_schedule(requirements(start_date=None), (beach_day(catalog),), catalog)
    assert report.passed
    assert IssueCode.UNKNOWN_HOURS in {issue.code for issue in report.issues}


def test_arrival_departure_and_day_count_are_enforced(catalog: CatalogSnapshot) -> None:
    day = beach_day(catalog)
    assert IssueCode.DAY_WINDOW_EXCEEDED in codes(
        review_schedule(requirements(arrival_time="11:00", departure_time="12:00"), (day,), catalog)
    )
    assert IssueCode.DAY_COUNT_INVALID in codes(
        review_schedule(requirements(duration_days=2), (day,), catalog)
    )
    assert IssueCode.DAY_COUNT_INVALID in codes(review_schedule(requirements(), (), catalog))


def test_duplicate_attractions_across_days_block(catalog: CatalogSnapshot) -> None:
    first = DayPlan(day=1, theme="Coast", stops=(stop("kite_beach", time(9), time(10)),))
    second = DayPlan(
        day=2, theme="Coast", stops=(stop("kite_beach", time(9), time(10), stop_id="s2"),)
    )
    assert IssueCode.DUPLICATE_ACTIVITY in codes(
        review_schedule(requirements(duration_days=2), (first, second), catalog)
    )


def test_missing_paid_stop_cost_and_insufficient_party_quantity_block(
    catalog: CatalogSnapshot,
) -> None:
    day = DayPlan(day=1, theme="Museum", stops=(stop("etihad", time(10), time(12)),))
    assert IssueCode.MISSING_COST_BASIS in codes(review_schedule(requirements(), (day,), catalog))
    cost = make_cost_line(
        catalog.get_price("entry_etihad"),
        cost_line_id="ticket",
        category=CostCategory.ACTIVITIES,
        description="One ticket",
    )
    day = day.model_copy(
        update={"stops": (day.stops[0].model_copy(update={"cost_line_ids": ("ticket",)}),)}
    )
    assert IssueCode.MISSING_COST_BASIS in codes(
        review_schedule(requirements(travelers=3), (day,), catalog, cost_lines=(cost,))
    )


def test_expired_price_cannot_be_used(catalog: CatalogSnapshot) -> None:
    price = catalog.prices["entry_kite_beach"]
    expired = price.model_copy(
        update={
            "applicability": PriceApplicability(
                product="Controlled expired product", valid_to=date(2026, 12, 19)
            )
        }
    )
    modified = replace(
        catalog, prices=MappingProxyType({**catalog.prices, price.price_id: expired})
    )
    assert IssueCode.PRICE_NOT_APPLICABLE in codes(
        review_schedule(requirements(), (beach_day(catalog),), modified)
    )


def test_missing_source_evidence_cannot_pass(catalog: CatalogSnapshot) -> None:
    modified = replace(catalog, sources=MappingProxyType({}))
    assert IssueCode.EVIDENCE_GAP in codes(
        review_schedule(requirements(), (beach_day(catalog),), modified)
    )


def test_hard_constraint_needs_explicit_coverage_of_real_stops(catalog: CatalogSnapshot) -> None:
    req = requirements(hard_constraints=["Include beach time"])
    day = beach_day(catalog)
    assert IssueCode.HARD_CONSTRAINT_UNMET in codes(review_schedule(req, (day,), catalog))
    coverage = ConstraintCoverage(
        constraint="Include beach time",
        satisfied=True,
        affected_stop_ids=("s1",),
        explanation="Kite Beach hour is scheduled",
    )
    assert review_schedule(req, (day,), catalog, constraint_coverage=(coverage,)).passed
    fake = coverage.model_copy(update={"affected_stop_ids": ("invented-stop",)})
    assert IssueCode.HARD_CONSTRAINT_UNMET in codes(
        review_schedule(req, (day,), catalog, constraint_coverage=(fake,))
    )


def test_unknown_hours_warn_instead_of_becoming_verified(catalog: CatalogSnapshot) -> None:
    place = catalog.places["kite_beach"].model_copy(update={"opening_hours": None})
    modified = replace(catalog, places=MappingProxyType({**catalog.places, place.place_id: place}))
    report = review_schedule(requirements(), (beach_day(catalog),), modified)
    assert report.passed
    assert any(
        i.code == IssueCode.UNKNOWN_HOURS and i.severity == Severity.WARNING for i in report.issues
    )


def test_day_dates_cannot_conflict_with_requirements(catalog: CatalogSnapshot) -> None:
    day = beach_day(catalog).model_copy(update={"date": date(2026, 12, 21)})
    assert IssueCode.DAY_COUNT_INVALID in codes(review_schedule(requirements(), (day,), catalog))


def test_meal_cannot_reuse_an_activity_cost_as_its_allowance(catalog: CatalogSnapshot) -> None:
    cost = make_cost_line(
        catalog.get_price("entry_etihad"),
        cost_line_id="wrong-category",
        category=CostCategory.ACTIVITIES,
        description="Museum ticket",
    )
    meal = ScheduledStop(
        stop_id="meal",
        name="Lunch",
        role=StopRole.MEAL,
        start=time(12),
        end=time(13),
        cost_line_ids=(cost.cost_line_id,),
    )
    day = DayPlan(day=1, theme="Meal", stops=(meal,))
    assert IssueCode.MISSING_COST_BASIS in codes(
        review_schedule(requirements(), (day,), catalog, cost_lines=(cost,))
    )
