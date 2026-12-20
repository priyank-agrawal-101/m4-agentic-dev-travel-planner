"""Replay the Phase 6 matrix offline, or evaluate three bounded live requests."""

import argparse
import json
import subprocess
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from dubai_planner.adapters.fakes import FakeStructuredModelClient
from dubai_planner.agents.workflow import AgentWorkflow, WorkflowOutcome
from dubai_planner.api.contracts import StartRunRequest, StructuredInputs
from dubai_planner.bootstrap import build_agent_workflow, build_planning_service, load_settings
from dubai_planner.domain.itinerary import StopRole
from dubai_planner.services.exports import export_json, export_markdown

ROOT = Path(__file__).resolve().parents[1]

# These exercise controlled faults, durable HTTP/checkpoints and actual browser behavior.
TEST_GROUPS = {
    "AC-08": ["tests/test_schedule.py"],
    "AC-09": ["tests/test_catalog.py", "tests/test_schedule.py"],
    "AC-10": [
        "tests/test_agent_workflow.py::test_degraded_reasoner_falls_back_once_with_an_observable_event",
        "tests/test_backend_jobs.py::test_managed_worker_is_independent_of_http_request_lifetime",
    ],
    "AC-11": [
        "tests/test_backend_jobs.py::test_start_response_loss_idempotency_and_stored_exports",
        "tests/test_backend_jobs.py::test_clarification_survives_restart_and_duplicate_resume",
        "tests/test_backend_jobs.py::test_parallel_duplicate_submissions_and_exclusive_claims",
    ],
    "AC-12": [
        "tests/test_backend_jobs.py::test_crash_after_model_call_preserves_durable_budget_and_event_ids",
        "tests/test_backend_jobs.py::test_terminal_checkpoint_reconciles_without_model_regeneration",
        "tests/test_backend_jobs.py::test_recovery_uses_pinned_catalog_without_reading_published_files",
        "tests/test_backend_jobs.py::test_retention_removes_private_runs_and_checkpoints",
    ],
    "AC-13": ["tests/test_backend_jobs.py::test_every_private_endpoint_requires_session_ownership"],
}


