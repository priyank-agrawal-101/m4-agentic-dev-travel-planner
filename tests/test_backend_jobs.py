from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
from time import sleep, time
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from dubai_planner.agents import parsing
from dubai_planner.agents.state import CandidateSelection, ParsedRequirements
from dubai_planner.agents.workflow import AgentWorkflow
from dubai_planner.api.app import create_app
from dubai_planner.api.contracts import StartRunRequest
from dubai_planner.api.security import session_signature
from dubai_planner.config import Settings
from dubai_planner.domain.errors import ConflictError, ExecutionLimitError
from dubai_planner.domain.ports import ResponseT
from dubai_planner.jobs.store import JobStore
from dubai_planner.jobs.worker import FencedSqliteSaver, JobWorker
from dubai_planner.services.planning import PlanningService


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        execution_mode="fixture",
        dataset_path=Path(__file__).resolve().parents[1] / "data/curated",
        backend_database_path=tmp_path / "jobs.sqlite3",
        backend_service_token="b" * 32,
        session_signing_secret="s" * 32,
    )


def headers(session: UUID, key: str | None = None, *, issued: int | None = None) -> dict[str, str]:
    issued = int(time()) if issued is None else issued
    return {
        "X-Backend-Service-Token": "b" * 32,
        "X-Session-Id": str(session),
        "X-Session-Timestamp": str(issued),
        "X-Session-Signature": session_signature(session, issued, "s" * 32),
        "Origin": "http://localhost:3000",
        "Idempotency-Key": key or str(uuid4()),
    }


def payload(*, complete: bool = True) -> dict[str, object]:
    return {
        "submission_id": str(uuid4()),
        "request_text": "Dubai culture, food and beaches",
        "structured_inputs": {
            "duration_days": 4,
            "total_budget_aed": "5000",
            "interests": ["culture", "local_food", "beaches"],
        }
        if complete
        else {},
    }


class Model:
    def __init__(self) -> None:
        self.calls = 0

    def generate(self, prompt: str, response_model: type[ResponseT]) -> ResponseT:
        self.calls += 1
        if response_model is ParsedRequirements:
            return response_model.model_validate({"destination": "Dubai"})
        assert response_model is CandidateSelection
        return response_model.model_validate(
            {
                "candidate_ids": ["kite_beach", "al_fahidi", "shindagha"],
                "summary": "Supported partial catalog shortlist",
            }
        )


class RevisionModel(Model):
    ids: tuple[str, ...] = ()
    research_calls = 0

    def generate(self, prompt: str, response_model: type[ResponseT]) -> ResponseT:
        if response_model is ParsedRequirements:
            return super().generate(prompt, response_model)
        self.calls += 1
        self.research_calls += 1
        cheap = self.research_calls > 1
        return response_model.model_validate(
            {
                "candidate_ids": [
                    key
                    for key in self.ids
                    if not cheap or key not in ("mosque", "etihad", "shindagha")
                ],
                "economical": cheap,
                "summary": "Supported budget substitution",
            }
        )


def factory(model: Model, *, cap: int = 12):
    def build(snapshot):
        if isinstance(model, RevisionModel):
            model.ids = tuple(snapshot.places)
        return AgentWorkflow(PlanningService(snapshot), model, call_cap=cap)

    return build


def test_start_response_loss_idempotency_and_stored_exports(settings: Settings) -> None:
    session, body, key, model = uuid4(), payload(), str(uuid4()), Model()
    auth = headers(session, key)
    with TestClient(
        create_app(settings, workflow_factory=factory(model), start_worker=False)
    ) as client:
        first = client.post("/v1/runs", headers=auth, json=body)
        assert first.status_code == 202 and first.json()["status"] == "queued"
        run_id = first.json()["run_id"]
        assert model.calls == 0
        found = client.get(f"/v1/submissions/{body['submission_id']}", headers=auth)
        assert found.json()["run_id"] == run_id
        assert client.post("/v1/runs", headers=auth, json=body).json()["run_id"] == run_id
        changed = {**body, "request_text": "Changed request"}
        assert client.post("/v1/runs", headers=auth, json=changed).status_code == 409
        assert client.app.state.backend.worker.run_once()
        status = client.get(f"/v1/runs/{run_id}", headers=auth)
        assert status.json()["status"] == "completed" and status.json()["run_version"] == 2
        result = client.get(f"/v1/runs/{run_id}/result", headers=auth)
        assert result.json()["status"] == "completed" and len(result.json()["days"]) == 4
        exported = client.get(f"/v1/runs/{run_id}/export", headers=auth)
        assert exported.json() == result.json()
        markdown = client.get(f"/v1/runs/{run_id}/export?format=markdown", headers=auth)
        assert "completed" in markdown.text and "text/markdown" in markdown.headers["content-type"]
        pdf = client.get(f"/v1/runs/{run_id}/export?format=pdf", headers=auth)
        assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")
        assert pdf.headers["content-type"] == "application/pdf"
        assert ".pdf" in pdf.headers["content-disposition"]
        assert pdf.headers["cache-control"] == "no-store"
        assert "attachment" in exported.headers["content-disposition"]
        assert all(
            r.headers["cache-control"] == "no-store" for r in (found, status, result, exported)
        )
        assert model.calls == 2
        assert not client.app.state.backend.worker.run_once()
    with TestClient(
        create_app(settings, workflow_factory=factory(model), start_worker=False)
    ) as restarted:
        assert restarted.get(f"/v1/runs/{run_id}/result", headers=auth).json() == result.json()
        assert model.calls == 2


