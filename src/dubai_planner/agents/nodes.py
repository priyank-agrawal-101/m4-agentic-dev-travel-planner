"""Destination/logistics branches and dependency-ordered deterministic planning nodes."""

import json
from hashlib import sha256

from langgraph.runtime import Runtime

from dubai_planner.agents.context import WorkflowContext
from dubai_planner.agents.state import (
    CandidateSelection,
    DestinationFindings,
    GraphState,
    LogisticsFindings,
    QualitativeReview,
)
from dubai_planner.api.contracts import EventType, ExecutionEvent
from dubai_planner.domain.budget import calculate_budget
from dubai_planner.domain.common import AgentRole
from dubai_planner.domain.errors import (
    DatasetValidationError,
    FailureDetail,
    ModelOutputError,
    PlannerError,
    ProviderUnavailableError,
    RecordNotFoundError,
)
from dubai_planner.domain.review import IssueCode, PlanChange, RevisionRecord, Severity
from dubai_planner.services.requirements import normalize_requirements
from dubai_planner.services.review import review_draft
from dubai_planner.services.routing import PlanningCatalog
from dubai_planner.services.selection import accommodation_options, complete_candidate_ids


def prepare(state: GraphState, runtime: Runtime[WorkflowContext]) -> GraphState:
    snapshot = runtime.context.service.snapshot
    if (
        state["dataset_version"] != snapshot.dataset_version
        or state["catalog_snapshot_id"] != snapshot.snapshot_id
    ):
        raise DatasetValidationError("Catalog snapshot reference changed within the run")
    return {"destination": None, "logistics": None, "draft": None, "budget": None, "review": None}


def destination(state: GraphState, runtime: Runtime[WorkflowContext]) -> GraphState:
    req = state["requirements"]
    assert req
    snapshot = runtime.context.service.snapshot
    places = snapshot.search_places((), limit=25)
    if state["options"].candidate_ids is not None:
        places = tuple(snapshot.get_place(key) for key in state["options"].candidate_ids)
    allowed = {place.place_id for place in places}
    prompt = (
        "Choose grounded Dubai candidates for the requested trip. "
        "Return at least duration_days distinct supported attractions plus meal candidates "
        "when available. Use only allowed IDs, respect the party budget and hard constraints, "
        "and include required interests when supported. Choose economical=true if cheaper "
        "meal/attraction choices are appropriate; do not deliberately exceed the budget. "
        "On revisions use supported alternatives addressing the issue codes. "
        "Never relax requirements.\n"
        + json.dumps(
            {
                "requirements": req.model_dump(mode="json"),
                "attempt": state["attempt"],
                "issues": [code.value for code in state.get("directives", ())],
                "revision_issues": [
                    issue.model_dump(mode="json") for issue in state.get("revision_issues", ())
                ][:20],
                "prior_candidates": state.get("prior_candidate_ids", ()),
                "candidates": [
                    {
                        "id": p.place_id,
                        "area": p.area_id,
                        "interests": [i.value for i in p.interests],
                        "high_aed": [str(snapshot.get_price(k).amount.high) for k in p.price_ids],
                        "category": p.category.value,
                    }
                    for p in places
                ],
            }
        )
    )

    def validate(selection: CandidateSelection) -> None:
        if len(selection.candidate_ids) != len(set(selection.candidate_ids)) or not set(
            selection.candidate_ids
        ).issubset(allowed):
            raise ModelOutputError("Destination selection contains duplicate or unsupported IDs")

    context = runtime.context
    fallback_events: tuple[ExecutionEvent, ...] = ()
    try:
        selection = context.ledger.call(
            context.reasoner or context.model,
            prompt,
            CandidateSelection,
            validate,
            timeout_override=context.reasoning_timeout_seconds if context.reasoner else None,
        )
    except ProviderUnavailableError:
        if context.reasoner is None:
            raise
        fallback_events = (
            context.ledger.event(
                "destination",
                AgentRole.DESTINATION,
                state["attempt"],
                state.get("clarification_round", 0),
                EventType.DATA_FALLBACK,
                "Optional reasoning model unavailable; using the configured main model",
            ),
        )
        selection = context.ledger.call(context.model, prompt, CandidateSelection, validate)
    return {
        "destination": DestinationFindings(attempt=state["attempt"], selection=selection),
        "events": fallback_events,
    }