def measure(
    name: str, outcome: WorkflowOutcome, elapsed: float, directory: Path
) -> dict[str, object]:
    result = outcome.result
    nodes: dict[str, list[float]] = {}
    for event in outcome.events:
        if event.duration_ms is not None and event.node:
            nodes.setdefault(event.node, []).append(round(event.duration_ms, 2))
    row: dict[str, object] = {
        "case": name,
        "status": result.status if result else "clarification_required",
        "wall_seconds": round(elapsed, 3),
        "node_duration_ms": nodes,
        "model_calls": outcome.model_calls,
        "revisions": len(result.revisions) if result else 0,
        "fallbacks": sum(e.event_type == "data_fallback" for e in outcome.events),
        "total_aed": str(result.budget.planning_total_aed) if result and result.budget else None,
        "days": len(result.days) if result else 0,
        "blocking_issue_codes": sorted(
            {i.code.value for i in result.review.issues if i.severity == "blocking"}
        )
        if result and result.review
        else [],
        "failure": result.failure.model_dump(mode="json") if result and result.failure else None,
    }
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{name}-events.json").write_text(
        json.dumps([e.model_dump(mode="json") for e in outcome.events], indent=2) + "\n"
    )
    if result:
        (directory / f"{name}.json").write_text(export_json(result))
        (directory / f"{name}.md").write_text(export_markdown(result))
    return row


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Opt in to at most three live runs")
    parser.add_argument(
        "--case",
        choices=("AC-01", "AC-02", "AC-03"),
        help="Evaluate one live case after an observed provider failure",
    )
    parser.add_argument(
        "--main-provider-roles",
        action="store_true",
        help="Explicitly configure separate destination/reviewer clients on the main provider",
    )
    parser.add_argument(
        "--browser", action="store_true", help="Run the built frontend's browser matrix"
    )
    parser.add_argument("--export-dir", type=Path)
    args = parser.parse_args()
    if args.main_provider_roles and not args.live:
        parser.error("--main-provider-roles requires --live")
    if args.case and not args.live:
        parser.error("--case requires --live")
    directory = args.export_dir or ROOT / "data/runtime" / (
        "phase-6-live" if args.live else "phase-6-acceptance"
    )
    settings = load_settings(ROOT)
    if args.main_provider_roles:
        settings = settings.model_copy(
            update={
                "review_llm_provider": settings.llm_provider,
                "review_llm_model": settings.llm_model,
                "review_llm_api_key": settings.llm_api_key,
                "reasoning_llm_provider": None,
                "reasoning_llm_model": None,
                "reasoning_llm_api_key": None,
            }
        )
    service = build_planning_service(settings)
    ids = list(service.snapshot.places)
    full = {"candidate_ids": ids, "summary": "Controlled supported catalog choices"}
    cheap = {
        "candidate_ids": [i for i in ids if i not in ("mosque", "etihad", "shindagha")],
        "economical": True,
        "summary": "Controlled supported lower-cost alternatives",
    }
    cases: list[dict[str, object]] = []
    checks: dict[str, bool] = {}
    for days in (4, 1, 7):
        key = {4: "AC-01", 1: "AC-02", 7: "AC-03"}[days]
        if args.case and key != args.case:
            continue
        budget = "15000" if days == 7 else "5000"
        parsed = {
            "destination": "Dubai",
            "duration_days": days,
            "total_budget_aed": budget,
            "travelers": 1,
            "interests": ["culture", "local_food", "beaches"],
        }
        text = (
            f"Plan {days} days in Dubai for one adult, total party budget AED {budget} "
            "excluding flights. I enjoy culture, local food and beaches; "
            "use affordable accommodation."
        )
        workflow = (
            build_agent_workflow(settings)
            if args.live
            else AgentWorkflow(service, FakeStructuredModelClient((parsed, full, cheap, cheap)))
        )
        started = perf_counter()
        outcome = workflow.start(StartRunRequest(submission_id=uuid4(), request_text=text))
        result = outcome.result
        passed = bool(result and result.status == "completed" and len(result.days) == days)
        if result and result.budget:
            passed &= result.budget.planning_total_aed <= int(budget)
            passed &= (
                sum(c.amount.high for c in result.budget.categories) == result.budget.subtotal.high
            )
            passed &= result.budget.planning_total_aed == (
                result.budget.subtotal.high + result.budget.contingency_aed
            )
            places = [s.place_id for d in result.days for s in d.stops if s.place_id]
            passed &= all(p in service.snapshot.places for p in places)
            attractions = [
                s.place_id for d in result.days for s in d.stops if s.role == StopRole.ATTRACTION
            ]
            passed &= len(attractions) == len(set(attractions))
            passed &= all(any(s.role == StopRole.ATTRACTION for s in d.stops) for d in result.days)
            covered = {i for p in places for i in service.snapshot.get_place(p).interests}
            # A one-day trip cannot guarantee all three interests; preserve warnings honestly.
            if days != 1:
                passed &= bool(
                    result.requirements and set(result.requirements.interests) <= covered
                )
            passed &= bool(result.sources and result.assumptions)
            passed &= (
                (result.accommodation is None)
                if days == 1
                else bool(result.accommodation and result.accommodation.nights == days - 1)
            )
        else:
            passed = False
        row = measure(key, outcome, perf_counter() - started, directory)
        row["passed"] = passed
        cases.append(row)
        checks[key] = passed
        print(json.dumps(row), flush=True)
    if not args.live:
        baseline = {
            "destination": "Dubai",
            "duration_days": 4,
            "total_budget_aed": "5000",
            "interests": ["culture", "local_food", "beaches"],
        }
        scenarios: list[
            tuple[str, dict[str, object], StructuredInputs | None, dict[str, str] | None, str]
        ] = [
            (
                "AC-04",
                {"destination": "Dubai"},
                None,
                {"duration_days": "4", "total_budget_aed": "5000"},
                "completed",
            ),
            (
                "AC-05",
                baseline,
                StructuredInputs(duration_days=1),
                {"duration_days": "4"},
                "completed",
            ),
            ("AC-06", {**baseline, "total_budget_aed": "3400"}, None, None, "completed"),
            (
                "AC-07-budget",
                {**baseline, "total_budget_aed": "1"},
                None,
                None,
                "constraints_unresolved",
            ),
            (
                "AC-07-constraint",
                {**baseline, "hard_constraints": ["Wheelchair accessible throughout"]},
                None,
                None,
                "constraints_unresolved",
            ),
            ("AC-15-destination", {"destination": "Paris"}, None, None, "unsupported_request"),
            (
                "AC-15-duration",
                {"destination": "Dubai", "duration_days": 8},
                None,
                None,
                "unsupported_request",
            ),
        ]
        for key, fixture_parsed, inputs, answers, expected in scenarios:
            workflow = AgentWorkflow(
                service, FakeStructuredModelClient((fixture_parsed, full, cheap, cheap))
            )
            started = perf_counter()
            paused = outcome = workflow.start(
                StartRunRequest(
                    submission_id=uuid4(),
                    request_text="Controlled acceptance request",
                    structured_inputs=inputs or StructuredInputs(),
                )
            )
            passed = True
            if answers:
                passed = paused.result is None and {q.field for q in paused.questions} == set(
                    answers
                )
                outcome = workflow.resume(paused.run_id, answers)
                passed &= outcome.run_id == paused.run_id
            result = outcome.result
            passed &= bool(
                result
                and result.status == expected
                and outcome.attempt <= 2
                and outcome.model_calls <= 12
            )
            if result and key == "AC-06":
                passed &= bool(
                    result.revisions
                    and result.revisions[0].before_total_aed
                    and result.revisions[0].before_total_aed > 3400
                    and result.revisions[0].after_total_aed
                    and result.revisions[0].after_total_aed <= 3400
                    and "BUDGET_EXCEEDED" in result.revisions[0].issue_codes
                )
            if result and key == "AC-07-budget":
                passed &= bool(
                    result.requirements
                    and result.requirements.total_budget_aed == 1
                    and result.days
                )
            row = measure(key, outcome, perf_counter() - started, directory)
            row["passed"] = passed
            checks[key] = passed
            cases.append(row)
        for key, tests in TEST_GROUPS.items():
            completed = subprocess.run(
                [str(ROOT / ".venv/bin/python"), "-m", "pytest", "-q", *tests],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            checks[key] = completed.returncode == 0
            (directory / f"{key}-tests.txt").write_text(completed.stdout + completed.stderr)
    if args.browser:
        completed = subprocess.run(["npm", "test"], cwd=ROOT / "frontend", text=True, check=False)
        checks["AC-14-browser"] = completed.returncode == 0
    summary = {
        "mode": "live" if args.live else "fixture",
        "main_provider_roles": args.main_provider_roles,
        "main_provider": settings.llm_provider if args.live else "fake",
        "main_model": settings.llm_model if args.live else "fake",
        "review_provider": settings.review_llm_provider if args.live else None,
        "review_model": settings.review_llm_model if args.live else None,
        "schema_version": "1.1.0",
        "dataset_version": service.snapshot.manifest.dataset_version,
        "snapshot_id": service.snapshot.snapshot_id,
        "optional_enrichment": settings.enable_external_place_enrichment,
        "weather": settings.enable_weather,
        "passed": all(checks.values()),
        "browser_executed": args.browser,
        "checks": checks,
        "cases": cases,
        "hosted": False,
    }
    (directory / "verification.json").write_text(json.dumps(summary, indent=2) + "\n")
    if args.browser:
        (directory / "verification-browser.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
