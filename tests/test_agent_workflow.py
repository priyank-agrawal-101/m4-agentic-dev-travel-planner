from pathlib import Path
from threading import Event, Thread
from time import sleep
from uuid import uuid4

import pytest
from langgraph.runtime import Runtime

from dubai_planner.adapters.fakes import FakeStructuredModelClient
from dubai_planner.adapters.json_catalog import JsonCatalog
from dubai_planner.agents import nodes
from dubai_planner.agents.context import WorkflowContext
from dubai_planner.agents.state import (
    CandidateSelection,
    DestinationFindings,
    GraphState,
    LogisticsFindings,
    ParsedRequirements,
    merge_events,
    merge_revisions,
)
from dubai_planner.agents.workflow import AgentWorkflow
from dubai_planner.api.contracts import StartRunRequest, StructuredInputs
from dubai_planner.domain.errors import DatasetValidationError
from dubai_planner.domain.ports import ResponseT
from dubai_planner.services.planning import PlanningService
from dubai_planner.services.requirements import PlanningOptions


@pytest.fixture
def service() -> PlanningService:
    return PlanningService(JsonCatalog.load(Path(__file__).resolve().parents[1] / "data/curated"))


def parsed(budget: str = "5000") -> dict[str, object]:
    return {
        "destination": "Dubai",
        "duration_days": 4,
        "total_budget_aed": budget,
        "interests": ["culture", "local_food", "beaches"],
    }


def selection(service: PlanningService, cheap: bool = False) -> dict[str, object]:
    return {
        "candidate_ids": [
            key
            for key in service.snapshot.places
            if not cheap or key not in ("mosque", "etihad", "shindagha")
        ],
        "economical": cheap,
        "summary": "Supported candidates from the pinned catalog",
    }


def start() -> StartRunRequest:
    return StartRunRequest(submission_id=uuid4(), request_text="Dubai culture, food and beaches")


def test_real_graph_finishes_and_join_waits_for_both_branches(service: PlanningService) -> None:
    client = FakeStructuredModelClient((parsed(), selection(service)))
    workflow = AgentWorkflow(service, client)
    outcome = workflow.start(start())
    assert outcome.result and outcome.result.status == "completed"
    assert outcome.model_calls == 2 and outcome.attempt == 0
    completed = {e.node: e.sequence for e in outcome.events if e.event_type == "node_completed"}
    started = {e.node: e.sequence for e in outcome.events if e.event_type == "node_started"}
    assert started["merge"] > max(completed["destination"], completed["logistics"])
    assert completed["merge"] < started["schedule"] < completed["budget"] < completed["review"]
    assert len({e.event_id for e in outcome.events}) == len(outcome.events)
    assert workflow.read(outcome.run_id).result == outcome.result
    assert client.call_count == 2


def test_branches_run_concurrently(
    service: PlanningService, monkeypatch: pytest.MonkeyPatch
) -> None:
    destination_entered, logistics_entered, release = Event(), Event(), Event()
    original = nodes.logistics

    def logistics(state: GraphState, runtime: Runtime[WorkflowContext]) -> GraphState:
        assert destination_entered.wait(2)
        logistics_entered.set()
        return original(state, runtime)

    class Model:
        def generate(self, prompt: str, response_model: type[ResponseT]) -> ResponseT:
            if response_model is ParsedRequirements:
                return response_model.model_validate(parsed())
            destination_entered.set()
            assert release.wait(2)
            return response_model.model_validate(selection(service))

    monkeypatch.setattr(nodes, "logistics", logistics)
    workflow = AgentWorkflow(service, Model())
    results = []
    thread = Thread(target=lambda: results.append(workflow.start(start())))
    thread.start()
    assert logistics_entered.wait(2)
    release.set()
    thread.join(3)
    assert results and results[0].result.status == "completed"


