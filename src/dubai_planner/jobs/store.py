"""SQLite-owned jobs, idempotent submissions, leases and ordered public events."""

import json
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from time import time
from typing import cast
from uuid import UUID, uuid4

from pydantic import TypeAdapter

from dubai_planner.agents.parsing import validated_answers
from dubai_planner.agents.workflow import WorkflowOutcome
from dubai_planner.api.contracts import (
    ClarificationRequest,
    ClarificationResponse,
    EventsResponse,
    ExecutionEvent,
    RunStatusResponse,
    StartRunRequest,
    StartRunResponse,
    SubmissionResponse,
)
from dubai_planner.domain.common import ClarificationQuestion, DomainModel, JobStatus
from dubai_planner.domain.errors import (
    ConflictError,
    ExecutionLimitError,
    FailureDetail,
    RateLimitError,
    RecordNotFoundError,
)
from dubai_planner.domain.result import PlanningResult


class RunRecord(DomainModel):
    run_id: UUID
    session_id: UUID
    request_json: str
    snapshot_id: str
    status: JobStatus
    run_version: int
    attempt: int
    clarification_round: int
    questions_json: str
    result_json: str | None
    failure_json: str | None
    resume_json: str | None
    model_calls: int
    active_seconds: float
    active_since: float | None
    lease_owner: str | None
    lease_until: float | None
    created_at: float
    updated_at: float

    @property
    def questions(self) -> tuple[ClarificationQuestion, ...]:
        return TypeAdapter(tuple[ClarificationQuestion, ...]).validate_json(self.questions_json)