def test_cursor_recovery_is_bounded_ordered_and_read_only(settings: Settings) -> None:
    auth, model = headers(uuid4()), Model()
    with TestClient(
        create_app(settings, workflow_factory=factory(model), start_worker=False)
    ) as client:
        run_id = client.post("/v1/runs", headers=auth, json=payload()).json()["run_id"]
        client.app.state.backend.worker.run_once()
        seen, cursor = [], 0
        while True:
            response = client.get(f"/v1/runs/{run_id}/events?after={cursor}&limit=3", headers=auth)
            page = response.json()
            seen.extend(page["events"])
            assert len(page["events"]) <= 3
            assert page["next_cursor"] >= cursor
            cursor = page["next_cursor"]
            if not page["has_more"]:
                break
        assert [e["sequence"] for e in seen] == list(range(1, len(seen) + 1))
        assert len({e["event_id"] for e in seen}) == len(seen)
        assert model.calls == 2
        assert client.get(f"/v1/runs/{run_id}/events?limit=101", headers=auth).status_code == 422
        assert client.get(f"/v1/runs/{run_id}/events?after=-1", headers=auth).status_code == 422


def test_clarification_survives_restart_and_duplicate_resume(settings: Settings) -> None:
    auth, model = headers(uuid4()), Model()
    with TestClient(
        create_app(settings, workflow_factory=factory(model), start_worker=False)
    ) as client:
        run_id = client.post("/v1/runs", headers=auth, json=payload(complete=False)).json()[
            "run_id"
        ]
        client.app.state.backend.worker.run_once()
        status = client.get(f"/v1/runs/{run_id}", headers=auth).json()
        assert status["status"] == "awaiting_input" and model.calls == 1
    auth = headers(UUID(auth["X-Session-Id"]))
    body = {
        "submission_id": str(uuid4()),
        "run_version": status["run_version"],
        "answers": [
            {"question_id": "duration_days", "answer": "4"},
            {"question_id": "total_budget_aed", "answer": "5000"},
        ],
    }
    with TestClient(
        create_app(settings, workflow_factory=factory(model), start_worker=False)
    ) as client:
        stale = {**body, "run_version": 1}
        assert (
            client.post(
                f"/v1/runs/{run_id}/clarifications",
                headers=headers(UUID(auth["X-Session-Id"])),
                json=stale,
            ).status_code
            == 409
        )
        invalid = {**body, "answers": [{"question_id": "duration_days", "answer": "4"}]}
        assert (
            client.post(f"/v1/runs/{run_id}/clarifications", headers=auth, json=invalid).status_code
            == 422
        )
        accepted = client.post(f"/v1/runs/{run_id}/clarifications", headers=auth, json=body)
        assert accepted.status_code == 202
        assert (
            client.post(f"/v1/runs/{run_id}/clarifications", headers=auth, json=body).json()
            == accepted.json()
        )
        client.app.state.backend.worker.run_once()
        assert client.get(f"/v1/runs/{run_id}", headers=auth).json()["status"] == "completed"
        assert (
            client.post(f"/v1/runs/{run_id}/clarifications", headers=auth, json=body).json()
            == accepted.json()
        )
        conflict = {
            **body,
            "answers": [
                {"question_id": "duration_days", "answer": "3"},
                {"question_id": "total_budget_aed", "answer": "5000"},
            ],
        }
        assert (
            client.post(
                f"/v1/runs/{run_id}/clarifications", headers=auth, json=conflict
            ).status_code
            == 409
        )
        assert model.calls == 2


