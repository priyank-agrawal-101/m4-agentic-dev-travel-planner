"""Essential meals may finish after the default start cutoff, within the trip day."""

from datetime import time
from pathlib import Path

import pytest

from dubai_planner.adapters.json_catalog import JsonCatalog
from dubai_planner.domain.requirements import TravelRequirements
from dubai_planner.services.day_builder import DayBuilder
from dubai_planner.services.requirements import normalize_requirements
from dubai_planner.services.routing import PlanningCatalog


@pytest.fixture
def catalog() -> PlanningCatalog:
    return PlanningCatalog(JsonCatalog.load(Path(__file__).resolve().parents[1] / "data/curated"))


@pytest.mark.parametrize(
    ("meal", "start", "finish"),
    (
        ("breakfast", 10 * 60 + 45, time(11, 15)),
        ("lunch", 14 * 60 + 55, time(15, 25)),
        ("dinner", 20 * 60 + 40, time(21, 10)),
    ),
)
def test_meal_start_cutoff_allows_a_full_priced_meal(
    catalog: PlanningCatalog, meal: str, start: int, finish: time
) -> None:
    normalized = normalize_requirements(TravelRequirements(duration_days=1, total_budget_aed="500"))
    builder = DayBuilder(catalog, normalized, 1, "al_barsha", 15, start, 21 * 60 + 30)
    assert builder.meal(meal)
    assert builder.stops[-1].end == finish
    assert builder.stops[-1].cost_line_ids
    assert len(builder.costs) == 1 and builder.costs[0].unit_price.high > 0


@pytest.mark.parametrize(("meal", "start"), (("lunch", 15 * 60 + 1), ("dinner", 21 * 60 + 1)))
def test_meal_cannot_start_after_its_default_cutoff(
    catalog: PlanningCatalog, meal: str, start: int
) -> None:
    normalized = normalize_requirements(TravelRequirements(duration_days=1, total_budget_aed="500"))
    builder = DayBuilder(catalog, normalized, 1, "al_barsha", 15, start, 23 * 60)
    assert not builder.meal(meal)
    assert not builder.stops and not builder.costs


def test_meal_must_still_finish_before_departure(catalog: PlanningCatalog) -> None:
    normalized = normalize_requirements(TravelRequirements(duration_days=1, total_budget_aed="500"))
    builder = DayBuilder(catalog, normalized, 1, "al_barsha", 15, 14 * 60 + 55, 15 * 60 + 10)
    assert not builder.meal("lunch")
    assert not builder.stops and not builder.costs