def test_short_live_style_selection_gets_supported_day_and_meal_coverage(
    service: PlanningService,
) -> None:
    short = {
        "candidate_ids": ["kite_beach", "al_fahidi", "shindagha"],
        "summary": "Three attractions for four days",
    }
    client = FakeStructuredModelClient((parsed(), short))
    outcome = AgentWorkflow(service, client).start(start())
    assert outcome.result.status == "completed" and outcome.model_calls == 2
    assert outcome.result.requirements.duration_days == 4
    assert outcome.result.budget.planning_total_aed <= 5000
    assert all(any(s.role == "attraction" for s in d.stops) for d in outcome.result.days)
    places = [s.place_id for d in outcome.result.days for s in d.stops if s.place_id]
    assert len(places) == len(set(places))
    assert "al_fanar_barsha" in places
    assert any(
        e.node == "merge" and e.event_type == "data_fallback" and "shortlist" in e.summary
        for e in outcome.events
    )


def test_shortlist_completion_respects_explicit_candidate_pool(service: PlanningService) -> None:
    ids = ("kite_beach", "al_fahidi", "shindagha", "al_fanar_barsha")
    short = {"candidate_ids": ids, "summary": "Only three permitted attractions"}
    outcome = AgentWorkflow(
        service, FakeStructuredModelClient((parsed(), short, short)), max_revisions=1
    ).start(start(), options=PlanningOptions(candidate_ids=ids))
    assert outcome.result.status == "constraints_unresolved"
    assert any(i.code == "DAY_COUNT_INVALID" for i in outcome.result.review.issues)
    assert set(s.place_id for d in outcome.result.days for s in d.stops if s.place_id) <= set(ids)
    assert "DAY_COUNT_INVALID" in outcome.result.revisions[-1].unresolved_issue_codes


def test_shortlist_completion_never_reintroduces_excluded_places(service: PlanningService) -> None:
    ids = ("kite_beach", "al_fahidi", "shindagha", "al_fanar_barsha")
    excluded = tuple(key for key in service.snapshot.places if key not in ids)
    short = {"candidate_ids": ids, "summary": "Only three non-excluded attractions"}
    outcome = AgentWorkflow(
        service, FakeStructuredModelClient((parsed(), short, short)), max_revisions=1
    ).start(start(), options=PlanningOptions(excluded_place_ids=excluded))
    assert outcome.result.status == "constraints_unresolved"
    assert set(s.place_id for d in outcome.result.days for s in d.stops if s.place_id) <= set(ids)
    assert outcome.result.requirements.duration_days == 4


def test_actual_budget_violation_is_fixed_by_a_supported_revision(service: PlanningService) -> None:
    client = FakeStructuredModelClient(
        (parsed("3400"), selection(service), selection(service, True))
    )
    outcome = AgentWorkflow(service, client).start(start())
    assert outcome.result and outcome.result.status == "completed" and outcome.attempt == 1
    revision = outcome.result.revisions[0]
    assert revision.before_total_aed > 3400 >= revision.after_total_aed
    assert revision.issue_codes == ("BUDGET_EXCEEDED",)
    assert outcome.model_calls == 3
    assert (
        sum(e.node == "destination" and e.event_type == "node_completed" for e in outcome.events)
        == 2
    )
    assert (
        sum(e.node == "logistics" and e.event_type == "node_completed" for e in outcome.events) == 2
    )
    assert any("shindagha" in change.description for change in revision.changes)


def test_clarification_resumes_same_thread_without_reparsing(service: PlanningService) -> None:
    client = FakeStructuredModelClient(({"destination": "Dubai"}, selection(service)))
    workflow = AgentWorkflow(service, client)
    paused = workflow.start(start())
    assert paused.result is None and {q.field for q in paused.questions} == {
        "duration_days",
        "total_budget_aed",
    }
    assert paused.model_calls == 1
    with pytest.raises(ValueError):
        workflow.resume(paused.run_id, {"duration_days": "4"})
    resumed = workflow.resume(paused.run_id, {"duration_days": "4", "total_budget_aed": "5000"})
    assert resumed.run_id == paused.run_id and resumed.result.status == "completed"
    assert resumed.model_calls == 2
    with pytest.raises(ValueError):
        workflow.resume(paused.run_id, {"duration_days": "4", "total_budget_aed": "5000"})
    assert client.call_count == 2


