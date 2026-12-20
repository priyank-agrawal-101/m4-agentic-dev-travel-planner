"""Check a fixed four-day draft against the real catalog; no model or auto-planning."""

import json
from datetime import date, time
from decimal import Decimal
from pathlib import Path

from dubai_planner.adapters.json_catalog import CatalogSnapshot, JsonCatalog
from dubai_planner.domain.budget import (
    accommodation_cost_lines,
    budget_issues,
    calculate_budget,
    make_cost_line,
)
from dubai_planner.domain.common import CostCategory, TransportMode
from dubai_planner.domain.itinerary import (
    BudgetSummary,
    CostLine,
    DayPlan,
    ScheduledStop,
    StopRole,
    TransitLeg,
)
from dubai_planner.domain.requirements import TravelRequirements
from dubai_planner.domain.review import ReviewReport
from dubai_planner.domain.schedule import review_schedule
from dubai_planner.domain.transport_costs import transport_product_cost_lines


def check_sample(catalog: CatalogSnapshot) -> tuple[BudgetSummary, ReviewReport]:
    requirements = TravelRequirements(
        duration_days=4,
        total_budget_aed=Decimal("5000"),
        start_date=date(2026, 12, 20),
        travelers=2,
    )
    definitions = (
        ("Heritage", (("al_fahidi", 9, 10), ("al_seef", 11, 12), ("shindagha", 14, 16))),
        ("Downtown", (("dubai_mall", 10, 12), ("souk_bahar", 15, 16), ("fountain", 18, 19))),
        ("Culture", (("mosque", 10, 11), ("etihad", 14, 16))),
        ("Coast", (("kite_beach", 9, 11), ("sunset_beach", 13, 15))),
    )
    days = []
    costs: list[CostLine] = []
    for day_number, (theme, entries) in enumerate(definitions, 1):
        stops = []
        for index, (place_id, start_hour, end_hour) in enumerate(entries):
            price = catalog.get_price(catalog.get_place(place_id).price_ids[0])
            cost_id = f"d{day_number}.ticket{index}"
            costs.append(
                make_cost_line(
                    price,
                    cost_line_id=cost_id,
                    category=CostCategory.ACTIVITIES,
                    description=place_id,
                    travelers=requirements.travelers,
                )
            )
            stops.append(
                ScheduledStop(
                    stop_id=f"d{day_number}.s{index}",
                    place_id=place_id,
                    name=place_id,
                    role=StopRole.ATTRACTION,
                    start=time(start_hour),
                    end=time(end_hour, 15 if place_id == "mosque" else 0),
                    cost_line_ids=(cost_id,),
                )
            )
        legs = []
        for index, (first, second) in enumerate(zip(stops, stops[1:], strict=False)):
            assert first.place_id and second.place_id
            route = catalog.estimate(first.place_id, second.place_id, TransportMode.WALKING)
            start_minutes = first.end.hour * 60 + first.end.minute
            end_minutes = start_minutes + route.duration_minutes.high
            legs.append(
                TransitLeg(
                    leg_id=f"d{day_number}.walk{index}",
                    origin_stop_id=first.stop_id,
                    destination_stop_id=second.stop_id,
                    estimate=route,
                    start=first.end,
                    end=time(end_minutes // 60, end_minutes % 60),
                )
            )
        # All three meals are budgeted; this Phase 1 fixture does not construct meal schedules.
        for meal in ("breakfast_simple", "lunch_full", "dinner_simple"):
            costs.append(
                make_cost_line(
                    catalog.get_price("meal_" + meal),
                    cost_line_id=f"d{day_number}.{meal}",
                    category=CostCategory.FOOD,
                    description=meal,
                    travelers=requirements.travelers,
                )
            )
        if day_number == 2:
            route = catalog.estimate("bur_dubai", "downtown", TransportMode.PUBLIC_TRANSPORT)
            assert route.price
            costs.extend(
                transport_product_cost_lines(
                    route.price,
                    product_id="downtown.red_ticket",
                    travelers=requirements.travelers,
                    journeys=2,
                    acquisition_price=catalog.get_price("red_ticket_acquisition"),
                    cash_purchase_aed=Decimal("2"),
                )
            )
        elif day_number in (3, 4):
            route = catalog.estimate("bur_dubai", "jumeirah", TransportMode.TAXI)
            assert route.price
            costs.append(
                make_cost_line(
                    route.price,
                    cost_line_id=f"d{day_number}.base_taxi",
                    category=CostCategory.TRANSPORT,
                    description="Two shared Bur Dubai/coast transfers",
                    travelers=requirements.travelers,
                    units=2,
                )
            )
        days.append(
            DayPlan(day=day_number, theme=theme, stops=tuple(stops), transit_legs=tuple(legs))
        )
    option = catalog.list_accommodation_options()[0]
    fees = tuple(
        catalog.get_price(key)
        for key in catalog.accommodation_records[option.option_id].fee_price_ids
    )
    costs.extend(
        accommodation_cost_lines(
            option, travelers=requirements.travelers, nights=3, fee_prices=fees
        )
    )
    budget = calculate_budget(tuple(costs), requirements)
    report = review_schedule(
        requirements,
        tuple(days),
        catalog,
        cost_lines=tuple(costs),
        additional_issues=budget_issues(budget),
    )
    return budget, report


def main() -> int:
    catalog = JsonCatalog.load(Path(__file__).resolve().parents[1] / "data/curated")
    budget, report = check_sample(catalog)
    print(
        json.dumps(
            {
                "status": "phase_1_checked" if report.passed else "constraints_unresolved",
                "dataset_version": catalog.dataset_version,
                "fixture": "Fixed four-day/two-adult draft; not generated planning",
                "budget": budget.model_dump(mode="json"),
                "review": report.model_dump(mode="json"),
            },
            indent=2,
        )
    )
    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
