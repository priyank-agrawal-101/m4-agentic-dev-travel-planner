"""FastAPI transport over durably enqueued, session-owned backend jobs."""

import asyncio
import sqlite3
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Annotated, Literal, cast
from uuid import UUID

from fastapi import Depends, FastAPI, Header, Query, Request, Security
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.security import APIKeyHeader

from dubai_planner import __version__
from dubai_planner.adapters.json_catalog import JsonCatalog
from dubai_planner.api.contracts import (
    ClarificationRequest,
    ClarificationResponse,
    ErrorResponse,
    EventsResponse,
    HealthResponse,
    RunStatusResponse,
    StartRunRequest,
    StartRunResponse,
    SubmissionResponse,
)
from dubai_planner.api.security import validate_backend_secrets, verify_session
from dubai_planner.bootstrap import load_catalog, load_settings
from dubai_planner.config import Settings
from dubai_planner.domain.errors import (
    AccessDeniedError,
    ConflictError,
    ErrorCode,
    FailureDetail,
    RateLimitError,
    RecordNotFoundError,
)
from dubai_planner.domain.result import PlanningResult
from dubai_planner.jobs.store import JobStore
from dubai_planner.jobs.worker import JobWorker, WorkflowFactory, default_workflow_factory
from dubai_planner.services.exports import export_json, export_markdown
from dubai_planner.services.pdf_export import export_pdf


@dataclass(frozen=True)
class Backend:
    settings: Settings
    store: JobStore
    worker: JobWorker
    snapshot_id: str


def backend(request: Request) -> Backend:
    return cast(Backend, request.app.state.backend)


service_token = APIKeyHeader(
    name="X-Backend-Service-Token", auto_error=False, scheme_name="BackendServiceToken"
)


def authorize(
    request: Request,
    token: Annotated[str | None, Security(service_token)],
    session_id: Annotated[str | None, Header(alias="X-Session-Id", max_length=36)] = None,
    timestamp: Annotated[str | None, Header(alias="X-Session-Timestamp", max_length=20)] = None,
    signature: Annotated[str | None, Header(alias="X-Session-Signature", max_length=64)] = None,
) -> UUID:
    settings = backend(request).settings
    sid = verify_session(settings, token, session_id, timestamp, signature)
    if request.method in ("POST", "PUT", "DELETE", "PATCH"):
        if request.headers.get("origin") not in settings.allowed_frontend_origins:
            raise AccessDeniedError("Allowed frontend origin required")
    return sid


Session = Annotated[UUID, Depends(authorize)]
IdempotencyKey = Annotated[
    str,
    Header(alias="Idempotency-Key", min_length=1, max_length=120, pattern=r"^[A-Za-z0-9_.:-]+$"),
]


def error_response(status: int, code: ErrorCode, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        headers={"Cache-Control": "no-store"},
        content=ErrorResponse(error=FailureDetail(code=code, message=message)).model_dump(
            mode="json"
        ),
    )


