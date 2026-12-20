"""Public in-memory workflow with explicit barrier join and replay-safe resume."""

from collections.abc import Callable
from time import monotonic
from typing import Protocol

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.runtime import Runtime

from dubai_planner.agents import nodes, parsing
from dubai_planner.agents.checkpoints import ProjectCheckpointSerializer
from dubai_planner.agents.context import WorkflowContext
from dubai_planner.agents.state import GraphState
from dubai_planner.api.contracts import EventType
from dubai_planner.domain.common import AgentRole, Assumption, PlanningStatus
from dubai_planner.domain.errors import ErrorCode, FailureDetail, PlannerError
from dubai_planner.domain.result import PlanningResult
from dubai_planner.domain.review import IssueCode
from dubai_planner.services.drafts import assemble_result

Node = Callable[[GraphState, Runtime[WorkflowContext]], GraphState]


class GraphNode(Protocol):
    def __call__(self, state: GraphState, *, runtime: Runtime[WorkflowContext]) -> GraphState: ...


def _wrap(name: str, role: AgentRole, fn: Node) -> GraphNode:
    def run(state: GraphState, *, runtime: Runtime[WorkflowContext]) -> GraphState:
        context = runtime.context
        attempt, round_number = state["attempt"], state.get("clarification_round", 0)
        start = context.ledger.event(
            name, role, attempt, round_number, EventType.NODE_STARTED, f"{name} started"
        )
        began = monotonic()
        extra_events = []
        try:
            if state.get("failure"):
                update: GraphState = {"failure": state["failure"]}
            else:
                context.ledger.check_time()
                if name == "revise":
                    extra_events.append(
                        context.ledger.event(
                            name,
                            role,
                            attempt + 1,
                            round_number,
                            EventType.REVISION_STARTED,
                            f"Beginning revision {attempt + 1}",
                        )
                    )
                update = fn(state, runtime)
                context.ledger.check_time()
        except PlannerError as error:
            update = {"failure": FailureDetail(code=error.code, message=str(error)[:500])}
        except (ValueError, AssertionError, StopIteration):
            update = {
                "failure": FailureDetail(
                    code=ErrorCode.INVALID_INPUT, message=f"Invalid state at {name}"
                )
            }
        done = context.ledger.event(
            name,
            role,
            attempt,
            round_number,
            EventType.NODE_COMPLETED,
            f"{name} finished" if not update.get("failure") else f"{name} failed",
            duration_ms=(monotonic() - began) * 1000,
        )
        if name == "review" and (report := update.get("review")) and not report.passed:
            blockers = tuple(issue for issue in report.issues if issue.severity == "blocking")
            extra_events.append(
                context.ledger.event(
                    name,
                    role,
                    attempt,
                    round_number,
                    EventType.REVIEW_ISSUE,
                    f"Detected {len(blockers)} blocking constraints",
                    issues=blockers[:20],
                )
            )
        return {**update, "events": (start, *extra_events, *update.get("events", ()), done)}

    return run


def _finish(state: GraphState, runtime: Runtime[WorkflowContext]) -> GraphState:
    draft, budget = state.get("draft"), state.get("budget")
    if budget is None and state.get("previous_draft") and state.get("previous_budget"):
        draft, budget = state["previous_draft"], state["previous_budget"]
    report = state.get("review")
    failure = state.get("failure")
    if failure or state.get("unsupported"):
        status = PlanningStatus.FAILED if failure else PlanningStatus.UNSUPPORTED_REQUEST
        result = PlanningResult(
            run_id=state["run_id"],
            dataset_version=runtime.context.service.snapshot.dataset_version,
            status=status,
            requirements=state.get("requirements"),
            days=draft.days if draft else (),
            cost_lines=draft.cost_lines if draft else (),
            accommodation=draft.accommodation if draft else None,
            budget=budget,
            sources=draft.sources if draft else (),
            assumptions=draft.assumptions if draft else (),
            review=report,
            revisions=state.get("revisions", ()),
            failure=failure
            or FailureDetail(
                code=ErrorCode.UNSUPPORTED_REQUEST,
                message=state["unsupported"] or "Unsupported request",
            ),
        )
    else:
        assert draft and budget and report
        result = assemble_result(draft, budget, report, state.get("revisions", ()))
        if not report.passed:
            reason = (
                "Repeated unchanged draft/issues"
                if state.get("repeated")
                else "Revision limit or unsupported alternatives exhausted"
            )
            result = result.model_copy(
                update={
                    "assumptions": (
                        *result.assumptions,
                        Assumption(code="REVISION_TERMINATION", message=reason),
                    )
                }
            )
    event = runtime.context.ledger.event(
        "finish",
        AgentRole.ORCHESTRATOR,
        state["attempt"],
        state.get("clarification_round", 0),
        EventType.RUN_COMPLETED
        if result.status == PlanningStatus.COMPLETED
        else EventType.RUN_FINISHED,
        f"Run finished: {result.status.value}",
        outcome=result.status,
    )
    return {"result": result, "events": (event,), "model_calls": runtime.context.ledger.used}