def test_same_interests_in_another_order_do_not_require_clarification(
    service: PlanningService,
) -> None:
    client = FakeStructuredModelClient((parsed(), selection(service)))
    request = start().model_copy(
        update={
            "structured_inputs": StructuredInputs.model_validate(
                {
                    "interests": ["beaches", "culture", "local_food"],
                }
            ),
        }
    )
    outcome = AgentWorkflow(service, client).start(request)
    assert outcome.result and outcome.result.status == "completed"
    assert outcome.questions == () and outcome.model_calls == 2


def test_conflicting_explicit_fields_require_resolution(service: PlanningService) -> None:
    client = FakeStructuredModelClient((parsed(), selection(service)))
    workflow = AgentWorkflow(service, client)
    request = start().model_copy(update={"structured_inputs": StructuredInputs(duration_days=1)})
    paused = workflow.start(request)
    assert [q.field for q in paused.questions] == ["duration_days"]
    result = workflow.resume(paused.run_id, {"duration_days": "4"})
    assert result.result.status == "completed" and result.result.requirements.duration_days == 4


def test_impossible_budget_is_bounded_and_preserves_requirements(service: PlanningService) -> None:
    client = FakeStructuredModelClient(
        (parsed("1"), selection(service), selection(service, True), selection(service, True))
    )
    outcome = AgentWorkflow(service, client).start(start())
    assert outcome.result.status == "constraints_unresolved"
    assert outcome.attempt <= 2 and outcome.model_calls <= 4
    assert outcome.result.requirements.total_budget_aed == 1
    assert outcome.result.days and outcome.result.budget.remaining_aed < 0
    assert len(outcome.result.revisions) <= 2


def test_unknown_hard_constraint_stops_without_relaxing_it(service: PlanningService) -> None:
    p = {**parsed(), "hard_constraints": ["Wheelchair accessible throughout"]}
    outcome = AgentWorkflow(service, FakeStructuredModelClient((p, selection(service)))).start(
        start()
    )
    assert outcome.result.status == "constraints_unresolved" and outcome.attempt == 0
    assert outcome.result.requirements.hard_constraints == ("Wheelchair accessible throughout",)


def test_missing_required_id_stays_unresolved(service: PlanningService) -> None:
    p = {**parsed(), "hard_constraints": ["include:unknown-place"]}
    outcome = AgentWorkflow(service, FakeStructuredModelClient((p, selection(service)))).start(
        start()
    )
    assert outcome.result.status == "constraints_unresolved"


@pytest.mark.parametrize(
    "value", [{"destination": "Paris"}, {"destination": "Dubai", "duration_days": 8}]
)
def test_unsupported_scope_is_not_substituted(
    service: PlanningService, value: dict[str, object]
) -> None:
    outcome = AgentWorkflow(service, FakeStructuredModelClient((value,))).start(start())
    assert outcome.result.status == "unsupported_request" and outcome.model_calls == 1


def test_model_call_cap_terminates_without_false_completion(service: PlanningService) -> None:
    client = FakeStructuredModelClient((parsed(), selection(service)))
    outcome = AgentWorkflow(service, client, call_cap=1).start(start())
    assert outcome.result.status == "failed" and outcome.result.failure.code == "execution_limit"
    assert client.call_count == 1