def create_app(
    settings: Settings | None = None,
    *,
    workflow_factory: WorkflowFactory | None = None,
    start_worker: bool = True,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        configured = settings or load_settings()
        validate_backend_secrets(configured)
        snapshot = load_catalog(configured)
        files = {"manifest.json": (configured.dataset_path / "manifest.json").read_text()}
        files.update(
            {
                item.name: (configured.dataset_path / item.name).read_text()
                for item in snapshot.manifest.files
            }
        )
        restored = JsonCatalog.from_files(
            {name: content.encode() for name, content in files.items()}
        )
        if restored.snapshot_id != snapshot.snapshot_id:
            raise ValueError("Catalog changed during backend startup")
        store = JobStore(configured.backend_database_path)
        store.save_catalog(snapshot.snapshot_id, files)
        worker = JobWorker(
            store, configured, workflow_factory or default_workflow_factory(configured)
        )
        app.state.backend = Backend(configured, store, worker, snapshot.snapshot_id)
        if start_worker:
            worker.start()
        try:
            yield
        finally:
            if start_worker:
                await asyncio.to_thread(worker.stop)

    app = FastAPI(
        title="Dubai AI Travel Planner",
        version=__version__,
        lifespan=lifespan,
        responses={status: {"model": ErrorResponse} for status in (401, 404, 409, 422, 429, 503)},
    )

    @app.middleware("http")
    async def limits_and_private_reads(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        configured = settings or getattr(request.app.state, "backend", None)
        if isinstance(configured, Backend):
            configured = configured.settings
        body_limit = configured.max_request_bytes if configured else 65536
        chunks, size = [], 0
        async for chunk in request.stream():
            size += len(chunk)
            if size > body_limit:
                return error_response(
                    413, ErrorCode.INVALID_INPUT, "Request exceeds configured size limit"
                )
            chunks.append(chunk)
        request._body = b"".join(chunks)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response_limit = configured.max_response_bytes if configured else 2097152
        if int(response.headers.get("content-length", "0")) > response_limit:
            return error_response(
                503, ErrorCode.BACKEND_UNAVAILABLE, "Response exceeds configured size limit"
            )
        return response

    async def exception_handler(request: Request, exc: Exception) -> JSONResponse:
        if isinstance(exc, AccessDeniedError):
            return error_response(
                401, ErrorCode.ACCESS_DENIED, "Trusted proxy authorization required"
            )
        if isinstance(exc, RecordNotFoundError):
            return error_response(404, ErrorCode.RECORD_NOT_FOUND, "Owned record not found")
        if isinstance(exc, ConflictError):
            return error_response(409, ErrorCode.CONFLICT, str(exc))
        if isinstance(exc, RateLimitError):
            return error_response(
                429, ErrorCode.EXECUTION_LIMIT, "Anonymous session allowance exhausted"
            )
        if isinstance(exc, (RequestValidationError, ValueError)):
            return error_response(422, ErrorCode.INVALID_INPUT, "Invalid request fields")
        return error_response(503, ErrorCode.BACKEND_UNAVAILABLE, "Backend temporarily unavailable")

    for kind in (
        AccessDeniedError,
        RecordNotFoundError,
        ConflictError,
        RateLimitError,
        RequestValidationError,
        ValueError,
        sqlite3.Error,
        Exception,
    ):
        app.add_exception_handler(kind, exception_handler)

    @app.post("/v1/runs", response_model=StartRunResponse, status_code=202, operation_id="startRun")
    def start(
        request: Request, payload: StartRunRequest, session: Session, key: IdempotencyKey
    ) -> StartRunResponse:
        current = backend(request)
        return current.store.enqueue(
            session,
            key,
            payload,
            current.snapshot_id,
            max_active=current.settings.max_active_runs_per_session,
            max_daily=current.settings.max_daily_runs_per_session,
        )

    @app.get(
        "/v1/submissions/{submission_id}",
        response_model=SubmissionResponse,
        operation_id="resolveSubmission",
    )
    def submission(request: Request, submission_id: UUID, session: Session) -> SubmissionResponse:
        return backend(request).store.submission(session, submission_id)

    @app.get("/v1/runs/{run_id}", response_model=RunStatusResponse, operation_id="getRun")
    def status(request: Request, run_id: UUID, session: Session) -> RunStatusResponse:
        return backend(request).store.status(session, run_id)

    @app.get("/v1/runs/{run_id}/events", response_model=EventsResponse, operation_id="getRunEvents")
    def events(
        request: Request,
        run_id: UUID,
        session: Session,
        after: Annotated[int, Query(ge=0)] = 0,
        limit: Annotated[int, Query(ge=1, le=100)] = 50,
    ) -> EventsResponse:
        return backend(request).store.event_page(session, run_id, after, limit)

    @app.post(
        "/v1/runs/{run_id}/clarifications",
        response_model=ClarificationResponse,
        status_code=202,
        operation_id="submitClarifications",
    )
    def resume(
        request: Request,
        run_id: UUID,
        payload: ClarificationRequest,
        session: Session,
        key: IdempotencyKey,
    ) -> ClarificationResponse:
        return backend(request).store.queue_resume(session, run_id, key, payload)

    @app.get("/v1/runs/{run_id}/result", response_model=PlanningResult, operation_id="getRunResult")
    def result(request: Request, run_id: UUID, session: Session) -> PlanningResult:
        return backend(request).store.result(session, run_id)

    @app.get(
        "/v1/runs/{run_id}/export",
        operation_id="exportRunResult",
        responses={
            200: {
                "model": PlanningResult,
                "content": {
                    "application/json": {},
                    "text/markdown": {"schema": {"type": "string"}},
                    "application/pdf": {"schema": {"type": "string", "format": "binary"}},
                },
            }
        },
    )
    def export(
        request: Request,
        run_id: UUID,
        session: Session,
        format: Literal["json", "markdown", "pdf"] = "json",
    ) -> Response:
        stored = backend(request).store.result(session, run_id)
        content: str | bytes
        if format == "pdf":
            content = export_pdf(stored)
        else:
            content = export_json(stored) if format == "json" else export_markdown(stored)
        suffix, media = {
            "json": ("json", "application/json"),
            "markdown": ("md", "text/markdown"),
            "pdf": ("pdf", "application/pdf"),
        }[format]
        return Response(
            content,
            media_type=media,
            headers={
                "Content-Disposition": f'attachment; filename="dubai-{run_id}.{suffix}"',
            },
        )

    @app.get(
        "/health",
        response_model=HealthResponse,
        operation_id="getHealth",
        responses={503: {"model": HealthResponse}},
    )
    def health(request: Request) -> HealthResponse | JSONResponse:
        current = backend(request)
        healthy = True
        try:
            with current.store.connect() as conn:
                conn.execute("SELECT 1 FROM runs LIMIT 1")
                # Readiness must also verify the mounted database accepts job writes.
                conn.execute("BEGIN IMMEDIATE")
                conn.execute("UPDATE runs SET updated_at=updated_at WHERE 0")
                conn.rollback()
        except sqlite3.Error:
            healthy = False
        if not healthy or (
            start_worker and (current.worker.thread is None or not current.worker.thread.is_alive())
        ):
            value = HealthResponse(
                status="unavailable",
                version=__version__,
                execution_mode=current.settings.execution_mode.value,
            )
            return JSONResponse(value.model_dump(mode="json"), status_code=503)
        return HealthResponse(
            status="ok", version=__version__, execution_mode=current.settings.execution_mode.value
        )

    app.openapi_version = "3.1.0"
    app.openapi_schema = app.openapi()
    app.openapi_schema["x-implementation-stage"] = "phase-4-backend"
    return app
