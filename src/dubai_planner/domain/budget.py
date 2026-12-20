"""Deterministic AED quantities and conservative party-budget arithmetic."""

from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal

from dubai_planner.domain.catalog import AccommodationOption, PriceEstimate
from dubai_planner.domain.common import CostBasis, CostCategory, MoneyRange
from dubai_planner.domain.itinerary import BudgetSummary, CategoryTotal, CostLine
from dubai_planner.domain.requirements import TravelRequirements
from dubai_planner.domain.review import IssueCode, Severity, ValidationIssue

CENT = Decimal("0.01")


def _positive_integer(value: int, field: str) -> None:
    if type(value) is not int or value < 1:
        raise ValueError(f"{field} must be a positive integer")


def _multiply(amount: MoneyRange, quantity: Decimal) -> MoneyRange:
    return MoneyRange(
        low=(amount.low * quantity).quantize(CENT, rounding=ROUND_HALF_UP),
        high=(amount.high * quantity).quantize(CENT, rounding=ROUND_CEILING),
    )


def make_cost_line(
    price: PriceEstimate,
    *,
    cost_line_id: str,
    category: CostCategory,
    description: str,
    travelers: int = 1,
    units: int = 1,
    rooms: int = 1,
    nights: int | None = None,
    vehicles: int | None = None,
) -> CostLine:
    """Units are occurrences; per-meal means one meal for one traveler."""
    for value, field in (
        (travelers, "travelers"),
        (units, "units"),
        (rooms, "rooms"),
    ):
        _positive_integer(value, field)
    actual_vehicles = vehicles if vehicles is not None else 1
    capacity = price.applicability.max_travelers_per_vehicle if price.applicability else None
    if price.basis == CostBasis.PER_VEHICLE:
        if capacity:
            needed = (travelers + capacity - 1) // capacity
            actual_vehicles = vehicles if vehicles is not None else needed
            if actual_vehicles < needed:
                raise ValueError("Vehicle capacity does not cover the party")
        elif travelers > 1 and vehicles is None:
            raise ValueError("Shared vehicle costs need capacity or an explicit vehicle count")
    _positive_integer(actual_vehicles, "vehicles")
    if price.basis == CostBasis.PER_ROOM_NIGHT:
        if category not in (CostCategory.ACCOMMODATION, CostCategory.FEES):
            raise ValueError("Room-night prices require accommodation or fee categories")
        if nights is None or units != 1:
            raise ValueError("Room-night costs require explicit nights and no extra units")
        _positive_integer(nights, "nights")
        quantity = rooms * nights
    else:
        if category == CostCategory.ACCOMMODATION:
            raise ValueError("Accommodation requires a room-night price")
        if nights is not None:
            raise ValueError("Nights apply only to room-night prices")
        multiplier = (
            travelers
            if price.basis in (CostBasis.PER_PERSON, CostBasis.PER_MEAL)
            else actual_vehicles
            if price.basis == CostBasis.PER_VEHICLE
            else 1
        )
        quantity = multiplier * units
    return CostLine(
        cost_line_id=cost_line_id,
        category=category,
        description=description,
        unit_price=price.amount,
        basis=price.basis,
        quantity=Decimal(quantity),
        total=_multiply(price.amount, Decimal(quantity)),
        evidence=price.evidence,
    )


def default_hotel_nights(requirements: TravelRequirements) -> int:
    """Inclusive travel days imply one fewer night unless explicitly overridden."""
    return requirements.duration_days - 1


