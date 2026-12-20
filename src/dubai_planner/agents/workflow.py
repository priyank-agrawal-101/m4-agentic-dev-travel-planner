"""Public in-memory workflow with replay-safe same-thread clarification."""

from collections.abc import Callable
from dataclasses import dataclass
from time import monotonic
from typing import cast
from uuid import UUID, uuid4

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.types import Command

from dubai_planner.agents import parsing
from dubai_planner.agents.context import RunLedger, WorkflowContext
from dubai_planner.agents.graph import build_graph
from dubai_planner.agents.state import GraphState
from dubai_planner.api.contracts import ExecutionEvent, StartRunRequest
from dubai_planner.domain.common import ClarificationQuestion
from dubai_planner.domain.ports import StructuredModelClient
from dubai_planner.domain.result import PlanningResult
from dubai_planner.services.planning import PlanningService
from dubai_planner.services.requirements import PlanningOptions


@dataclass(frozen=True)
class WorkflowOutcome:
    run_id: UUID
    result: PlanningResult | None
    questions: tuple[ClarificationQuestion, ...]
    events: tuple[ExecutionEvent, ...]
    model_calls: int
    attempt: int
    clarification_round: int = 0


class AgentWorkflow:
    def __init__(
        self,
        service: PlanningService,
        model: StructuredModelClient,
        *,
        reviewer: StructuredModelClient | None = None,
        reasoner: StructuredModelClient | None = None,
        reasoning_timeout_seconds: float = 30,
        review_timeout_seconds: float = 30,
        max_revisions: int = 2,
        call_cap: int = 12,
        model_timeout_seconds: float = 10,
        run_timeout_seconds: float = 90,
        network_retries: int = 2,
        checkpointer: BaseCheckpointSaver[str] | None = None,
        ledger_factory: Callable[[UUID], RunLedger] | None = None,
    ) -> None:
        if (
            not 0 <= max_revisions <= 2
            or call_cap < 1
            or model_timeout_seconds <= 0
            or run_timeout_seconds <= 0
        ):
            raise ValueError("Invalid workflow execution limits")
        self.service, self.model, self.reviewer = service, model, reviewer
        self.reasoner, self.reasoning_timeout_seconds = reasoner, reasoning_timeout_seconds
        self.review_timeout_seconds = review_timeout_seconds
        self.max_revisions, self.call_cap = max_revisions, call_cap
        self.model_timeout_seconds, self.run_timeout_seconds, self.network_retries = (
            model_timeout_seconds,
            run_timeout_seconds,
            network_retries,
        )
        self.contexts: dict[UUID, WorkflowContext] = {}
        self.graph = build_graph(checkpointer)
        self.ledger_factory = ledger_factory

    def bind_persistence(
        self, checkpointer: BaseCheckpointSaver[str], ledger_factory: Callable[[UUID], RunLedger]
    ) -> None:
        """Bind a fresh backend workflow to its leased durable run."""
        if self.contexts:
            raise ValueError("Cannot replace persistence after starting a workflow")
        self.graph = build_graph(checkpointer)
        self.ledger_factory = ledger_factory

    def _context(self, identifier: UUID) -> WorkflowContext:
        if identifier in self.contexts:
            return self.contexts[identifier]
        ledger = (
            self.ledger_factory(identifier)
            if self.ledger_factory
            else RunLedger(
                identifier,
                self.call_cap,
                self.model_timeout_seconds,
                monotonic() + self.run_timeout_seconds,
                self.network_retries,
            )
        )
        context = WorkflowContext(
            self.service,
            self.model,
            ledger,
            self.reviewer,
            self.max_revisions,
            self.reasoner,
            self.reasoning_timeout_seconds,
            self.review_timeout_seconds,
        )
        self.contexts[identifier] = context
        return context

    def start(
        self,
        request: StartRunRequest,
        *,
        options: PlanningOptions | None = None,
        run_id: UUID | None = None,
    ) -> WorkflowOutcome:
        identifier = run_id or uuid4()
        if identifier in self.contexts:
            raise ValueError("Run ID already exists; read or resume the existing run")
        context = self._context(identifier)
        ledger = context.ledger
        state: GraphState = {
            "run_id": identifier,
            "dataset_version": self.service.snapshot.dataset_version,
            "catalog_snapshot_id": self.service.snapshot.snapshot_id,
            "request": request,
            "options": options or PlanningOptions(),
            "attempt": 0,
            "clarification_round": 0,
            "events": (),
            "revisions": (),
            "fingerprints": (),
            "failure": None,
            "result": None,
            "questions": (),
        }
        self.graph.invoke(
            state,
            {"configurable": {"thread_id": str(identifier)}, "recursion_limit": 100},
            context=context,
            durability="sync",
        )
        outcome = self.read(identifier)
        if outcome.questions:
            ledger.paused_at = monotonic()
        return outcome

    def recover(
        self,
        run_id: UUID,
        request: StartRunRequest,
        answers: dict[str, str] | None = None,
        answer_round: int | None = None,
    ) -> WorkflowOutcome:
        """Continue saved graph tasks or clarification without resubmitting initial input."""
        config: RunnableConfig = {
            "configurable": {"thread_id": str(run_id)},
            "recursion_limit": 100,
        }
        snapshot = self.graph.get_state(config)
        if not snapshot.values:
            return self.start(request, run_id=run_id)
        context = self._context(run_id)
        current = self.read(run_id)
        if current.result:
            return current
        if answer_round is not None and current.clarification_round > answer_round:
            answers = None
        if answers is not None and any(task.interrupts for task in snapshot.tasks):
            return self.resume(run_id, answers)
        if any(task.interrupts for task in snapshot.tasks):
            return current
        self.graph.invoke(None, config, context=context, durability="sync")
        return self.read(run_id)

    def read(self, run_id: UUID) -> WorkflowOutcome:
        context = self.contexts[run_id]
        snapshot = self.graph.get_state({"configurable": {"thread_id": str(run_id)}})
        state = cast(GraphState, snapshot.values)
        return WorkflowOutcome(
            run_id,
            state.get("result"),
            state.get("questions", ()) if snapshot.next else (),
            state.get("events", ()),
            context.ledger.used,
            state.get("attempt", 0),
            state.get("clarification_round", 0),
        )

    def resume(self, run_id: UUID, answers: dict[str, str]) -> WorkflowOutcome:
        current = self.read(run_id)
        if current.result is not None or not current.questions:
            raise ValueError("Run is not awaiting clarification")
        values = parsing.validated_answers(current.questions, answers)
        context = self.contexts[run_id]
        if context.ledger.paused_at is not None:
            context.ledger.deadline += monotonic() - context.ledger.paused_at
            context.ledger.paused_at = None
        self.graph.invoke(
            Command(resume=values),
            {"configurable": {"thread_id": str(run_id)}, "recursion_limit": 100},
            context=context,
            durability="sync",
        )
        outcome = self.read(run_id)
        if outcome.questions:
            context.ledger.paused_at = monotonic()
        return outcome
