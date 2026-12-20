from decimal import Decimal
from pathlib import Path

import pytest

from dubai_planner.adapters.json_catalog import JsonCatalog
from dubai_planner.domain.budget import (
    accommodation_cost_lines,
    budget_issues,
    calculate_budget,
    default_hotel_nights,
    make_cost_line,
)
from dubai_planner.domain.catalog import PriceEstimate
from dubai_planner.domain.common import CostCategory, MoneyRange
from dubai_planner.domain.requirements import TravelRequirements
from dubai_planner.domain.review import IssueCode


@pytest.fixture
def taxi_price() -> PriceEstimate:
    catalog = JsonCatalog.load(Path(__file__).resolve().parents[1] / "data/curated")
    price = catalog.estimate("bur_dubai", "jumeirah", "taxi").price
    assert price is not None
    return price


def test_shared_taxi_is_charged_per_vehicle_not_per_traveler(taxi_price: PriceEstimate) -> None:
    line = make_cost_line(
        taxi_price,
        cost_line_id="taxi",
        category=CostCategory.TRANSPORT,
        description="Shared taxi",
        travelers=3,
        units=2,
    )
    assert line.quantity == 2
    assert line.total.high == 170


def test_taxi_party_larger_than_vehicle_capacity_needs_more_vehicles(
    taxi_price: PriceEstimate,
) -> None:
    line = make_cost_line(
        taxi_price,
        cost_line_id="taxi",
        category=CostCategory.TRANSPORT,
        description="Larger party",
        travelers=5,
    )
    assert line.quantity == 2
    with pytest.raises(ValueError, match="Vehicle capacity"):
        make_cost_line(
            taxi_price,
            cost_line_id="taxi",
            category=CostCategory.TRANSPORT,
            description="Larger party",
            travelers=5,
            vehicles=1,
        )


def test_prepaid_credit_is_not_double_counted_and_card_cash_floor_is_preserved() -> None:
    from dubai_planner.domain.transport_costs import transport_product_cost_lines

    catalog = JsonCatalog.load(Path(__file__).resolve().parents[1] / "data/curated")
    for journeys, expected in ((1, Decimal("25")), (8, Decimal("30"))):
        lines = transport_product_cost_lines(
            catalog.get_price("fare_silver_1"),
            product_id="silver",
            travelers=2,
            journeys=journeys,
            acquisition_price=catalog.get_price("silver_noncredit_acquisition"),
            cash_purchase_aed=Decimal("25"),
        )
        assert sum(line.total.high for line in lines) == expected * 2


def test_meals_and_fares_multiply_party_and_occurrences() -> None:
    catalog = JsonCatalog.load(Path(__file__).resolve().parents[1] / "data/curated")
    for price_id in ("meal_breakfast_simple", "fare_red_1"):
        price = catalog.get_price(price_id)
        line = make_cost_line(
            price,
            cost_line_id=price_id,
            category=CostCategory.FOOD if price_id.startswith("meal") else CostCategory.TRANSPORT,
            description="Party expense",
            travelers=3,
            units=2,
        )
        assert line.quantity == 6
        assert line.total.high == price.amount.high * 6


def test_room_nights_use_room_capacity_and_separate_fees() -> None:
    catalog = JsonCatalog.load(Path(__file__).resolve().parents[1] / "data/curated")
    option = catalog.list_accommodation_options()[0]
    lines = accommodation_cost_lines(
        option, travelers=3, nights=3, fee_prices=(catalog.get_price("room_fees_bur_dubai"),)
    )
    assert [line.quantity for line in lines] == [6, 6]
    assert lines[0].total.high == 1920
    assert lines[1].category == CostCategory.FEES
    with pytest.raises(ValueError, match="capacity"):
        accommodation_cost_lines(option, travelers=3, nights=3, rooms=1)


def test_one_day_defaults_to_zero_hotel_nights() -> None:
    catalog = JsonCatalog.load(Path(__file__).resolve().parents[1] / "data/curated")
    requirements = TravelRequirements(duration_days=1, total_budget_aed=Decimal("500"))
    assert default_hotel_nights(requirements) == 0
    assert (
        accommodation_cost_lines(catalog.list_accommodation_options()[0], travelers=1, nights=0)
        == ()
    )
    assert default_hotel_nights(requirements.model_copy(update={"duration_days": 4})) == 3


