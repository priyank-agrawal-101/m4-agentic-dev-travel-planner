import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from pydantic import ValidationError

from dubai_planner.api.contracts import (
    EventsResponse,
    EventType,
    ExecutionEvent,
    RunStatusResponse,
    StartRunRequest,
)
from dubai_planner.api.openapi import build_openapi_contract
from dubai_planner.domain.common import JobStatus, PlanningStatus


def test_start_allows_missing_essentials_for_later_clarification() -> None:
    request = StartRunRequest(submission_id=uuid4(), request_text="Plan a cultural trip to Dubai")
    assert request.structured_inputs.duration_days is None
    assert request.structured_inputs.total_budget_aed is None


def test_start_rejects_blank_or_untrusted_fields() -> None:
    with pytest.raises(ValidationError):
        StartRunRequest(submission_id=uuid4(), request_text="  ")
    with pytest.raises(ValidationError):
        StartRunRequest.model_validate(
            {"submission_id": str(uuid4()), "request_text": "Dubai", "session_id": "spoofed"}
        )


def test_queued_status_is_distinct_from_completed_result() -> None:
    queued = RunStatusResponse(run_id=uuid4(), status=JobStatus.QUEUED, run_version=1)
    assert queued.result_available is False
    with pytest.raises(ValidationError):
        RunStatusResponse(
            run_id=uuid4(), status=JobStatus.QUEUED, run_version=1, result_available=True
        )
    with pytest.raises(ValidationError):
        RunStatusResponse(run_id=uuid4(), status=JobStatus.COMPLETED, run_version=1)


def test_events_require_aware_times_and_honest_outcomes() -> None:
    payload = {
        "event_id": str(uuid4()),
        "run_id": str(uuid4()),
        "sequence": 1,
        "attempt": 0,
        "event_type": "run_completed",
        "timestamp": "2026-12-19T10:00:00",
        "summary": "Complete",
        "outcome": "completed",
    }
    with pytest.raises(ValidationError):
        ExecutionEvent.model_validate(payload)
    payload["timestamp"] = "2026-12-19T10:00:00Z"
    payload["outcome"] = "constraints_unresolved"
    with pytest.raises(ValidationError):
        ExecutionEvent.model_validate(payload)


def test_event_pages_reject_duplicate_cursors_and_other_runs() -> None:
    run_id = uuid4()
    event = ExecutionEvent(
        event_id=uuid4(),
        run_id=run_id,
        sequence=2,
        attempt=0,
        event_type=EventType.RUN_COMPLETED,
        timestamp=datetime.now(UTC),
        summary="Stored result",
        outcome=PlanningStatus.COMPLETED,
    )
    with pytest.raises(ValidationError):
        EventsResponse(run_id=run_id, events=(event,), next_cursor=1)
    with pytest.raises(ValidationError):
        EventsResponse(run_id=run_id, events=(event, event), next_cursor=2)
    with pytest.raises(ValidationError):
        EventsResponse(run_id=uuid4(), events=(event,), next_cursor=2)


def test_generated_contract_references_resolve_and_are_checked_in() -> None:
    schema = build_openapi_contract()
    assert schema["openapi"] == "3.1.0"
    assert schema["x-implementation-stage"] == "phase-4-backend"

    def visit(value: object) -> None:
        if isinstance(value, dict):
            if "$ref" in value:
                target: object = schema
                for component in value["$ref"].removeprefix("#/").split("/"):
                    assert isinstance(target, dict)
                    target = target[component]
            for item in value.values():
                visit(item)
        elif isinstance(value, list):
            for item in value:
                visit(item)

    visit(schema)
    artifact = Path(__file__).resolve().parents[1] / "contracts/openapi.json"
    assert json.loads(artifact.read_text()) == schema