def test_every_private_endpoint_requires_session_ownership(settings: Settings) -> None:
    auth, other, model, body = headers(uuid4()), headers(uuid4()), Model(), payload()
    with TestClient(
        create_app(settings, workflow_factory=factory(model), start_worker=False)
    ) as client:
        run_id = client.post("/v1/runs", headers=auth, json=body).json()["run_id"]
        client.app.state.backend.worker.run_once()
        for path in (
            f"/v1/runs/{run_id}",
            f"/v1/runs/{run_id}/events",
            f"/v1/runs/{run_id}/result",
            f"/v1/runs/{run_id}/export",
            f"/v1/runs/{run_id}/export?format=pdf",
            f"/v1/submissions/{body['submission_id']}",
        ):
            denied = client.get(path, headers=other)
            assert denied.status_code == 404 and "Owned record" in denied.json()["error"]["message"]
            assert denied.headers["cache-control"] == "no-store"
        clarification = {
            "submission_id": str(uuid4()),
            "run_version": 2,
            "answers": [{"question_id": "duration_days", "answer": "4"}],
        }
        assert (
            client.post(
                f"/v1/runs/{run_id}/clarifications", headers=other, json=clarification
            ).status_code
            == 404
        )
        assert client.get(f"/v1/runs/{run_id}").status_code == 401
        spoof = {**auth, "X-Session-Id": other["X-Session-Id"]}
        assert client.get(f"/v1/runs/{run_id}", headers=spoof).status_code == 401
        expired = headers(UUID(auth["X-Session-Id"]), issued=int(time()) - 301)
        assert client.get(f"/v1/runs/{run_id}", headers=expired).status_code == 401
        assert (
            client.post(
                "/v1/runs", headers={**auth, "Origin": "https://untrusted.example"}, json=payload()
            ).status_code
            == 401
        )
        assert model.calls == 2


def test_generation_limits_payload_limits_and_sanitized_errors(settings: Settings) -> None:
    auth = headers(uuid4())
    with TestClient(create_app(settings, start_worker=False)) as client:
        for _ in range(2):
            assert (
                client.post(
                    "/v1/runs", headers=headers(UUID(auth["X-Session-Id"])), json=payload()
                ).status_code
                == 202
            )
        assert (
            client.post(
                "/v1/runs", headers=headers(UUID(auth["X-Session-Id"])), json=payload()
            ).status_code
            == 429
        )
        assert client.post("/v1/runs", headers=auth, content="x" * 70000).status_code == 413
        malformed = {
            "submission_id": str(uuid4()),
            "request_text": "secret-user-text",
            "session_id": "spoof",
        }
        invalid = client.post("/v1/runs", headers=auth, json=malformed)
        assert invalid.status_code == 422 and "secret-user-text" not in invalid.text
        assert client.get("/health").json()["execution_mode"] == "fixture"


def test_parallel_duplicate_submissions_and_exclusive_claims(settings: Settings) -> None:
    with TestClient(create_app(settings, start_worker=False)) as client:
        store = client.app.state.backend.store
        request = StartRunRequest.model_validate(payload())
        session, key = uuid4(), str(uuid4())

        def enqueue(_: int):
            return store.enqueue(session, key, request, client.app.state.backend.snapshot_id).run_id

        with ThreadPoolExecutor(max_workers=8) as pool:
            ids = tuple(pool.map(enqueue, range(8)))
        assert len(set(ids)) == 1
        claim = store.claim(20)
        assert claim and store.claim(20) is None
        with pytest.raises(ConflictError):
            store.enqueue(
                session,
                key,
                request.model_copy(update={"request_text": "changed"}),
                client.app.state.backend.snapshot_id,
            )


class SimulatedCrash(BaseException):
    pass


@pytest.mark.parametrize(
    "cap,expected_status,expected_calls", [(12, "completed", 3), (1, "failed", 1)]
)
def test_crash_after_model_call_preserves_durable_budget_and_event_ids(
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    cap: int,
    expected_status: str,
    expected_calls: int,
) -> None:
    model, auth = Model(), headers(uuid4())
    with TestClient(
        create_app(settings, workflow_factory=factory(model, cap=cap), start_worker=False)
    ) as client:
        run_id = UUID(client.post("/v1/runs", headers=auth, json=payload()).json()["run_id"])
        worker, store = client.app.state.backend.worker, client.app.state.backend.store
        original = parsing.parse_request

        def crashed(state, runtime):
            original(state, runtime)
            raise SimulatedCrash()

        with monkeypatch.context() as patch:
            patch.setattr(parsing, "parse_request", crashed)
            with pytest.raises(SimulatedCrash):
                worker.run_once()
        abandoned = store.read(run_id)
        assert abandoned.model_calls == 1 and abandoned.result_json is None
        restarted = JobStore(settings.backend_database_path, clock=lambda: time() + 21)
        recovered = JobWorker(restarted, settings, factory(model, cap=cap))
        assert recovered.run_once()
        result = restarted.result(UUID(auth["X-Session-Id"]), run_id)
        assert result.status == expected_status
        assert (
            restarted.read(run_id).model_calls == expected_calls and model.calls == expected_calls
        )
        if cap == 1:
            assert result.failure.code == "execution_limit"
        events = restarted.all_events(run_id)
        assert len({e.event_id for e in events}) == len(events)
        assert [e.sequence for e in events] == list(range(1, len(events) + 1))
        with pytest.raises(ExecutionLimitError):
            restarted.reserve_call(run_id, abandoned.lease_owner, 12)