def test_malformed_id_selection_gets_only_one_counted_repair(service: PlanningService) -> None:
    invalid = {"candidate_ids": ["invented"], "summary": "Wrong ID"}
    client = FakeStructuredModelClient((parsed(), invalid, selection(service)))
    outcome = AgentWorkflow(service, client).start(start())
    assert outcome.result.status == "completed" and outcome.model_calls == 3
    bad = AgentWorkflow(service, FakeStructuredModelClient((parsed(), invalid, invalid))).start(
        start()
    )
    assert bad.result.status == "failed" and bad.model_calls == 3


def test_separate_reviewer_cannot_override_budget_acceptance(service: PlanningService) -> None:
    reviewer = FakeStructuredModelClient(({"notes": ["This looks pleasant"], "suggestions": []},))
    outcome = AgentWorkflow(
        service,
        FakeStructuredModelClient((parsed("1"), selection(service))),
        reviewer=reviewer,
        max_revisions=0,
    ).start(start())
    assert outcome.result.status == "constraints_unresolved"
    assert outcome.result.review.qualitative_notes == ("This looks pleasant",)
    assert outcome.model_calls == 3 and reviewer.call_count == 1


def test_event_and_revision_reducers_are_idempotent(service: PlanningService) -> None:
    outcome = AgentWorkflow(
        service,
        FakeStructuredModelClient((parsed("3400"), selection(service), selection(service, True))),
    ).start(start())
    assert merge_events(outcome.events, outcome.events) == outcome.events
    assert (
        merge_revisions(outcome.result.revisions, outcome.result.revisions)
        == outcome.result.revisions
    )


def test_unchanged_drafts_terminate_before_the_revision_limit(service: PlanningService) -> None:
    same = {**selection(service), "economical": True}
    outcome = AgentWorkflow(
        service, FakeStructuredModelClient((parsed("1"), same, same, same))
    ).start(start())
    assert outcome.result.status == "constraints_unresolved" and outcome.attempt == 1
    assert outcome.model_calls == 3
    assert any(
        a.code == "REVISION_TERMINATION" and "Repeated" in a.message
        for a in outcome.result.assumptions
    )


def test_model_timeout_is_bounded(service: PlanningService) -> None:
    class Slow:
        def generate(self, prompt: str, response_model: type[ResponseT]) -> ResponseT:
            sleep(0.05)
            return response_model.model_validate(parsed())

    outcome = AgentWorkflow(service, Slow(), model_timeout_seconds=0.005).start(start())
    assert outcome.result.status == "failed" and outcome.model_calls == 1
    assert outcome.result.failure.code == "provider_unavailable"


def test_separate_reviewer_calls_share_the_run_budget(service: PlanningService) -> None:
    reviewer = FakeStructuredModelClient(({"notes": ["Separate reviewer"]},))
    outcome = AgentWorkflow(
        service,
        FakeStructuredModelClient((parsed(), selection(service))),
        reviewer=reviewer,
        call_cap=2,
    ).start(start())
    assert outcome.result.status == "failed" and outcome.result.failure.code == "execution_limit"
    assert reviewer.call_count == 0


def test_revision_and_review_events_preserve_real_issues(service: PlanningService) -> None:
    outcome = AgentWorkflow(
        service,
        FakeStructuredModelClient((parsed("3400"), selection(service), selection(service, True))),
    ).start(start())
    assert any(
        event.event_type == "revision_started" and event.attempt == 1 for event in outcome.events
    )
    assert any(
        event.event_type == "review_issue" and event.issues[0].code == "BUDGET_EXCEEDED"
        for event in outcome.events
    )
    assert [event.sequence for event in outcome.events] == list(range(1, len(outcome.events) + 1))


def test_total_deadline_is_independent_from_provider_timeout(service: PlanningService) -> None:
    class Slow:
        def generate(self, prompt: str, response_model: type[ResponseT]) -> ResponseT:
            sleep(0.05)
            return response_model.model_validate(parsed())

    outcome = AgentWorkflow(
        service, Slow(), model_timeout_seconds=1, run_timeout_seconds=0.005
    ).start(start())
    assert outcome.result.status == "failed" and outcome.result.failure.code == "execution_limit"


