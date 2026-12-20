from dataclasses import replace
from datetime import date
from pathlib import Path
from uuid import uuid4

import pytest

from dubai_planner.adapters.json_catalog import CatalogSnapshot, JsonCatalog
from dubai_planner.domain.catalog import PriceApplicability
from dubai_planner.domain.common import CostCategory, PlanningStatus, TransportMode
from dubai_planner.domain.errors import RecordNotFoundError
from dubai_planner.domain.itinerary import StopRole
from dubai_planner.domain.requirements import TravelRequirements
from dubai_planner.domain.result import PlanningResult
from dubai_planner.domain.review import IssueCode, Severity
from dubai_planner.services.exports import export_json, export_markdown
from dubai_planner.services.planning import PlanningService
from dubai_planner.services.requirements import PlanningOptions, normalize_requirements
from dubai_planner.services.routing import PlanningCatalog
from dubai_planner.services.scheduling import DayBuilder
from dubai_planner.services.selection import ranked_places


@pytest.fixture
def snapshot() -> CatalogSnapshot:
    return JsonCatalog.load(Path(__file__).resolve().parents[1] / "data/curated")


def request(days: int = 4, budget: str = "5000", **updates: object) -> TravelRequirements:
    return TravelRequirements.model_validate(
        {
            "duration_days": days,
            "total_budget_aed": budget,
            "interests": ["culture", "local_food", "beaches"],
            "start_date": "2026-12-20",
            **updates,
        }
    )


def blockers(result: PlanningResult) -> set[IssueCode]:
    assert result.review
    return {issue.code for issue in result.review.issues if issue.severity == Severity.BLOCKING}


def test_four_day_service_builds_complete_grounded_itinerary(snapshot: CatalogSnapshot) -> None:
    identifier = uuid4()
    result = PlanningService(snapshot).plan(request(), run_id=identifier)
    assert result.run_id == identifier
    assert result.status == PlanningStatus.COMPLETED
    assert result.accommodation and result.accommodation.nights == 3
    assert result.budget and result.budget.planning_total_aed <= 5000
    assert tuple(day.day for day in result.days) == (1, 2, 3, 4)
    for day in result.days:
        assert sum(stop.role == StopRole.MEAL for stop in day.stops) == 3
        assert any(stop.role == StopRole.ATTRACTION for stop in day.stops)
        assert day.stops[0].area_id == result.accommodation.option.area_id
        assert day.stops[-1].area_id == result.accommodation.option.area_id
        assert day.transit_legs
        for stop in day.stops:
            if stop.place_id:
                snapshot.get_place(stop.place_id)
    assert not blockers(result)
    assert set(request().interests).issubset(
        {
            interest
            for day in result.days
            for stop in day.stops
            if stop.place_id
            for interest in snapshot.get_place(stop.place_id).interests
        }
    )
    assert (
        sum(category.amount.high for category in result.budget.categories)
        == result.budget.subtotal.high
    )


def test_costs_come_from_scheduled_meals_tickets_legs_and_stay(snapshot: CatalogSnapshot) -> None:
    result = PlanningService(snapshot).plan(request(travelers=2))
    assert result.budget
    costs = {line.cost_line_id: line for line in result.cost_lines}
    assert len(costs) == len(result.cost_lines)
    refs = [
        key
        for day in result.days
        for event in (*day.stops, *day.transit_legs)
        for key in event.cost_line_ids
    ]
    assert len(refs) == len(set(refs))
    assert sum(line.category == CostCategory.FOOD for line in result.cost_lines) == 12
    assert all(
        costs[key].quantity == 2
        for day in result.days
        for stop in day.stops
        if stop.role == StopRole.MEAL
        for key in stop.cost_line_ids
    )
    assert all(
        costs[key].quantity == 1
        for day in result.days
        for leg in day.transit_legs
        if leg.estimate.mode == TransportMode.TAXI
        for key in leg.cost_line_ids
    )
    assert (
        result.budget.planning_total_aed
        == result.budget.subtotal.high + result.budget.contingency_aed
    )


def test_one_day_has_zero_hotel_nights_and_three_meals(snapshot: CatalogSnapshot) -> None:
    result = PlanningService(snapshot).plan(request(1))
    assert result.status == PlanningStatus.COMPLETED
    assert result.accommodation is None
    assert not any(line.category == CostCategory.ACCOMMODATION for line in result.cost_lines)
    assert sum(stop.role == StopRole.MEAL for stop in result.days[0].stops) == 3


def test_explicit_one_day_night_is_respected(snapshot: CatalogSnapshot) -> None:
    result = PlanningService(snapshot).plan(request(1), options=PlanningOptions(hotel_nights=1))
    assert result.accommodation and result.accommodation.nights == 1


def test_seven_days_do_not_repeat_attractions(snapshot: CatalogSnapshot) -> None:
    result = PlanningService(snapshot).plan(request(7, "15000"))
    assert result.status == PlanningStatus.COMPLETED
    attractions = [
        s.place_id for d in result.days for s in d.stops if s.role == StopRole.ATTRACTION
    ]
    assert len(attractions) == len(set(attractions))
    assert len(result.days) == 7
    assert all(sum(s.role == StopRole.MEAL for s in d.stops) == 3 for d in result.days)