@pytest.mark.parametrize(
    "budget,expected_calls,expected_revisions", [("5000", 2, 0), ("3400", 3, 1)]
)
def test_terminal_checkpoint_reconciles_without_model_regeneration(
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    budget: str,
    expected_calls: int,
    expected_revisions: int,
) -> None:
    auth, model = headers(uuid4()), RevisionModel() if budget == "3400" else Model()
    with TestClient(
        create_app(settings, workflow_factory=factory(model), start_worker=False)
    ) as client:
        body = payload()
        body["structured_inputs"]["total_budget_aed"] = budget
        run_id = UUID(client.post("/v1/runs", headers=auth, json=body).json()["run_id"])
        worker, store = client.app.state.backend.worker, client.app.state.backend.store

        def crashed(*args, **kwargs):
            raise SimulatedCrash()

        with monkeypatch.context() as patch:
            patch.setattr(store, "finish", crashed)
            with pytest.raises(SimulatedCrash):
                worker.run_once()
        assert model.calls == expected_calls and store.read(run_id).result_json is None
        restarted = JobStore(settings.backend_database_path, clock=lambda: time() + 21)
        assert JobWorker(restarted, settings, factory(model)).run_once()
        result = restarted.result(UUID(auth["X-Session-Id"]), run_id)
        assert result.status == "completed" and len(result.revisions) == expected_revisions
        if expected_revisions:
            assert (
                result.revisions[0].before_total_aed > 3400 >= result.revisions[0].after_total_aed
            )
        assert (
            model.calls == expected_calls
            and not JobWorker(restarted, settings, factory(model)).run_once()
        )


def test_expired_worker_cannot_write_checkpoints_or_events(settings: Settings) -> None:
    with TestClient(create_app(settings, start_worker=False)) as client:
        store = client.app.state.backend.store
        request = StartRunRequest.model_validate(payload())
        run_id = store.enqueue(uuid4(), "one", request, client.app.state.backend.snapshot_id).run_id
        claim = store.claim(20)
        assert claim and claim.lease_owner
        store.clock = lambda: time() + 21
        replacement = store.claim(20)
        assert replacement and replacement.lease_owner != claim.lease_owner
        with store.connect() as conn:
            saver = FencedSqliteSaver(conn, store, run_id, claim.lease_owner)
            with pytest.raises(ExecutionLimitError), saver.cursor():
                raise AssertionError("Expired worker reached the write")
        assert store.read(run_id).model_calls == 0


def test_managed_worker_is_independent_of_http_request_lifetime(settings: Settings) -> None:
    entered, released = Event(), Event()

    class SlowModel(Model):
        def generate(self, prompt: str, response_model: type[ResponseT]) -> ResponseT:
            if response_model is ParsedRequirements:
                entered.set()
                assert released.wait(3)
            return super().generate(prompt, response_model)

    model, auth = SlowModel(), headers(uuid4())
    with TestClient(create_app(settings, workflow_factory=factory(model))) as client:
        response = client.post("/v1/runs", headers=auth, json=payload())
        assert response.status_code == 202 and entered.wait(2)
        run_id = response.json()["run_id"]
        assert client.get(f"/v1/runs/{run_id}", headers=auth).json()["status"] == "running"
        assert client.get(f"/v1/runs/{run_id}/result", headers=auth).status_code == 404
        released.set()
        deadline = time() + 3
        while time() < deadline:
            status = client.get(f"/v1/runs/{run_id}", headers=auth).json()["status"]
            if status == "completed":
                break
            sleep(0.01)
        assert status == "completed" and model.calls == 2
    assert not client.app.state.backend.worker.thread.is_alive()


