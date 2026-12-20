"""Fake-driven graph verification or one explicit opt-in configured live run."""

import argparse
import json
from pathlib import Path
from uuid import uuid4

from dubai_planner.adapters.fakes import FakeStructuredModelClient
from dubai_planner.agents.workflow import AgentWorkflow
from dubai_planner.api.contracts import StartRunRequest
from dubai_planner.bootstrap import build_agent_workflow, build_planning_service, load_settings
from dubai_planner.services.exports import export_json, export_markdown

REQUEST = (
    "Plan a 4-day trip to Dubai for one adult with a total party budget of AED 5000, "
    "flights excluded. I enjoy culture, local food and beaches. "
    "Use affordable accommodation."
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--export-dir", type=Path)
    args = parser.parse_args()
    settings = load_settings(Path(__file__).resolve().parents[1])
    service = build_planning_service(settings)
    outcomes = []
    if args.live:
        workflow = build_agent_workflow(settings)
        outcomes.append(
            (
                "live-with-reviewer" if settings.review_llm_api_key else "live-main",
                workflow.start(StartRunRequest(submission_id=uuid4(), request_text=REQUEST)),
            )
        )
    else:
        ids = list(service.snapshot.places)
        cheap = [key for key in ids if key not in ("mosque", "etihad", "shindagha")]
        for name, budget in (
            ("baseline", "5000"),
            ("shortlist", "5000"),
            ("revision", "3400"),
            ("clarification", None),
        ):
            parsed = (
                {
                    "destination": "Dubai",
                    "duration_days": 4,
                    "total_budget_aed": budget,
                    "interests": ["culture", "local_food", "beaches"],
                }
                if budget
                else {"destination": "Dubai"}
            )
            replies = [
                parsed,
                {
                    "candidate_ids": ["kite_beach", "al_fahidi", "shindagha"]
                    if name == "shortlist"
                    else ids,
                    "economical": False,
                    "summary": "Supported initial candidates",
                },
            ]
            if name == "revision":
                replies.append(
                    {
                        "candidate_ids": cheap,
                        "economical": True,
                        "summary": "Supported cheaper alternatives",
                    }
                )
            reviewer = FakeStructuredModelClient(
                [
                    {
                        "notes": [
                            "Qualitative fixture review; deterministic checks remain authoritative"
                        ]
                    }
                ]
                * 3
            )
            workflow = AgentWorkflow(service, FakeStructuredModelClient(replies), reviewer=reviewer)
            outcome = workflow.start(StartRunRequest(submission_id=uuid4(), request_text=REQUEST))
            if name == "clarification":
                outcome = workflow.resume(
                    outcome.run_id, {"duration_days": "4", "total_budget_aed": "5000"}
                )
            outcomes.append((name, outcome))
    summary = []
    okay = True
    for name, outcome in outcomes:
        result = outcome.result
        okay = okay and result is not None and result.status == "completed"
        summary.append(
            {
                "case": name,
                "status": result.status if result else "clarification_required",
                "attempt": outcome.attempt,
                "model_calls": outcome.model_calls,
                "events": len(outcome.events),
                "total_aed": str(result.budget.planning_total_aed)
                if result and result.budget
                else None,
                "revisions": len(result.revisions) if result else 0,
                "blocking_issue_codes": sorted(
                    {i.code.value for i in result.review.issues if i.severity == "blocking"}
                )
                if result and result.review
                else [],
                "failure": result.failure.model_dump(mode="json")
                if result and result.failure
                else None,
            }
        )
        if args.export_dir:
            args.export_dir.mkdir(parents=True, exist_ok=True)
            (args.export_dir / (name + "-events.json")).write_text(
                json.dumps([event.model_dump(mode="json") for event in outcome.events], indent=2)
                + "\n"
            )
            if result:
                (args.export_dir / (name + ".json")).write_text(export_json(result))
                (args.export_dir / (name + ".md")).write_text(export_markdown(result))
    print(
        json.dumps(
            {
                "mode": "live" if args.live else "fixture",
                "main_provider": settings.llm_provider if args.live else "fake",
                "main_model": settings.llm_model if args.live else "fake",
                "reasoning_provider": settings.reasoning_llm_provider or settings.llm_provider
                if args.live
                else "fake",
                "reasoning_model": settings.reasoning_llm_model or settings.llm_model
                if args.live
                else "fake",
                "review_provider": settings.review_llm_provider if args.live else "fake",
                "review_model": settings.review_llm_model if args.live else "fake",
                "separate_reviewer_configured": bool(settings.review_llm_api_key)
                if args.live
                else True,
                "passed": okay,
                "cases": summary,
            },
            indent=2,
        )
    )
    return 0 if okay else 1


if __name__ == "__main__":
    raise SystemExit(main())