def test_impossible_budget_preserves_draft_and_budget(snapshot: CatalogSnapshot) -> None:
    result = PlanningService(snapshot).plan(request(budget="1"))
    assert result.status == PlanningStatus.CONSTRAINTS_UNRESOLVED
    assert IssueCode.BUDGET_EXCEEDED in blockers(result)
    assert result.days and result.cost_lines and result.accommodation
    assert result.requirements and result.requirements.total_budget_aed == 1
    assert result.budget and result.budget.remaining_aed < 0


def test_unknown_candidate_and_suspended_id_never_enter_a_plan(snapshot: CatalogSnapshot) -> None:
    for key in ("invented", "museum_future", "dubai_frame"):
        result = PlanningService(snapshot).plan(
            request(), options=PlanningOptions(candidate_ids=(key,))
        )
        assert result.status == PlanningStatus.CONSTRAINTS_UNRESOLVED
        assert IssueCode.EVIDENCE_GAP in blockers(result)


def test_required_and_excluded_place_conflict_is_explicit(snapshot: CatalogSnapshot) -> None:
    result = PlanningService(snapshot).plan(
        request(),
        options=PlanningOptions(
            required_place_ids=("kite_beach",), excluded_place_ids=("kite_beach",)
        ),
    )
    assert result.status == PlanningStatus.CONSTRAINTS_UNRESOLVED


def test_unverified_hard_constraint_never_gets_silently_relaxed(snapshot: CatalogSnapshot) -> None:
    req = request(hard_constraints=["Wheelchair accessible throughout"])
    result = PlanningService(snapshot).plan(req)
    assert IssueCode.HARD_CONSTRAINT_UNMET in blockers(result)
    assert result.requirements and result.requirements.hard_constraints == req.hard_constraints


def test_supported_hard_constraints_are_checked_against_real_stops(
    snapshot: CatalogSnapshot,
) -> None:
    result = PlanningService(snapshot).plan(
        request(hard_constraints=["Include beach time", "include:al_fahidi", "exclude:shindagha"])
    )
    assert result.status == PlanningStatus.COMPLETED
    ids = {s.place_id for d in result.days for s in d.stops}
    assert "al_fahidi" in ids and "shindagha" not in ids


def test_required_friday_mosque_is_unresolved_not_scheduled(snapshot: CatalogSnapshot) -> None:
    result = PlanningService(snapshot).plan(
        request(1, start_date="2026-12-25", hard_constraints=["include:mosque"]),
        options=PlanningOptions(candidate_ids=("mosque",)),
    )
    assert result.status == PlanningStatus.CONSTRAINTS_UNRESOLVED
    assert IssueCode.HARD_CONSTRAINT_UNMET in blockers(result)
    assert all(s.place_id != "mosque" for d in result.days for s in d.stops)


def test_no_taxi_constraint_and_transport_preferences_are_preserved(
    snapshot: CatalogSnapshot,
) -> None:
    req = request(1, hard_constraints=["No taxis"], transport_preferences=["public_transport"])
    result = PlanningService(snapshot).plan(req)
    assert all(
        leg.estimate.mode != TransportMode.TAXI for day in result.days for leg in day.transit_legs
    )
    assert (
        result.requirements
        and result.requirements.transport_preferences == req.transport_preferences
    )


def test_late_arrival_and_early_departure_do_not_create_a_success(
    snapshot: CatalogSnapshot,
) -> None:
    result = PlanningService(snapshot).plan(
        request(1, arrival_time="20:00", departure_time="10:00")
    )
    assert result.status == PlanningStatus.CONSTRAINTS_UNRESOLVED
    assert IssueCode.DAY_WINDOW_EXCEEDED in blockers(result)


def test_candidate_filter_supports_real_lower_cost_alternatives(snapshot: CatalogSnapshot) -> None:
    catalog = PlanningCatalog(snapshot)
    cheap = ranked_places(catalog, normalize_requirements(request()), economical=True)
    assert any(p.place_id == "al_fahidi" for p in cheap)
    assert all(p.place_id not in ("shindagha", "etihad", "mosque") for p in cheap)


def test_route_graph_keeps_supported_modes_and_honest_last_mile(snapshot: CatalogSnapshot) -> None:
    catalog = PlanningCatalog(snapshot)
    path = catalog.path("deira", "kite_beach", tuple(TransportMode))
    assert len(path) >= 2
    assert path[0].origin_id == "deira" and path[-1].destination_id == "kite_beach"
    assert all(route.evidence.estimate_method for route in path)
    with pytest.raises(RecordNotFoundError):
        catalog.path("deira", "kite_beach", (TransportMode.PUBLIC_TRANSPORT,))