def request_hash(value: DomainModel) -> str:
    payload = json.dumps(value.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return sha256(payload.encode()).hexdigest()


class JobStore:
    def __init__(self, path: Path, *, clock: Callable[[], float] = time) -> None:
        self.path, self.clock = path, clock
        self.current_snapshot_id: str | None = None
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            if version not in (0, 1):
                raise ValueError("Unsupported backend database version")
            conn.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS catalog_snapshots (
                    snapshot_id TEXT PRIMARY KEY, files_json TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY, session_id TEXT NOT NULL,
                    request_json TEXT NOT NULL, snapshot_id TEXT NOT NULL
                        REFERENCES catalog_snapshots(snapshot_id),
                    status TEXT NOT NULL, run_version INTEGER NOT NULL DEFAULT 1,
                    attempt INTEGER NOT NULL DEFAULT 0,
                    clarification_round INTEGER NOT NULL DEFAULT 0,
                    questions_json TEXT NOT NULL DEFAULT '[]',
                    result_json TEXT, failure_json TEXT, resume_json TEXT,
                    model_calls INTEGER NOT NULL DEFAULT 0,
                    active_seconds REAL NOT NULL DEFAULT 0, active_since REAL,
                    lease_owner TEXT, lease_until REAL,
                    created_at REAL NOT NULL, updated_at REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS runs_claim ON runs(status, lease_until, created_at);
                CREATE INDEX IF NOT EXISTS runs_session ON runs(session_id, created_at);
                CREATE TABLE IF NOT EXISTS submissions (
                    session_id TEXT NOT NULL, submission_id TEXT NOT NULL, key TEXT NOT NULL,
                    kind TEXT NOT NULL, request_hash TEXT NOT NULL,
                    run_id TEXT NOT NULL REFERENCES runs(run_id) ON DELETE CASCADE,
                    response_json TEXT,
                    PRIMARY KEY(session_id, submission_id), UNIQUE(session_id, key)
                );
                CREATE TABLE IF NOT EXISTS events (
                    run_id TEXT NOT NULL REFERENCES runs(run_id) ON DELETE CASCADE,
                    event_id TEXT NOT NULL, sequence INTEGER NOT NULL, event_json TEXT NOT NULL,
                    PRIMARY KEY(run_id, event_id), UNIQUE(run_id, sequence)
                );
                PRAGMA user_version=1;
            """)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path, timeout=5, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                yield conn
                conn.commit()
            except BaseException:
                conn.rollback()
                raise

    def save_catalog(self, snapshot_id: str, files: dict[str, str]) -> None:
        with self.transaction() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO catalog_snapshots VALUES (?, ?)",
                (snapshot_id, json.dumps(files)),
            )
        self.current_snapshot_id = snapshot_id

    def catalog_files(self, snapshot_id: str) -> dict[str, bytes]:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT files_json FROM catalog_snapshots WHERE snapshot_id=?", (snapshot_id,)
            ).fetchone()
        if row is None:
            raise RecordNotFoundError("Pinned catalog unavailable")
        files: dict[str, str] = json.loads(row[0])
        return {name: content.encode() for name, content in files.items()}

    @staticmethod
    def _record(
        conn: sqlite3.Connection, run_id: UUID, session_id: UUID | None = None
    ) -> RunRecord:
        row = conn.execute("SELECT * FROM runs WHERE run_id=?", (str(run_id),)).fetchone()
        if row is None or (session_id is not None and row["session_id"] != str(session_id)):
            raise RecordNotFoundError("Owned record not found")
        return RunRecord.model_validate(dict(row))

    def read(self, run_id: UUID, session_id: UUID | None = None) -> RunRecord:
        with self.connect() as conn:
            return self._record(conn, run_id, session_id)

    @staticmethod
    def _submission(
        conn: sqlite3.Connection,
        session_id: UUID,
        submission_id: UUID,
        key: str,
        kind: str,
        digest: str,
        run_id: UUID | None = None,
    ) -> sqlite3.Row | None:
        rows = conn.execute(
            "SELECT * FROM submissions WHERE session_id=? AND (submission_id=? OR key=?)",
            (str(session_id), str(submission_id), key),
        ).fetchall()
        if not rows:
            return None
        row = cast(sqlite3.Row, rows[0])
        if (
            len(rows) != 1
            or row["kind"] != kind
            or row["request_hash"] != digest
            or row["key"] != key
            or (run_id is not None and row["run_id"] != str(run_id))
        ):
            raise ConflictError("Idempotency key or submission conflicts with stored input")
        return row

    def enqueue(
        self,
        session_id: UUID,
        key: str,
        request: StartRunRequest,
        snapshot_id: str,
        *,
        max_active: int = 2,
        max_daily: int = 20,
    ) -> StartRunResponse:
        now, digest = self.clock(), request_hash(request)
        with self.transaction() as conn:
            existing = self._submission(
                conn, session_id, request.submission_id, key, "start", digest
            )
            if existing:
                record = self._record(conn, UUID(existing["run_id"]), session_id)
            else:
                active = conn.execute(
                    "SELECT COUNT(*) FROM runs WHERE session_id=? "
                    "AND status IN ('queued','running','awaiting_input')",
                    (str(session_id),),
                ).fetchone()[0]
                daily = conn.execute(
                    "SELECT COUNT(*) FROM runs WHERE session_id=? AND created_at>?",
                    (str(session_id), now - 86400),
                ).fetchone()[0]
                if active >= max_active or daily >= max_daily:
                    raise RateLimitError("Anonymous session generation allowance exhausted")
                run_id = uuid4()
                conn.execute(
                    "INSERT INTO runs (run_id,session_id,request_json,snapshot_id,status,"
                    "created_at,updated_at) VALUES (?,?,?,?,?,?,?)",
                    (
                        str(run_id),
                        str(session_id),
                        request.model_dump_json(),
                        snapshot_id,
                        "queued",
                        now,
                        now,
                    ),
                )
                conn.execute(
                    "INSERT INTO submissions VALUES (?,?,?,?,?,?,NULL)",
                    (
                        str(session_id),
                        str(request.submission_id),
                        key,
                        "start",
                        digest,
                        str(run_id),
                    ),
                )
                record = self._record(conn, run_id)
        return StartRunResponse(
            run_id=record.run_id, submission_id=request.submission_id, status=record.status
        )

    def submission(self, session_id: UUID, submission_id: UUID) -> SubmissionResponse:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT run_id FROM submissions WHERE session_id=? AND submission_id=?",
                (str(session_id), str(submission_id)),
            ).fetchone()
            if row is None:
                raise RecordNotFoundError("Owned record not found")
            record = self._record(conn, UUID(row[0]), session_id)
        return SubmissionResponse(
            run_id=record.run_id, submission_id=submission_id, status=record.status
        )

    def status(self, session_id: UUID, run_id: UUID) -> RunStatusResponse:
        record = self.read(run_id, session_id)
        with self.connect() as conn:
            row = conn.execute(
                "SELECT event_json FROM events WHERE run_id=? ORDER BY sequence DESC LIMIT 1",
                (str(run_id),),
            ).fetchone()
        event = ExecutionEvent.model_validate_json(row[0]) if row else None
        return RunStatusResponse(
            run_id=run_id,
            status=record.status,
            run_version=record.run_version,
            attempt=event.attempt if event else record.attempt,
            current_agent=event.agent_role
            if event and record.status == JobStatus.RUNNING
            else None,
            current_node=event.node if event and record.status == JobStatus.RUNNING else None,
            result_available=record.result_json is not None,
            clarification_questions=record.questions
            if record.status == JobStatus.AWAITING_INPUT
            else (),
            failure=FailureDetail.model_validate_json(record.failure_json)
            if record.failure_json
            else None,
        )

    def result(self, session_id: UUID, run_id: UUID) -> PlanningResult:
        record = self.read(run_id, session_id)
        if record.result_json is None:
            raise RecordNotFoundError("Owned result not available")
        return PlanningResult.model_validate_json(record.result_json)

    def event_page(self, session_id: UUID, run_id: UUID, after: int, limit: int) -> EventsResponse:
        if after < 0 or not 1 <= limit <= 100:
            raise ValueError("Invalid cursor or page size")
        self.read(run_id, session_id)
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT event_json FROM events WHERE run_id=? AND sequence>? "
                "ORDER BY sequence LIMIT ?",
                (str(run_id), after, limit + 1),
            ).fetchall()
        events = tuple(ExecutionEvent.model_validate_json(r[0]) for r in rows[:limit])
        return EventsResponse(
            run_id=run_id,
            events=events,
            next_cursor=events[-1].sequence if events else after,
            has_more=len(rows) > limit,
        )

    def queue_resume(
        self,
        session_id: UUID,
        run_id: UUID,
        key: str,
        request: ClarificationRequest,
    ) -> ClarificationResponse:
        with self.transaction() as conn:
            record = self._record(conn, run_id, session_id)
            digest = request_hash(request)
            existing = self._submission(
                conn, session_id, request.submission_id, key, "resume", digest, run_id
            )
            if existing:
                return ClarificationResponse.model_validate_json(existing["response_json"])
            if (
                record.status != JobStatus.AWAITING_INPUT
                or record.run_version != request.run_version
            ):
                raise ConflictError("Run is not awaiting this clarification version")
            answers = {a.question_id: a.answer for a in request.answers}
            validated_answers(record.questions, answers)
            response = ClarificationResponse(
                run_id=run_id, status=JobStatus.QUEUED, run_version=record.run_version + 1
            )
            conn.execute(
                "UPDATE runs SET status='queued',run_version=?,resume_json=?,updated_at=? "
                "WHERE run_id=?",
                (
                    response.run_version,
                    json.dumps(
                        {"answers": answers, "clarification_round": record.clarification_round}
                    ),
                    self.clock(),
                    str(run_id),
                ),
            )
            conn.execute(
                "INSERT INTO submissions VALUES (?,?,?,?,?,?,?)",
                (
                    str(session_id),
                    str(request.submission_id),
                    key,
                    "resume",
                    digest,
                    str(run_id),
                    response.model_dump_json(),
                ),
            )
            return response

    def assert_claim(self, conn: sqlite3.Connection, run_id: UUID, owner: str) -> RunRecord:
        record = self._record(conn, run_id)
        if (
            record.status != JobStatus.RUNNING
            or record.lease_owner != owner
            or record.lease_until is None
            or record.lease_until <= self.clock()
        ):
            raise ExecutionLimitError("Worker lease expired or replaced")
        return record

    def claim(self, lease_seconds: float) -> RunRecord | None:
        now = self.clock()
        with self.transaction() as conn:
            row = conn.execute(
                "SELECT run_id FROM runs WHERE result_json IS NULL AND "
                "(status='queued' OR (status='running' AND lease_until<=?)) "
                "ORDER BY created_at LIMIT 1",
                (now,),
            ).fetchone()
            if row is None:
                return None
            record = self._record(conn, UUID(row[0]))
            active = record.active_seconds
            if record.active_since is not None and record.lease_until is not None:
                active += max(0, min(now, record.lease_until) - record.active_since)
            conn.execute(
                "UPDATE runs SET status='running',lease_owner=?,lease_until=?,"
                "active_since=?,active_seconds=?,updated_at=? WHERE run_id=?",
                (str(uuid4()), now + lease_seconds, now, active, now, str(record.run_id)),
            )
            return self._record(conn, record.run_id)

    def renew(self, run_id: UUID, owner: str, lease_seconds: float) -> None:
        with self.transaction() as conn:
            record = self.assert_claim(conn, run_id, owner)
            now = self.clock()
            started = record.active_since if record.active_since is not None else now
            active = record.active_seconds + max(0, now - started)
            conn.execute(
                "UPDATE runs SET lease_until=?,active_since=?,active_seconds=?,updated_at=? "
                "WHERE run_id=?",
                (now + lease_seconds, now, active, now, str(run_id)),
            )

    def reserve_call(self, run_id: UUID, owner: str, cap: int) -> int:
        with self.transaction() as conn:
            record = self.assert_claim(conn, run_id, owner)
            if record.model_calls >= cap:
                raise ExecutionLimitError("Total durable model-call budget exhausted")
            used = record.model_calls + 1
            conn.execute("UPDATE runs SET model_calls=? WHERE run_id=?", (used, str(run_id)))
            return used

    def write_event(self, owner: str, event: ExecutionEvent) -> ExecutionEvent:
        with self.transaction() as conn:
            self.assert_claim(conn, event.run_id, owner)
            row = conn.execute(
                "SELECT event_json FROM events WHERE run_id=? AND event_id=?",
                (str(event.run_id), str(event.event_id)),
            ).fetchone()
            if row:
                return ExecutionEvent.model_validate_json(row[0])
            sequence = conn.execute(
                "SELECT COALESCE(MAX(sequence),0)+1 FROM events WHERE run_id=?",
                (str(event.run_id),),
            ).fetchone()[0]
            stored = event.model_copy(update={"sequence": sequence})
            conn.execute(
                "INSERT INTO events VALUES (?,?,?,?)",
                (str(event.run_id), str(event.event_id), sequence, stored.model_dump_json()),
            )
            return stored

    def all_events(self, run_id: UUID) -> tuple[ExecutionEvent, ...]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT event_json FROM events WHERE run_id=? ORDER BY sequence", (str(run_id),)
            ).fetchall()
        return tuple(ExecutionEvent.model_validate_json(row[0]) for row in rows)

    def finish(self, owner: str, outcome: WorkflowOutcome, max_result_bytes: int) -> None:
        result = outcome.result
        payload = result.model_dump_json() if result else None
        if payload and len(payload.encode()) > max_result_bytes:
            raise ValueError("Result exceeds configured response limit")
        with self.transaction() as conn:
            record = self.assert_claim(conn, outcome.run_id, owner)
            now = self.clock()
            started = record.active_since if record.active_since is not None else now
            active = record.active_seconds + max(0, now - started)
            status = result.status.value if result else "awaiting_input"
            conn.execute(
                "UPDATE runs SET status=?,run_version=run_version+1,attempt=?,"
                "clarification_round=?,"
                "questions_json=?,result_json=?,failure_json=?,resume_json=NULL,"
                "active_seconds=?,active_since=NULL,lease_owner=NULL,lease_until=NULL,"
                "updated_at=? WHERE run_id=?",
                (
                    status,
                    outcome.attempt,
                    outcome.clarification_round,
                    json.dumps([q.model_dump(mode="json") for q in outcome.questions]),
                    payload,
                    result.failure.model_dump_json() if result and result.failure else None,
                    active,
                    now,
                    str(outcome.run_id),
                ),
            )

    def cleanup(self, retention_hours: int) -> int:
        cutoff = self.clock() - retention_hours * 3600
        with self.transaction() as conn:
            rows = conn.execute(
                "SELECT run_id FROM runs WHERE updated_at<? "
                "AND (status!='running' OR lease_until<=?)",
                (cutoff, self.clock()),
            ).fetchall()
            tables = {
                r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
            for row in rows:
                for table in ("writes", "checkpoints"):
                    if table in tables:
                        conn.execute(f"DELETE FROM {table} WHERE thread_id=?", (row[0],))
                conn.execute("DELETE FROM runs WHERE run_id=?", (row[0],))
            conn.execute(
                "DELETE FROM catalog_snapshots WHERE snapshot_id NOT IN "
                "(SELECT snapshot_id FROM runs) AND snapshot_id!=?",
                (self.current_snapshot_id or "",),
            )
            return len(rows)