def logistics(state: GraphState, runtime: Runtime[WorkflowContext]) -> GraphState:
    req = state["requirements"]
    assert req
    catalog = PlanningCatalog(runtime.context.service.snapshot)
    normalized = normalize_requirements(req, state["options"])
    options = accommodation_options(catalog, normalized)
    if not options:
        raise RecordNotFoundError("No applicable supported accommodation/base area")
    areas = {p.area_id for p in catalog.search_places(req.interests, limit=25)}

    def score(option_id: str, area_id: str) -> tuple[int, int, int, str]:
        unreachable = hops = duration = 0
        for area in sorted(areas):
            if area == area_id:
                continue
            try:
                path = catalog.path(area_id, area, normalized.modes)
                hops += len(path)
                duration += sum(route.duration_minutes.high for route in path)
            except RecordNotFoundError:
                unreachable += 1
        return unreachable, hops, duration, option_id

    option = min(options, key=lambda item: score(item.option_id, item.area_id))
    economical = IssueCode.BUDGET_EXCEEDED in state.get("directives", ())
    return {
        "logistics": LogisticsFindings(
            attempt=state["attempt"],
            accommodation_id=option.option_id,
            economical=economical,
            summary=(
                f"Selected {option.area_id} from supported room/route evidence; "
                "rates and access remain estimates."
            ),
        )
    }


def merge(state: GraphState, runtime: Runtime[WorkflowContext]) -> GraphState:
    dest, log = state.get("destination"), state.get("logistics")
    if (
        dest is None
        or log is None
        or dest.attempt != state["attempt"]
        or log.attempt != state["attempt"]
    ):
        raise DatasetValidationError(
            "Fork/join findings are missing or belong to an earlier attempt"
        )
    req = state["requirements"]
    assert req
    normalized = normalize_requirements(req, state["options"])
    snapshot = runtime.context.service.snapshot
    supported_required = []
    for key in normalized.required_ids:
        try:
            snapshot.get_place(key)
            supported_required.append(key)
        except RecordNotFoundError:
            pass  # The unchanged required ID remains a blocking deterministic review issue.
    ids = tuple(dict.fromkeys((*dest.selection.candidate_ids, *supported_required)))
    for key in ids:
        snapshot.get_place(key)
    # Model recommendations are a shortlist, while explicit options define the permitted pool.
    completed_ids = complete_candidate_ids(PlanningCatalog(snapshot), normalized, ids)
    added_ids = tuple(key for key in completed_ids if key not in ids)
    completion_events: tuple[ExecutionEvent, ...] = ()
    if added_ids:
        completion_events = (
            runtime.context.ledger.event(
                "merge",
                AgentRole.ORCHESTRATOR,
                state["attempt"],
                state.get("clarification_round", 0),
                EventType.DATA_FALLBACK,
                "Completed the model shortlist with supported catalog choices: "
                + ", ".join(added_ids),
            ),
        )
    stay = next(
        item
        for item in snapshot.list_accommodation_options()
        if item.option_id == log.accommodation_id
    )
    return {
        "selected_options": state["options"].model_copy(
            update={"candidate_ids": completed_ids, "accommodation_area_id": stay.area_id}
        ),
        "economical": dest.selection.economical or log.economical,
        "events": completion_events,
    }


def schedule(state: GraphState, runtime: Runtime[WorkflowContext]) -> GraphState:
    req = state["requirements"]
    log = state["logistics"]
    assert req and log
    service = runtime.context.service
    stay = next(
        item
        for item in service.snapshot.list_accommodation_options()
        if item.option_id == log.accommodation_id
    )
    draft = service.construct_draft(
        normalize_requirements(req, state["selected_options"]),
        PlanningCatalog(service.snapshot),
        stay,
        state["economical"],
        state["run_id"],
    )
    return {"draft": draft}


def budget(state: GraphState, runtime: Runtime[WorkflowContext]) -> GraphState:
    draft = state["draft"]
    assert draft
    return {
        "budget": calculate_budget(
            draft.cost_lines,
            draft.requirements,
            contingency_rate=runtime.context.service.contingency_rate,
        )
    }


