from datetime import time
from decimal import Decimal
from uuid import uuid4

import pytest

from dubai_planner.domain.catalog import Place, PlaceCategory, RouteEstimate
from dubai_planner.domain.common import (
    CostCategory,
    DurationRange,
    Interest,
    MoneyRange,
    TransportMode,
)
from dubai_planner.domain.evidence import EvidenceKind, EvidenceMetadata, EvidenceOrigin
from dubai_planner.domain.itinerary import (
    BudgetSummary,
    CategoryTotal,
    DayPlan,
    ScheduledStop,
    StopRole,
)
from dubai_planner.domain.requirements import TravelRequirements
from dubai_planner.domain.result import PlanningResult
from dubai_planner.domain.review import ReviewReport


@pytest.fixture(autouse=True)
def isolate_provider_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
    monkeypatch.setenv("LANGCHAIN_TRACING_V2", "false")
    monkeypatch.setenv("EXECUTION_MODE", "fixture")


@pytest.fixture
def estimate_evidence() -> EvidenceMetadata:
    return EvidenceMetadata(
        kind=EvidenceKind.CURATED_ESTIMATE,
        origin=EvidenceOrigin.MANUAL_ESTIMATE,
        estimate_method="Illustrative fixture; not a verified quote",
    )


@pytest.fixture
def sample_place(estimate_evidence: EvidenceMetadata) -> Place:
    return Place(
        place_id="culture-1",
        name="Illustrative heritage place",
        category=PlaceCategory.ATTRACTION,
        area_id="heritage-area",
        evidence=estimate_evidence,
        interests=(Interest.CULTURE,),
    )


@pytest.fixture
def sample_route(estimate_evidence: EvidenceMetadata) -> RouteEstimate:
    return RouteEstimate(
        route_id="route-1",
        origin_id="culture-1",
        destination_id="culture-2",
        mode=TransportMode.WALKING,
        duration_minutes=DurationRange(low=10, high=20),
        evidence=estimate_evidence,
    )


@pytest.fixture
def completed_result() -> PlanningResult:
    return PlanningResult(
        run_id=uuid4(),
        dataset_version="fixture-1",
        status="completed",
        requirements=TravelRequirements(duration_days=1, total_budget_aed=Decimal("500.00")),
        days=(
            DayPlan(
                day=1,
                theme="Illustrative cultural day",
                stops=(
                    ScheduledStop(
                        stop_id="stop-1",
                        place_id="culture-1",
                        name="Heritage walk",
                        role=StopRole.ATTRACTION,
                        start=time(9),
                        end=time(10),
                    ),
                ),
            ),
        ),
        budget=BudgetSummary(
            categories=(
                CategoryTotal(
                    category=CostCategory.FOOD,
                    amount=MoneyRange(low=Decimal("50.00"), high=Decimal("100.00")),
                ),
            ),
            subtotal=MoneyRange(low=Decimal("50.00"), high=Decimal("100.00")),
            contingency_aed=Decimal("10.00"),
            planning_total_aed=Decimal("110.00"),
            requested_budget_aed=Decimal("500.00"),
            remaining_aed=Decimal("390.00"),
        ),
        review=ReviewReport(passed=True, checks_performed=("BUDGET_EXCEEDED", "DAY_COUNT_INVALID")),
    )