def accommodation_cost_lines(
    option: AccommodationOption,
    *,
    travelers: int,
    nights: int,
    fee_prices: tuple[PriceEstimate, ...] = (),
    rooms: int | None = None,
) -> tuple[CostLine, ...]:
    _positive_integer(travelers, "travelers")
    if type(nights) is not int or not 0 <= nights <= 7:
        raise ValueError("Nights must be an integer between zero and seven")
    rooms_needed = (travelers + option.max_guests_per_room - 1) // option.max_guests_per_room
    actual_rooms = rooms if rooms is not None else rooms_needed
    _positive_integer(actual_rooms, "rooms")
    if actual_rooms < rooms_needed:
        raise ValueError("Room capacity does not cover the party")
    if nights == 0:
        return ()
    applicable = option.nightly_price.applicability
    if applicable and applicable.fees_included is True and fee_prices:
        raise ValueError("Do not add fees already included in the nightly price")
    if (not applicable or applicable.fees_included is not True) and not fee_prices:
        raise ValueError("Unknown mandatory fees require an explicit supported allowance")
    if len({p.price_id for p in fee_prices}) != len(fee_prices):
        raise ValueError("Duplicate accommodation fee prices")
    room_line = make_cost_line(
        option.nightly_price,
        cost_line_id=f"stay.{option.option_id}",
        category=CostCategory.ACCOMMODATION,
        description=f"{option.name}: {actual_rooms} rooms, {nights} nights",
        travelers=travelers,
        rooms=actual_rooms,
        nights=nights,
    )
    fee_lines = tuple(
        make_cost_line(
            price,
            cost_line_id=f"stay.{option.option_id}.{price.price_id}",
            category=CostCategory.FEES,
            description=f"{option.name}: mandatory fee allowance",
            rooms=actual_rooms,
            nights=nights,
        )
        for price in fee_prices
    )
    return (room_line, *fee_lines)


def calculate_budget(
    lines: tuple[CostLine, ...],
    requirements: TravelRequirements,
    *,
    contingency_rate: Decimal = Decimal("0.10"),
) -> BudgetSummary:
    if not contingency_rate.is_finite() or not 0 <= contingency_rate <= 1:
        raise ValueError("Contingency rate must be between zero and one")
    if len({line.cost_line_id for line in lines}) != len(lines):
        raise ValueError("Duplicate cost line IDs")
    for line in lines:
        if line.quantity != line.quantity.to_integral_value():
            raise ValueError(f"Cost quantity must count whole units: {line.cost_line_id}")
        if line.total != _multiply(line.unit_price, line.quantity):
            raise ValueError(f"Cost total does not reconcile: {line.cost_line_id}")
        if line.category == CostCategory.ACCOMMODATION and line.basis != CostBasis.PER_ROOM_NIGHT:
            raise ValueError(f"Wrong accommodation cost unit: {line.cost_line_id}")
    categories = tuple(
        CategoryTotal(
            category=category,
            amount=MoneyRange(
                low=sum(
                    (line.total.low for line in lines if line.category == category), Decimal(0)
                ),
                high=sum(
                    (line.total.high for line in lines if line.category == category), Decimal(0)
                ),
            ),
        )
        for category in requirements.budget_scope.included_categories
    )
    subtotal = MoneyRange(
        low=sum((c.amount.low for c in categories), Decimal(0)),
        high=sum((c.amount.high for c in categories), Decimal(0)),
    )
    contingency = (subtotal.high * contingency_rate).quantize(CENT, rounding=ROUND_CEILING)
    total = subtotal.high + contingency
    return BudgetSummary(
        categories=categories,
        subtotal=subtotal,
        contingency_aed=contingency,
        planning_total_aed=total,
        requested_budget_aed=requirements.total_budget_aed,
        remaining_aed=requirements.total_budget_aed - total,
    )


def budget_issues(budget: BudgetSummary) -> tuple[ValidationIssue, ...]:
    if budget.planning_total_aed <= budget.requested_budget_aed:
        return ()
    return (
        ValidationIssue(
            code=IssueCode.BUDGET_EXCEEDED,
            severity=Severity.BLOCKING,
            message=f"Party budget exceeded by AED {-budget.remaining_aed:.2f}",
            suggested_action="Choose supported lower-cost activities, accommodation, or transport",
        ),
    )
