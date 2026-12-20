"""Repeatable HTTP/job/checkpoint acceptance with explicitly fake providers."""

import argparse
import json
from pathlib import Path
from time import time
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from pydantic import SecretStr

from dubai_planner.api.app import create_app
from dubai_planner.api.security import session_signature
from dubai_planner.bootstrap import load_settings
from dubai_planner.config import ExecutionMode
from dubai_planner.jobs.store import JobStore
from dubai_planner.jobs.worker import JobWorker, default_workflow_factory


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export-dir", type=Path, default=Path("data/runtime/phase-4-demo"))
    args = parser.parse_args()
    args.export_dir.mkdir(parents=True, exist_ok=True)
    settings = load_settings(Path(__file__).resolve().parents[1]).model_copy(
        update={
            "execution_mode": ExecutionMode.FIXTURE,
            "backend_database_path": (args.export_dir / "planner.sqlite3").resolve(),
            "backend_service_token": SecretStr("fixture-backend-token-" + "x" * 32),
            "session_signing_secret": SecretStr("fixture-session-secret-" + "x" * 32),
        }
    )
    assert settings.backend_service_token and settings.session_signing_secret
    session, timestamp = uuid4(), int(time())
    headers = {
        "X-Backend-Service-Token": settings.backend_service_token.get_secret_value(),
        "X-Session-Id": str(session),
        "X-Session-Timestamp": str(timestamp),
        "X-Session-Signature": session_signature(
            session, timestamp, settings.session_signing_secret.get_secret_value()
        ),
        "Origin": settings.allowed_frontend_origins[0],
        "Idempotency-Key": str(uuid4()),
    }
    body = {
        "submission_id": str(uuid4()),
        "request_text": "Four days of Dubai culture, food and beaches",
        "structured_inputs": {
            "duration_days": 4,
            "total_budget_aed": "5000",
            "interests": ["culture", "local_food", "beaches"],
        },
    }
    checks: dict[str, bool] = {}
    app = create_app(settings, start_worker=False)
    with TestClient(app) as client:
        started = client.post("/v1/runs", headers=headers, json=body)
        run_id = started.json()["run_id"]
        checks["durable_enqueue"] = (
            started.status_code == 202 and started.json()["status"] == "queued"
        )
        checks["duplicate_start"] = (
            client.post("/v1/runs", headers=headers, json=body).json()["run_id"] == run_id
        )
        checks["lost_start_lookup"] = (
            client.get(f"/v1/submissions/{body['submission_id']}", headers=headers).json()["run_id"]
            == run_id
        )
        app.state.backend.worker.run_once()
        checks["four_day_result"] = (
            client.get(f"/v1/runs/{run_id}/result", headers=headers).json()["status"] == "completed"
        )
        for format, suffix in (("json", "json"), ("markdown", "md")):
            result = client.get(f"/v1/runs/{run_id}/export?format={format}", headers=headers)
            (args.export_dir / f"baseline.{suffix}").write_text(result.text)
        events = client.get(f"/v1/runs/{run_id}/events?limit=100", headers=headers).json()
        (args.export_dir / "baseline-events.json").write_text(json.dumps(events, indent=2) + "\n")
        missing = {"submission_id": str(uuid4()), "request_text": "Dubai trip"}
        clarification_id = client.post(
            "/v1/runs", headers={**headers, "Idempotency-Key": str(uuid4())}, json=missing
        ).json()["run_id"]
        app.state.backend.worker.run_once()
        paused = client.get(f"/v1/runs/{clarification_id}", headers=headers).json()
        checks["clarification"] = paused["status"] == "awaiting_input"
    app = create_app(settings, start_worker=False)
    with TestClient(app) as client:
        checks["restart_read"] = (
            client.get(f"/v1/runs/{run_id}/result", headers=headers).json()["status"] == "completed"
        )
        answers = {
            "submission_id": str(uuid4()),
            "run_version": paused["run_version"],
            "answers": [
                {"question_id": "duration_days", "answer": "4"},
                {"question_id": "total_budget_aed", "answer": "5000"},
            ],
        }
        resume_headers = {**headers, "Idempotency-Key": str(uuid4())}
        resumed = client.post(
            f"/v1/runs/{clarification_id}/clarifications", headers=resume_headers, json=answers
        )
        checks["duplicate_resume"] = (
            resumed.status_code == 202
            and client.post(
                f"/v1/runs/{clarification_id}/clarifications", headers=resume_headers, json=answers
            ).json()
            == resumed.json()
        )
        app.state.backend.worker.run_once()
        checks["restart_resume"] = (
            client.get(f"/v1/runs/{clarification_id}/result", headers=headers).json()["status"]
            == "completed"
        )
        other = uuid4()
        other_headers = {
            **headers,
            "X-Session-Id": str(other),
            "X-Session-Signature": session_signature(
                other, timestamp, settings.session_signing_secret.get_secret_value()
            ),
        }
        checks["session_isolation"] = (
            client.get(f"/v1/runs/{run_id}/result", headers=other_headers).status_code == 404
        )
        lease_body = {**body, "submission_id": str(uuid4())}
        lease_id = client.post(
            "/v1/runs", headers={**headers, "Idempotency-Key": str(uuid4())}, json=lease_body
        ).json()["run_id"]
        abandoned = app.state.backend.store.claim(settings.job_lease_seconds)
        assert abandoned and str(abandoned.run_id) == lease_id
    recovered = JobStore(
        settings.backend_database_path, clock=lambda: time() + settings.job_lease_seconds + 1
    )
    checks["lease_recovery"] = JobWorker(
        recovered, settings, default_workflow_factory(settings)
    ).run_once()
    checks["recovered_result"] = recovered.result(session, UUID(lease_id)).status == "completed"
    summary = {"mode": "fixture", "passed": all(checks.values()), "checks": checks}
    (args.export_dir / "verification.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
