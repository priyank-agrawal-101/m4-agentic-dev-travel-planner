"""Fare consumption, acquisition expense, and unused prepaid-credit cash outlay."""

from decimal import Decimal

from dubai_planner.domain.budget import make_cost_line
from dubai_planner.domain.catalog import PriceEstimate
from dubai_planner.domain.common import CostBasis, CostCategory, MoneyRange
from dubai_planner.domain.evidence import EvidenceKind, EvidenceOrigin
from dubai_planner.domain.itinerary import CostLine


def transport_product_cost_lines(
    journey_price: PriceEstimate,
    *,
    product_id: str,
    travelers: int,
    journeys: int,
    acquisition_price: PriceEstimate | None = None,
    cash_purchase_aed: Decimal | None = None,
) -> tuple[CostLine, ...]:
    """New-card cash outlay includes any prepaid credit that will remain unused."""
    if journey_price.basis != CostBasis.PER_PERSON:
        raise ValueError("Ticket products need per-person fares")
    fare = make_cost_line(
        journey_price,
        cost_line_id=f"{product_id}.journeys",
        category=CostCategory.TRANSPORT,
        description="Scheduled fare consumption",
        travelers=travelers,
        units=journeys,
    )
    if acquisition_price is None:
        if cash_purchase_aed is not None:
            raise ValueError("Card cash price requires an acquisition expense price")
        return (fare,)
    if acquisition_price.basis != CostBasis.PER_PERSON:
        raise ValueError("Ticket acquisition needs per-person prices")
    acquisition = make_cost_line(
        acquisition_price,
        cost_line_id=f"{product_id}.acquisition",
        category=CostCategory.TRANSPORT,
        description="Noncredit ticket/card acquisition expense",
        travelers=travelers,
    )
    if cash_purchase_aed is None:
        return (fare, acquisition)
    if not cash_purchase_aed.is_finite() or cash_purchase_aed < acquisition_price.amount.high:
        raise ValueError("Card cash purchase cannot be below its acquisition expense")
    reserve = MoneyRange(
        low=max(
            Decimal(0),
            cash_purchase_aed
            - acquisition_price.amount.high
            - journey_price.amount.high * journeys,
        ),
        high=max(
            Decimal(0),
            cash_purchase_aed - acquisition_price.amount.low - journey_price.amount.low * journeys,
        ),
    )
    if reserve.high == 0:
        return (fare, acquisition)
    evidence = acquisition_price.evidence.model_copy(
        update={
            "kind": EvidenceKind.CURATED_ESTIMATE,
            "origin": EvidenceOrigin.MANUAL_ESTIMATE,
            "estimate_method": (
                "Unused prepaid credit = max(0, published purchase price "
                "minus acquisition expense minus scheduled fare consumption)."
            ),
            "assumptions": (
                "Cash budget includes unused prepaid credit; it is not a second fare charge.",
            ),
        }
    )
    credit = PriceEstimate(
        price_id=f"{product_id}.unused_credit",
        amount=reserve,
        basis=CostBasis.PER_PERSON,
        evidence=evidence,
    )
    return (
        fare,
        acquisition,
        make_cost_line(
            credit,
            cost_line_id=credit.price_id,
            category=CostCategory.TRANSPORT,
            description="Unused prepaid credit: initial card cash outlay",
            travelers=travelers,
        ),
    )
