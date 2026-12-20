"""One managed worker with transactional claims and fenced graph persistence."""

import json
import logging
import sqlite3
from collections.abc import Callable, Generator
from contextlib import contextmanager
from threading import Event, Thread
from time import monotonic
from typing import cast
from uuid import UUID

from langgraph.checkpoint.sqlite import SqliteSaver

from dubai_planner.adapters.json_catalog import CatalogSnapshot, JsonCatalog
from dubai_planner.agents.checkpoints import ProjectCheckpointSerializer
from dubai_planner.agents.context import RunLedger
from dubai_planner.agents.graph import build_graph
from dubai_planner.agents.state import CandidateSelection, GraphState, ParsedRequirements
from dubai_planner.agents.workflow import AgentWorkflow, WorkflowOutcome
from dubai_planner.api.contracts import StartRunRequest
from dubai_planner.bootstrap import build_agent_workflow, build_planning_service
from dubai_planner.config import ExecutionMode, Settings
from dubai_planner.domain.common import Assumption, PlanningStatus
from dubai_planner.domain.errors import ErrorCode, ExecutionLimitError, FailureDetail, PlannerError
from dubai_planner.domain.ports import ResponseT
from dubai_planner.domain.result import PlanningResult
from dubai_planner.jobs.store import JobStore, RunRecord

logger = logging.getLogger(__name__)
WorkflowFactory = Callable[[CatalogSnapshot], AgentWorkflow]


class FencedSqliteSaver(SqliteSaver):
    def __init__(self, conn: sqlite3.Connection, store: JobStore, run_id: UUID, owner: str) -> None:
        super().__init__(conn, serde=ProjectCheckpointSerializer())
        self.store, self.run_id, self.owner = store, run_id, owner

    @contextmanager
    def cursor(self, transaction: bool = True) -> Generator[sqlite3.Cursor]:
        with self.lock:
            self.setup()
            self.conn.commit()
            cur = self.conn.cursor()
            try:
                if transaction:
                    self.conn.execute("BEGIN IMMEDIATE")
                    self.store.assert_claim(self.conn, self.run_id, self.owner)
                yield cur
                if transaction:
                    self.conn.commit()
            except BaseException:
                if transaction:
                    self.conn.rollback()
                raise
            finally:
                cur.close()


class BackendFixtureClient:
    """Explicit fixture mode: structured fields supply essentials; no text inference."""

    def __init__(self, snapshot: CatalogSnapshot) -> None:
        self.snapshot = snapshot

    def generate(self, prompt: str, response_model: type[ResponseT]) -> ResponseT:
        if response_model is ParsedRequirements:
            return response_model.model_validate({"destination": "Dubai"})
        if response_model is CandidateSelection:
            return response_model.model_validate(
                {
                    "candidate_ids": tuple(self.snapshot.places),
                    "summary": "Fixture catalog choices",
                }
            )
        raise ValueError("Unsupported fixture role")


def default_workflow_factory(settings: Settings) -> WorkflowFactory:
    def build(snapshot: CatalogSnapshot) -> AgentWorkflow:
        if settings.execution_mode == ExecutionMode.LIVE:
            return build_agent_workflow(settings, snapshot=snapshot)
        return AgentWorkflow(
            build_planning_service(settings, snapshot),
            BackendFixtureClient(snapshot),
            max_revisions=settings.max_revisions,
            call_cap=settings.max_model_calls_per_run,
            model_timeout_seconds=settings.http_timeout_seconds,
            run_timeout_seconds=settings.run_timeout_seconds,
            network_retries=settings.max_network_retries,
        )

    return build