def test_unknown_mandatory_fees_cannot_disappear() -> None:
    catalog = JsonCatalog.load(Path(__file__).resolve().parents[1] / "data/curated")
    with pytest.raises(ValueError, match="mandatory fees"):
        accommodation_cost_lines(catalog.list_accommodation_options()[0], travelers=1, nights=1)


def test_wrong_room_unit_and_duplicate_fee_allowances_are_rejected(
    taxi_price: PriceEstimate,
) -> None:
    with pytest.raises(ValueError, match="room-night"):
        make_cost_line(
            taxi_price,
            cost_line_id="stay",
            category=CostCategory.ACCOMMODATION,
            description="Wrong room units",
        )
    catalog = JsonCatalog.load(Path(__file__).resolve().parents[1] / "data/curated")
    fee = catalog.get_price("room_fees_bur_dubai")
    with pytest.raises(ValueError, match="Duplicate"):
        accommodation_cost_lines(
            catalog.list_accommodation_options()[0], travelers=1, nights=1, fee_prices=(fee, fee)
        )


def test_conservative_high_total_and_contingency_reconcile(taxi_price: PriceEstimate) -> None:
    requirements = TravelRequirements(duration_days=1, total_budget_aed=Decimal("90"))
    line = make_cost_line(
        taxi_price, cost_line_id="taxi", category=CostCategory.TRANSPORT, description="Taxi"
    )
    budget = calculate_budget((line,), requirements)
    assert budget.subtotal == MoneyRange(low=Decimal("35"), high=Decimal("85"))
    assert budget.contingency_aed == Decimal("8.50")
    assert budget.planning_total_aed == Decimal("93.50")
    assert sum(c.amount.high for c in budget.categories) == budget.subtotal.high
    assert budget.remaining_aed == Decimal("-3.50")
    assert budget_issues(budget)[0].code == IssueCode.BUDGET_EXCEEDED
    assert (
        calculate_budget((line,), requirements, contingency_rate=Decimal(0)).planning_total_aed
        == 85
    )


def test_duplicate_ids_and_forged_line_totals_are_rejected(taxi_price: PriceEstimate) -> None:
    requirements = TravelRequirements(duration_days=1, total_budget_aed=Decimal("500"))
    line = make_cost_line(
        taxi_price, cost_line_id="taxi", category=CostCategory.TRANSPORT, description="Taxi"
    )
    with pytest.raises(ValueError, match="Duplicate"):
        calculate_budget((line, line), requirements)
    forged = line.model_copy(update={"total": MoneyRange(low=Decimal(0), high=Decimal(0))})
    with pytest.raises(ValueError, match="reconcile"):
        calculate_budget((forged,), requirements)


@pytest.mark.parametrize("rate", [Decimal("-0.1"), Decimal("1.1"), Decimal("NaN")])
def test_invalid_contingency_is_rejected(rate: Decimal) -> None:
    with pytest.raises(ValueError):
        calculate_budget(
            (),
            TravelRequirements(duration_days=1, total_budget_aed=Decimal("50")),
            contingency_rate=rate,
        )


def test_high_bound_rounds_up_to_the_cent(taxi_price: PriceEstimate) -> None:
    price = taxi_price.model_copy(
        update={"amount": MoneyRange(low=Decimal("0.01"), high=Decimal("0.01"))}
    )
    line = make_cost_line(
        price, cost_line_id="tiny", category=CostCategory.TRANSPORT, description="Tiny expense"
    )
    budget = calculate_budget(
        (line,), TravelRequirements(duration_days=1, total_budget_aed=Decimal("1"))
    )
    assert budget.contingency_aed == Decimal("0.01")


def test_room_price_requires_explicit_nights() -> None:
    catalog = JsonCatalog.load(Path(__file__).resolve().parents[1] / "data/curated")
    with pytest.raises(ValueError, match="explicit nights"):
        make_cost_line(
            catalog.get_price("room_bur_dubai"),
            cost_line_id="stay",
            category=CostCategory.ACCOMMODATION,
            description="Stay",
        )
