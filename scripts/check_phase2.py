"""Offline complete-service checks with optional reviewable JSON/Markdown exports."""

import argparse
import json
from pathlib import Path

from dubai_planner.adapters.json_catalog import JsonCatalog
from dubai_planner.domain.common import PlanningStatus
from dubai_planner.domain.requirements import TravelRequirements
from dubai_planner.services.exports import export_json, export_markdown
from dubai_planner.services.planning import PlanningService


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export-dir", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    service = PlanningService(JsonCatalog.load(root / "data/curated"))
    outcomes = []
    okay = True
    for name, days, budget, expected in (
        ("four-day", 4, "5000", PlanningStatus.COMPLETED),
        ("one-day", 1, "5000", PlanningStatus.COMPLETED),
        ("impossible", 4, "1", PlanningStatus.CONSTRAINTS_UNRESOLVED),
    ):
        result = service.plan(
            TravelRequirements.model_validate(
                {
                    "duration_days": days,
                    "total_budget_aed": budget,
                    "start_date": "2026-12-20",
                    "interests": ["culture", "local_food", "beaches"],
                }
            )
        )
        assert result.budget and result.review
        okay = okay and result.status == expected
        outcomes.append(
            {
                "case": name,
                "status": result.status,
                "total_aed": str(result.budget.planning_total_aed),
                "days": len(result.days),
                "nights": result.accommodation.nights if result.accommodation else 0,
                "blocking_issues": sorted(
                    {
                        issue.code.value
                        for issue in result.review.issues
                        if issue.severity == "blocking"
                    }
                ),
            }
        )
        if args.export_dir:
            args.export_dir.mkdir(parents=True, exist_ok=True)
            (args.export_dir / (name + ".json")).write_text(export_json(result))
            (args.export_dir / (name + ".md")).write_text(export_markdown(result))
    print(json.dumps({"phase_2_passed": okay, "model_calls": 0, "cases": outcomes}, indent=2))
    return 0 if okay else 1


if __name__ == "__main__":
    raise SystemExit(main())