def test_retention_removes_private_runs_and_checkpoints(settings: Settings) -> None:
    auth = headers(uuid4())
    with TestClient(create_app(settings, start_worker=False)) as client:
        run_id = UUID(client.post("/v1/runs", headers=auth, json=payload()).json()["run_id"])
        worker, store = client.app.state.backend.worker, client.app.state.backend.store
        worker.run_once()
        with store.connect() as conn:
            assert conn.execute(
                "SELECT COUNT(*) FROM checkpoints WHERE thread_id=?", (str(run_id),)
            ).fetchone()[0]
        store.clock = lambda: time() + 25 * 3600
        assert store.cleanup(24) == 1
        with store.connect() as conn:
            for table in ("runs", "events", "submissions", "checkpoints", "writes"):
                assert conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0


def test_recovery_does_not_reapply_answers_to_a_later_clarification_round(
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    auth, model = headers(uuid4()), Model()
    with TestClient(
        create_app(settings, workflow_factory=factory(model), start_worker=False)
    ) as client:
        body = payload(complete=False)
        body["structured_inputs"] = {"start_date": "2026-12-01", "end_date": "2026-12-03"}
        run_id = UUID(client.post("/v1/runs", headers=auth, json=body).json()["run_id"])
        worker, store = client.app.state.backend.worker, client.app.state.backend.store
        worker.run_once()
        record = store.read(run_id)
        answers = {
            "submission_id": str(uuid4()),
            "run_version": record.run_version,
            "answers": [
                {"question_id": "duration_days", "answer": "4"},
                {"question_id": "total_budget_aed", "answer": "5000"},
            ],
        }
        resume_auth = headers(UUID(auth["X-Session-Id"]))
        assert (
            client.post(
                f"/v1/runs/{run_id}/clarifications", headers=resume_auth, json=answers
            ).status_code
            == 202
        )

        def crashed(*args, **kwargs):
            raise SimulatedCrash()

        with monkeypatch.context() as patch:
            patch.setattr(store, "finish", crashed)
            with pytest.raises(SimulatedCrash):
                worker.run_once()
        restarted = JobStore(settings.backend_database_path, clock=lambda: time() + 21)
        assert JobWorker(restarted, settings, factory(model)).run_once()
        record = restarted.read(run_id)
        assert record.status == "awaiting_input" and record.clarification_round == 1
        assert model.calls == 1 and [q.question_id for q in record.questions] == ["duration_days"]


def test_recovery_uses_pinned_catalog_without_reading_published_files(settings: Settings) -> None:
    auth, model = headers(uuid4()), Model()
    with TestClient(
        create_app(settings, workflow_factory=factory(model), start_worker=False)
    ) as client:
        run_id = UUID(client.post("/v1/runs", headers=auth, json=payload()).json()["run_id"])
    offline = settings.model_copy(
        update={"dataset_path": settings.backend_database_path.parent / "missing"}
    )
    store = JobStore(settings.backend_database_path)
    assert JobWorker(store, offline, factory(model)).run_once()
    assert store.result(UUID(auth["X-Session-Id"]), run_id).status == "completed"


@pytest.mark.parametrize("pace", ["balanced", "relaxed"])
def test_seven_day_beach_trip_includes_all_essential_meals(settings: Settings, pace: str) -> None:
    auth = headers(uuid4())
    body = {
        "submission_id": str(uuid4()),
        "request_text": "Seven days in Dubai for two adults with an AED 10000 party budget",
        "structured_inputs": {
            "duration_days": 7,
            "total_budget_aed": "10000",
            "travelers": 2,
            "interests": ["beaches"],
            "accommodation_preference": "affordable",
            "pace": pace,
        },
    }
    with TestClient(create_app(settings, start_worker=False)) as client:
        started = client.post("/v1/runs", headers=auth, json=body)
        assert started.status_code == 202
        run_id = started.json()["run_id"]
        assert client.app.state.backend.worker.run_once()
        response = client.get(f"/v1/runs/{run_id}/result", headers=auth)
        assert response.status_code == 200
        result = response.json()
        assert result["status"] == "completed"
        assert len(result["days"]) == 7
        assert result["requirements"]["travelers"] == 2
        assert result["requirements"]["pace"] == pace
        assert float(result["budget"]["planning_total_aed"]) <= 10000
        assert not any(i["severity"] == "blocking" for i in result["review"]["issues"])
        costs = {line["cost_line_id"]: line for line in result["cost_lines"]}
        for day in result["days"]:
            meals = [stop for stop in day["stops"] if stop["role"] == "meal"]
            assert len(meals) == 3
            assert all(stop["end"] <= "21:30:00" for stop in meals)
            for stop in meals:
                assert stop["cost_line_ids"]
                assert all(costs[key]["quantity"] == "2" for key in stop["cost_line_ids"])
