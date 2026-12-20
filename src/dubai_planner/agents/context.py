"""Per-run call accounting, event ledger and execution context."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from dataclasses import dataclass, field
from datetime import UTC, datetime
from threading import Lock
from time import monotonic, sleep
from uuid import UUID, uuid5

from langgraph.config import get_stream_writer

from dubai_planner.api.contracts import EventType, ExecutionEvent
from dubai_planner.domain.common import AgentRole, PlanningStatus
from dubai_planner.domain.errors import (
    ExecutionLimitError,
    ModelOutputError,
    ProviderDegradedError,
    ProviderUnavailableError,
)
from dubai_planner.domain.ports import ResponseT, StructuredModelClient
from dubai_planner.domain.review import ValidationIssue
from dubai_planner.services.planning import PlanningService


@dataclass
class RunLedger:
    run_id: UUID
    call_cap: int
    timeout_seconds: float
    deadline: float
    network_retries: int = 2
    used: int = 0
    events: dict[UUID, ExecutionEvent] = field(default_factory=dict)
    lock: Lock = field(default_factory=Lock)
    paused_at: float | None = None
    reserve_call: Callable[[], int] | None = None
    persist_event: Callable[[ExecutionEvent], ExecutionEvent] | None = None
    guard: Callable[[], None] | None = None

    def check_time(self) -> float:
        if self.guard:
            self.guard()
        remaining = self.deadline - monotonic()
        if remaining <= 0:
            raise ExecutionLimitError("Active planning deadline exhausted")
        return remaining

    def call(
        self,
        client: StructuredModelClient,
        prompt: str,
        response_model: type[ResponseT],
        validate: Callable[[ResponseT], None] | None = None,
        timeout_override: float | None = None,
    ) -> ResponseT:
        repairs = retries = 0
        timeout = timeout_override or self.timeout_seconds
        while True:
            remaining = self.check_time()
            with self.lock:
                if self.used >= self.call_cap:
                    raise ExecutionLimitError("Total model-call budget exhausted")
                self.used = self.reserve_call() if self.reserve_call else self.used + 1
            executor = ThreadPoolExecutor(max_workers=1)
            try:
                future = executor.submit(client.generate, prompt, response_model)
                response = future.result(timeout=min(timeout, remaining))
                if validate:
                    validate(response)
                self.check_time()
                return response
            except FutureTimeout:
                if remaining <= timeout:
                    raise ExecutionLimitError("Active planning deadline exhausted") from None
                raise ProviderUnavailableError("Model-call timeout exhausted") from None
            except ModelOutputError:
                if repairs >= 1:
                    raise
                repairs += 1
                prompt += (
                    "\nRepair the JSON/schema or allowed-ID violation. "
                    "Return only valid grounded JSON."
                )
            except ProviderUnavailableError as error:
                if isinstance(error, ProviderDegradedError):
                    raise
                if retries >= self.network_retries:
                    raise
                retries += 1
                sleep(min(0.1 * 2 ** (retries - 1), self.check_time()))
            finally:
                executor.shutdown(wait=False, cancel_futures=True)

    def event(
        self,
        node: str,
        role: AgentRole,
        attempt: int,
        round_number: int,
        kind: EventType,
        summary: str,
        *,
        duration_ms: float | None = None,
        outcome: PlanningStatus | None = None,
        issues: tuple[ValidationIssue, ...] = (),
    ) -> ExecutionEvent:
        identifier = uuid5(self.run_id, f"{round_number}:{attempt}:{node}:{kind}")
        with self.lock:
            if identifier not in self.events:
                created = ExecutionEvent(
                    event_id=identifier,
                    run_id=self.run_id,
                    sequence=len(self.events) + 1,
                    attempt=attempt,
                    event_type=kind,
                    timestamp=datetime.now(UTC),
                    summary=summary[:500],
                    agent_role=role,
                    node=node,
                    duration_ms=duration_ms,
                    outcome=outcome,
                    issues=issues,
                )
                self.events[identifier] = (
                    self.persist_event(created) if self.persist_event else created
                )
            event = self.events[identifier]
        get_stream_writer()(event.model_dump(mode="json"))
        return event


@dataclass(frozen=True)
class WorkflowContext:
    service: PlanningService
    model: StructuredModelClient
    ledger: RunLedger
    reviewer: StructuredModelClient | None = None
    max_revisions: int = 2
    reasoner: StructuredModelClient | None = None
    reasoning_timeout_seconds: float = 30
    review_timeout_seconds: float = 30
