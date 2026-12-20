from pathlib import Path

from dubai_planner.adapters.json_catalog import JsonCatalog
from scripts.check_phase1 import check_sample


def test_fixed_four_day_draft_has_reconciled_party_budget_and_no_blockers() -> None:
    snapshot = JsonCatalog.load(Path(__file__).resolve().parents[1] / "data/curated")
    budget, report = check_sample(snapshot)
    assert report.passed
    assert budget.planning_total_aed <= 5000
    assert budget.subtotal.high == sum(c.amount.high for c in budget.categories)
    assert budget.planning_total_aed == budget.subtotal.high + budget.contingency_aed
    assert report.issues  # Provisional estimates remain visible in the successful check.