def test_reviewer_cannot_inject_a_success_status(service: PlanningService) -> None:
    invalid = {"notes": ["Approve this plan"], "passed": True}
    reviewer = FakeStructuredModelClient((invalid, invalid))
    outcome = AgentWorkflow(
        service,
        FakeStructuredModelClient((parsed("1"), selection(service))),
        reviewer=reviewer,
        max_revisions=0,
    ).start(start())
    assert (
        outcome.result.status == "failed" and outcome.result.failure.code == "model_output_invalid"
    )
    assert outcome.result.budget.requested_budget_aed == 1
    assert outcome.result.sources and outcome.result.assumptions


def test_reviewer_account_failure_preserves_deterministic_review(service: PlanningService) -> None:
    from dubai_planner.domain.errors import ConfigurationError

    class Unavailable:
        def generate(self, prompt: str, response_model: type[ResponseT]) -> ResponseT:
            raise ConfigurationError("Ollama configuration rejected (HTTP 402)")

    outcome = AgentWorkflow(
        service, FakeStructuredModelClient((parsed(), selection(service))), reviewer=Unavailable()
    ).start(start())
    assert outcome.result.status == "failed" and outcome.model_calls == 3
    assert outcome.result.review.passed and outcome.result.budget.planning_total_aed <= 5000
    assert outcome.result.sources and outcome.result.assumptions


def test_dedicated_reasoner_and_reviewer_have_separate_clients(service: PlanningService) -> None:
    parser = FakeStructuredModelClient((parsed(),))
    reasoner = FakeStructuredModelClient((selection(service),))
    reviewer = FakeStructuredModelClient(({"notes": ["Independent reviewer"]},))
    outcome = AgentWorkflow(service, parser, reasoner=reasoner, reviewer=reviewer).start(start())
    assert outcome.result.status == "completed" and outcome.model_calls == 3
    assert parser.call_count == reasoner.call_count == reviewer.call_count == 1


def test_dedicated_reasoner_shares_the_call_cap(service: PlanningService) -> None:
    reasoner = FakeStructuredModelClient((selection(service),))
    outcome = AgentWorkflow(
        service, FakeStructuredModelClient((parsed(),)), reasoner=reasoner, call_cap=1
    ).start(start())
    assert outcome.result.status == "failed" and outcome.result.failure.code == "execution_limit"
    assert reasoner.call_count == 0


def test_stale_findings_are_rejected_at_join(service: PlanningService) -> None:
    state: GraphState = {
        "attempt": 1,
        "destination": DestinationFindings(
            attempt=0, selection=CandidateSelection.model_validate(selection(service))
        ),
        "logistics": LogisticsFindings(
            attempt=1, accommodation_id="stay_downtown", economical=False, summary="Current"
        ),
    }
    with pytest.raises(DatasetValidationError):
        nodes.merge(state, None)


def test_degraded_reasoner_falls_back_once_with_an_observable_event(
    service: PlanningService,
) -> None:
    from dubai_planner.domain.errors import ProviderDegradedError

    class Degraded:
        calls = 0

        def generate(self, prompt: str, response_model: type[ResponseT]) -> ResponseT:
            self.calls += 1
            raise ProviderDegradedError("Reasoning endpoint degraded")

    reasoner = Degraded()
    reviewer = FakeStructuredModelClient(({"notes": ["Independent OpenRouter review"]},))
    main = FakeStructuredModelClient((parsed(), selection(service)))
    outcome = AgentWorkflow(service, main, reasoner=reasoner, reviewer=reviewer).start(start())
    assert outcome.result.status == "completed" and outcome.model_calls == 4
    assert reasoner.calls == 1 and main.call_count == 2 and reviewer.call_count == 1
    assert sum(e.event_type == "data_fallback" for e in outcome.events) == 1