class JobWorker:
    def __init__(self, store: JobStore, settings: Settings, factory: WorkflowFactory) -> None:
        self.store, self.settings, self.factory = store, settings, factory
        self.stopping = Event()
        self.thread: Thread | None = None

    def start(self) -> None:
        if self.thread is not None:
            raise ValueError("Worker already started")
        self.thread = Thread(target=self._loop, name="dubai-planner-worker")
        self.thread.start()

    def stop(self) -> None:
        self.stopping.set()
        if self.thread:
            self.thread.join(self.settings.run_timeout_seconds + 10)
            if self.thread.is_alive():
                raise RuntimeError("Worker did not stop within its bounded deadline")

    def _loop(self) -> None:
        last_cleanup = monotonic() - 3600
        while not self.stopping.is_set():
            try:
                if monotonic() - last_cleanup >= 3600:
                    self.store.cleanup(self.settings.anonymous_retention_hours)
                    last_cleanup = monotonic()
                if self.run_once():
                    continue
            except Exception:
                logger.error("Worker storage cycle failed; will retry")
            self.stopping.wait(self.settings.worker_poll_seconds)

    def _ledger(self, record: RunRecord, owner: str, workflow: AgentWorkflow) -> RunLedger:
        def guard() -> None:
            with self.store.connect() as conn:
                self.store.assert_claim(conn, record.run_id, owner)

        return RunLedger(
            record.run_id,
            workflow.call_cap,
            workflow.model_timeout_seconds,
            monotonic() + max(0, workflow.run_timeout_seconds - record.active_seconds),
            workflow.network_retries,
            used=record.model_calls,
            events={event.event_id: event for event in self.store.all_events(record.run_id)},
            reserve_call=lambda: self.store.reserve_call(record.run_id, owner, workflow.call_cap),
            persist_event=lambda event: self.store.write_event(owner, event),
            guard=guard,
        )

    def _heartbeat(self, record: RunRecord, owner: str, done: Event) -> None:
        while not done.wait(self.settings.job_lease_seconds / 3):
            try:
                self.store.renew(record.run_id, owner, self.settings.job_lease_seconds)
            except (ExecutionLimitError, sqlite3.Error):
                return

    def run_once(self) -> bool:
        record = self.store.claim(self.settings.job_lease_seconds)
        if record is None:
            return False
        assert record.lease_owner
        owner, done = record.lease_owner, Event()
        heartbeat = Thread(
            target=self._heartbeat,
            args=(record, owner, done),
            name="dubai-planner-lease",
            daemon=True,
        )
        heartbeat.start()
        workflow: AgentWorkflow | None = None
        try:
            snapshot = JsonCatalog.from_files(self.store.catalog_files(record.snapshot_id))
            workflow = self.factory(snapshot)
            if workflow.service.snapshot.snapshot_id != record.snapshot_id:
                raise ValueError("Workflow changed the pinned catalog")
            with self.store.connect() as conn:
                saver = FencedSqliteSaver(conn, self.store, record.run_id, owner)
                workflow.bind_persistence(saver, lambda _: self._ledger(record, owner, workflow))
                resume = json.loads(record.resume_json) if record.resume_json else None
                answers: dict[str, str] | None = resume["answers"] if resume else None
                outcome = workflow.recover(
                    record.run_id,
                    StartRunRequest.model_validate_json(record.request_json),
                    answers,
                    resume["clarification_round"] if resume else None,
                )
                if outcome.result and self.settings.execution_mode == ExecutionMode.FIXTURE:
                    result = outcome.result.model_copy(
                        update={
                            "assumptions": (
                                *outcome.result.assumptions,
                                Assumption(
                                    code="EXECUTION_MODE",
                                    message="Fixture backend; no live model calls.",
                                ),
                            )
                        }
                    )
                    outcome = WorkflowOutcome(
                        outcome.run_id,
                        result,
                        outcome.questions,
                        outcome.events,
                        outcome.model_calls,
                        outcome.attempt,
                        outcome.clarification_round,
                    )
                self.store.finish(owner, outcome, self.settings.max_response_bytes)
        except Exception as error:
            logger.error("Backend job could not finish", extra={"run_id": str(record.run_id)})
            try:
                outcome = self._failure(record, workflow, error)
                self.store.finish(owner, outcome, self.settings.max_response_bytes)
            except (ExecutionLimitError, sqlite3.Error):
                pass  # A replaced worker cannot commit; the current lease holder will recover.
        finally:
            done.set()
            heartbeat.join(5)
        return True

    def _failure(
        self,
        record: RunRecord,
        workflow: AgentWorkflow | None,
        error: Exception,
    ) -> WorkflowOutcome:
        state: GraphState = {}
        if workflow:
            try:
                with self.store.connect() as conn:
                    graph = build_graph(SqliteSaver(conn, serde=ProjectCheckpointSerializer()))
                    state = cast(
                        GraphState,
                        graph.get_state({"configurable": {"thread_id": str(record.run_id)}}).values,
                    )
            except Exception:
                pass
        draft = state.get("draft") or state.get("previous_draft")
        result = PlanningResult(
            run_id=record.run_id,
            dataset_version=None,
            status=PlanningStatus.FAILED,
            requirements=state.get("requirements"),
            days=draft.days if draft else (),
            cost_lines=draft.cost_lines if draft else (),
            accommodation=draft.accommodation if draft else None,
            sources=draft.sources if draft else (),
            assumptions=draft.assumptions if draft else (),
            budget=state.get("budget") or state.get("previous_budget"),
            review=state.get("review"),
            revisions=state.get("revisions", ()),
            failure=FailureDetail(
                code=error.code
                if isinstance(error, PlannerError)
                else ErrorCode.BACKEND_UNAVAILABLE,
                message="Backend execution could not complete; available draft preserved.",
            ),
        )
        current = self.store.read(record.run_id)
        return WorkflowOutcome(
            record.run_id,
            result,
            (),
            self.store.all_events(record.run_id),
            current.model_calls,
            state.get("attempt", 0),
            state.get("clarification_round", 0),
        )