def _after_reconcile(state: GraphState) -> str:
    if state.get("failure") or state.get("unsupported"):
        return "finish"
    return "clarify" if state.get("questions") else "prepare"


def _after_stage(next_node: str) -> Callable[[GraphState], str]:
    return lambda state: "finish" if state.get("failure") else next_node


def _after_review(state: GraphState, runtime: Runtime[WorkflowContext]) -> str:
    report = state.get("review")
    if state.get("failure") or report is None or report.passed:
        return "finish"
    if state["attempt"] >= runtime.context.max_revisions or state.get("repeated"):
        return "finish"
    if any(
        issue.code == IssueCode.HARD_CONSTRAINT_UNMET
        and "lacks explicit supported coverage" in issue.message
        for issue in report.issues
    ):
        return "finish"
    return "revise"


def build_graph(
    checkpointer: BaseCheckpointSaver[str] | None = None,
) -> CompiledStateGraph[GraphState, WorkflowContext, GraphState, GraphState]:
    builder = StateGraph(GraphState, context_schema=WorkflowContext)
    for name, role, fn in (
        ("parse", AgentRole.ORCHESTRATOR, parsing.parse_request),
        ("reconcile", AgentRole.ORCHESTRATOR, parsing.reconcile),
        ("prepare", AgentRole.ORCHESTRATOR, nodes.prepare),
        ("destination", AgentRole.DESTINATION, nodes.destination),
        ("logistics", AgentRole.LOGISTICS, nodes.logistics),
        ("merge", AgentRole.ORCHESTRATOR, nodes.merge),
        ("schedule", AgentRole.LOGISTICS, nodes.schedule),
        ("budget", AgentRole.BUDGET, nodes.budget),
        ("review", AgentRole.REVIEW, nodes.review),
        ("revise", AgentRole.ORCHESTRATOR, nodes.revise),
    ):
        builder.add_node(name, _wrap(name, role, fn))
    builder.add_node("clarify", parsing.clarify)
    builder.add_node("finish", _finish)
    builder.add_edge(START, "parse")
    builder.add_edge("parse", "reconcile")
    builder.add_conditional_edges(
        "reconcile", _after_reconcile, {key: key for key in ("prepare", "clarify", "finish")}
    )
    builder.add_edge("clarify", "reconcile")
    builder.add_edge("prepare", "destination")
    builder.add_edge("prepare", "logistics")
    builder.add_edge(["destination", "logistics"], "merge")
    for stage, next_stage in (
        ("merge", "schedule"),
        ("schedule", "budget"),
        ("budget", "review"),
    ):
        builder.add_conditional_edges(
            stage, _after_stage(next_stage), {next_stage: next_stage, "finish": "finish"}
        )
    builder.add_conditional_edges("review", _after_review, {"revise": "revise", "finish": "finish"})
    builder.add_edge("revise", "prepare")
    builder.add_edge("finish", END)
    return builder.compile(
        checkpointer=checkpointer or InMemorySaver(serde=ProjectCheckpointSerializer())
    )