def review(state: GraphState, runtime: Runtime[WorkflowContext]) -> GraphState:
    draft = state["draft"]
    assert draft
    context = runtime.context
    computed, report = review_draft(
        normalize_requirements(draft.requirements, state["selected_options"]),
        draft.days,
        draft.cost_lines,
        PlanningCatalog(context.service.snapshot),
        buffer=context.service.transition_buffer_minutes,
        contingency_rate=context.service.contingency_rate,
        initial_issues=draft.initial_issues,
    )
    if computed != state["budget"]:
        raise DatasetValidationError("Budget/review state does not reconcile")
    if context.reviewer:
        prompt = (
            "Provide concise qualitative notes and suggestions based only on this "
            "checked itinerary. Do not change costs, constraints, pass/fail or status; "
            "no private reasoning. Return JSON.\n"
            + json.dumps(
                {
                    "requirements": draft.requirements.model_dump(mode="json"),
                    "days": [
                        {
                            "day": d.day,
                            "stops": [
                                {
                                    "name": s.name,
                                    "place": s.place_id,
                                    "start": str(s.start),
                                    "end": str(s.end),
                                }
                                for s in d.stops
                            ],
                        }
                        for d in draft.days
                    ],
                    "planning_total_aed": str(computed.planning_total_aed),
                    "blocking_issues": [
                        i.model_dump(mode="json")
                        for i in report.issues
                        if i.severity == Severity.BLOCKING
                    ][:15],
                }
            )
        )
        try:
            notes = context.ledger.call(
                context.reviewer,
                prompt,
                QualitativeReview,
                timeout_override=context.review_timeout_seconds,
            )
        except PlannerError as error:
            return {
                "review": report,
                "failure": FailureDetail(code=error.code, message=str(error)[:500]),
            }
        report = report.model_copy(update={"qualitative_notes": (*notes.notes, *notes.suggestions)})
    fingerprint = sha256(
        json.dumps(
            {
                "days": [d.model_dump(mode="json") for d in draft.days],
                "costs": [c.model_dump(mode="json") for c in draft.cost_lines],
                "blockers": [
                    (i.code.value, i.affected_ids)
                    for i in report.issues
                    if i.severity == Severity.BLOCKING
                ],
            },
            sort_keys=True,
        ).encode()
    ).hexdigest()
    fingerprints = state.get("fingerprints", ())
    revisions: tuple[RevisionRecord, ...] = ()
    previous = state.get("previous_draft")
    before = state.get("previous_budget")
    if state["attempt"] and previous and before:
        old = {s.place_id for d in previous.days for s in d.stops if s.place_id}
        new = {s.place_id for d in draft.days for s in d.stops if s.place_id}
        changes = (
            PlanChange(
                description=(
                    f"Candidate changes: removed {', '.join(sorted(old - new)) or 'none'}; "
                    f"added {', '.join(sorted(new - old)) or 'none'}."
                ),
                affected_ids=tuple(sorted((old - new) | (new - old))),
            ),
            PlanChange(
                description=(
                    f"Recalculated costs: AED {before.planning_total_aed:.2f} "
                    f"to AED {computed.planning_total_aed:.2f}."
                )
            ),
        )
        revisions = (
            RevisionRecord(
                revision=state["attempt"],
                issue_codes=state["directives"],
                changes=changes,
                before_total_aed=before.planning_total_aed,
                after_total_aed=computed.planning_total_aed,
                unresolved_issue_codes=tuple(
                    dict.fromkeys(
                        issue.code for issue in report.issues if issue.severity == Severity.BLOCKING
                    )
                ),
            ),
        )
    return {
        "review": report,
        "fingerprints": (*fingerprints, fingerprint),
        "repeated": fingerprint in fingerprints,
        "revisions": revisions,
    }


def revise(state: GraphState, runtime: Runtime[WorkflowContext]) -> GraphState:
    report = state["review"]
    assert report
    directives = tuple(
        dict.fromkeys(issue.code for issue in report.issues if issue.severity == Severity.BLOCKING)
    )
    dest = state.get("destination")
    return {
        "attempt": state["attempt"] + 1,
        "directives": directives,
        "previous_draft": state["draft"],
        "previous_budget": state["budget"],
        "revision_issues": tuple(
            issue for issue in report.issues if issue.severity == Severity.BLOCKING
        ),
        "prior_candidate_ids": dest.selection.candidate_ids if dest else (),
    }