def test_failed_insertion_does_not_leave_orphan_legs_or_costs(snapshot: CatalogSnapshot) -> None:
    catalog = PlanningCatalog(snapshot)
    builder = DayBuilder(
        catalog, normalize_requirements(request(1)), 1, "bur_dubai", 15, 9 * 60, 10 * 60
    )
    assert builder.append("Start", StopRole.REST, "bur_dubai", 5)
    before = (list(builder.stops), list(builder.legs), list(builder.costs))
    assert not builder.append(
        "Too far", StopRole.ATTRACTION, "kite_beach", 120, place=snapshot.get_place("kite_beach")
    )
    assert (builder.stops, builder.legs, builder.costs) == before


def test_hotel_price_applicability_covers_the_stay(snapshot: CatalogSnapshot) -> None:
    options = tuple(
        option.model_copy(
            update={
                "nightly_price": option.nightly_price.model_copy(
                    update={
                        "applicability": PriceApplicability(
                            product="Expired room quote",
                            valid_to=date(2026, 12, 19),
                            max_guests_per_room=2,
                        )
                    }
                )
            }
        )
        for option in snapshot.list_accommodation_options()
    )
    result = PlanningService(replace(snapshot, _accommodation=options)).plan(request())
    assert result.status == PlanningStatus.CONSTRAINTS_UNRESOLVED


def test_json_and_markdown_export_the_authoritative_result(snapshot: CatalogSnapshot) -> None:
    result = PlanningService(snapshot).plan(request(budget="1"))
    before = result.model_dump_json()
    assert PlanningResult.model_validate_json(export_json(result)) == result
    markdown = export_markdown(result)
    assert result.status.value in markdown and result.dataset_version in markdown
    assert result.budget and f"{result.budget.planning_total_aed:.2f}" in markdown
    assert (
        "BUDGET_EXCEEDED" in markdown and "## Sources" in markdown and "## Assumptions" in markdown
    )
    assert result.model_dump_json() == before


@pytest.mark.parametrize(
    "constraint", ["include:", "include:$invalid", "exclude: bad id", "x" * 500]
)
def test_malformed_or_long_free_text_constraints_return_unresolved(
    snapshot: CatalogSnapshot, constraint: str
) -> None:
    result = PlanningService(snapshot).plan(request(1, hard_constraints=[constraint]))
    assert result.status == PlanningStatus.CONSTRAINTS_UNRESOLVED
    assert IssueCode.HARD_CONSTRAINT_UNMET in blockers(result)


def test_duplicate_interests_constraints_and_candidate_ids_are_normalized(
    snapshot: CatalogSnapshot,
) -> None:
    result = PlanningService(snapshot).plan(
        request(
            1,
            interests=["beaches", "beaches"],
            hard_constraints=["Include beach time", "Include beach time"],
        ),
        options=PlanningOptions(candidate_ids=("kite_beach", "kite_beach", "sunset_beach")),
    )
    assert result.status == PlanningStatus.COMPLETED
    assert result.requirements and len(result.requirements.interests) == 1
    assert len(result.requirements.hard_constraints) == 1


def test_long_soft_preferences_remain_visible_without_claiming_verification(
    snapshot: CatalogSnapshot,
) -> None:
    result = PlanningService(snapshot).plan(request(1, soft_preferences=["q" * 500]))
    assert result.status == PlanningStatus.COMPLETED
    assert result.review and any(
        i.code == IssueCode.SOFT_PREFERENCE_GAP for i in result.review.issues
    )


def test_missing_meal_price_and_missing_sources_are_explicit(snapshot: CatalogSnapshot) -> None:
    from types import MappingProxyType

    missing = replace(
        snapshot,
        prices=MappingProxyType(
            {
                key: value
                for key, value in snapshot.prices.items()
                if not key.startswith("meal_breakfast")
            }
        ),
    )
    result = PlanningService(missing).plan(request())
    assert result.status == PlanningStatus.CONSTRAINTS_UNRESOLVED
    assert IssueCode.EVIDENCE_GAP in blockers(result)
    result = PlanningService(replace(snapshot, sources=MappingProxyType({}))).plan(request())
    assert result.status == PlanningStatus.CONSTRAINTS_UNRESOLVED
    assert result.days and IssueCode.EVIDENCE_GAP in blockers(result)


def test_missing_optional_price_uses_an_available_supported_profile(
    snapshot: CatalogSnapshot,
) -> None:
    from types import MappingProxyType

    modified = replace(
        snapshot,
        prices=MappingProxyType(
            {key: value for key, value in snapshot.prices.items() if key != "meal_breakfast_full"}
        ),
    )
    result = PlanningService(modified).plan(request())
    assert result.status == PlanningStatus.COMPLETED
    assert any(a.code == "COST_PROFILE" and "Lower-cost" in a.message for a in result.assumptions)


def test_sources_cover_all_scheduled_cost_and_route_evidence(snapshot: CatalogSnapshot) -> None:
    result = PlanningService(snapshot).plan(request())
    source_ids = {source.source_id for source in result.sources}
    assert {key for cost in result.cost_lines for key in cost.evidence.source_ids}.issubset(
        source_ids
    )
    assert {
        key
        for day in result.days
        for leg in day.transit_legs
        for key in leg.estimate.evidence.source_ids
    }.issubset(source_ids)
    assert any(
        a.code == "CATALOG_SNAPSHOT" and snapshot.snapshot_id in a.message
        for a in result.assumptions
    )
