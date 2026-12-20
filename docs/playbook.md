# Dubai AI Travel Planner — Multi-Agent Execution Playbook

**Status:** Proposed execution guide; the agent runtime and API are not implemented yet.  
**Updated:** 19 December 2026.  
**Requirements:** [problemStatement.md](problemStatement.md).  
**Architecture:** [architecture.md](architecture.md).  
**Build order:** [implmentation-plan.md](implmentation-plan.md).  
**Data:** [research.md](research.md).  
**User experience:** [ui-ux.md](ui-ux.md).

## 1. Purpose and Terminology

This playbook explains how a request moves through the application, when each specialized agent is called, what it receives and returns, and how clarification, revisions, and recovery work. Sequence diagrams show interactions over time; the architecture document owns the module boundaries and graph topology.

The application has five roles: **orchestrator, destination research, logistics, budget, and review**. The specialist roles can be described as sub-agents of the planning workflow. They run as nodes/services in the same Python application; they are not separate deployments or unrestricted autonomous workers.

The **orchestrator interprets requirements and coordinates decisions**. **LangGraph schedules the node calls**, applies state updates, waits for dependencies, and follows the selected route. Specialist nodes return findings rather than recursively launching other agents. A node may call its permitted catalog or model tools; the graph remains responsible for cross-agent execution.

The **backend worker** executes one durable planning job. Parallel destination and initial-logistics nodes are bounded work inside that job. The **Vercel frontend** starts jobs and reads progress; its HTTP requests do not own the lifetime of the agent run.

## 2. Reading the Diagrams

- Time moves downward; each participant is a component or agent role.
- Solid arrows are calls or requests; dashed arrows are returned results.
- `par` groups contain independent work that may overlap.
- `alt` groups show conditional outcomes.
- Each specialist receives validated inputs and the same run-specific catalog snapshot.
- Backend API calls from the browser pass through the same-origin Vercel proxy, even when a later diagram omits that proxy for readability.

The diagrams describe intended behavior, not evidence that these interactions have already executed. Numerical examples are illustrative fixtures, not verified travel quotes.

## 3. Sequence A — Start a Job and Read Its Result

```mermaid
sequenceDiagram
    autonumber
    actor Traveler
    participant UI as Next.js frontend
    participant Proxy as Vercel API proxy
    participant API as FastAPI
    participant Store as Durable job store
    participant Worker as Backend worker
    participant Graph as LangGraph

    Traveler->>UI: Enter request in Your trip brief
    UI->>Proxy: POST /api/v1/runs with submission ID and idempotency key
    Proxy->>API: Forward validated request and trusted session identity
    API->>Store: Authorize session and atomically create or find job
    Store-->>API: Durable run ID and queued status
    API-->>Proxy: 202 for newly enqueued run
    Proxy-->>UI: Run ID and status
    UI-->>Traveler: Show queued state

    Worker->>Store: Claim job with a bounded lease
    Store-->>Worker: Request, ownership, and run references
    Worker->>Graph: Invoke workflow with run context and thread ID
    Note over Worker,Graph: The worker pins the catalog and persists checkpoints/events

    loop While the run is active and the page is visible
        UI->>Proxy: GET run status and events after last cursor
        Proxy->>API: Authorized short read
        API->>Store: Read current status and ordered events
        Store-->>API: Stage, attempt, event cursor, and result availability
        API-->>Proxy: Bounded response
        Proxy-->>UI: Current progress
        UI-->>Traveler: Show actual agent contributions and review changes
    end

    Graph-->>Worker: Completed, unresolved, unsupported, or failed outcome
    Worker->>Store: Persist terminal result and status
    UI->>Proxy: GET /api/v1/runs/{run_id}/result
    Proxy->>API: Authorized result read
    API->>Store: Read stored terminal result
    Store-->>API: Structured result
    API-->>Proxy: Result with status and evidence
    Proxy-->>UI: Render itinerary or actionable outcome
```

Return a run ID only after durable enqueue. The UI polls approximately every two seconds while visible, with backoff on read failures. Reading status, changing day tabs, inspecting sources, and downloading a stored result never initiate another generation.

If essential input is missing, the graph pauses instead of proceeding directly to a terminal itinerary; see Sequence D. A terminal `constraints_unresolved` result is inspectable/exportable but must not be labeled validated.

## 4. Sequence B — Call the Specialized Agents

This is the normal planning path once the request is supported and essential requirements can be validated.

```mermaid
sequenceDiagram
    autonumber
    participant Graph as LangGraph
    participant O as Orchestrator
    participant D as Destination research
    participant L as Logistics
    participant B as Budget
    participant R as Review
    participant Data as Pinned catalog and planning tools
    participant Model as Structured-output LLM

    Graph->>O: Parse request and explicit form fields
    O->>Model: Extract constraints using TravelRequirements schema
    Model-->>O: Structured candidate requirements
    O->>O: Validate scope, conflicts, and missing essentials
    O-->>Graph: Validated requirements and assumptions

    Graph->>Graph: Prepare attempt and clear replaceable findings
    par Destination discovery
        Graph->>D: Requirements, attempt ID, and revision directives
        D->>Data: Search supported attractions, meals, and alternatives
        Data-->>D: Bounded candidates with IDs and evidence
        D->>Model: Rank supported candidates for the traveler
        Model-->>D: Structured choices and reasons
        D->>D: Verify returned IDs and required fields
        D-->>Graph: Destination findings for this attempt
    and Initial logistics research
        Graph->>L: Requirements, attempt ID, and revision directives
        L->>Data: Read accommodation areas and transport context
        Data-->>L: Supported areas, modes, and estimate records
        L-->>Graph: Logistics context for this attempt
    end

    Note over Graph,L: Both parallel results must finish before merging
    Graph->>O: Merge destination findings and logistics context
    O-->>Graph: Selected supported candidates
    Graph->>L: Build schedule from selected candidates and requirements
    L->>Data: Estimate routes and read known hours/visit durations
    Data-->>L: Time ranges, route evidence, and constraints
    L-->>Graph: Draft days, stops, meals, breaks, and travel legs

    Graph->>B: Calculate costs from the actual draft
    B->>Data: Read applicable prices, units, fares, and fee assumptions
    Data-->>B: Supported cost records
    B->>B: Decimal arithmetic, category totals, and contingency
    B-->>Graph: Cost lines, budget summary, and cheaper alternatives

    Graph->>R: Review requirements, draft, budget, and evidence
    R->>R: Apply deterministic checks and classify issues
    R-->>Graph: Pass/fail, blocking issues, and warnings
    Graph->>Graph: Route to completion, revision, or unresolved result
    Note over Graph,R: The successful path finishes here. Blocking issues follow Sequence E
    Graph->>O: Assemble the selected terminal outcome
    O-->>Graph: PlanningResult with sources and revision history
```

The diagram shows a lean baseline: one model call for parsing and one for grounded destination reasoning. Logistics research/scheduling, budget arithmetic, and rule review can use deterministic services. Optional logistics reasoning or qualitative-review calls can be added when they improve demonstrated behavior. Every such call still counts toward the run limit.

No specialist accepts invented place IDs or unsupported exact prices. A review model's commentary cannot override a failed budget or schedule rule. An export uses the assembled stored object rather than another LLM formatting call.

## 5. Sequence C — Parallel Calls and Shared State

LangGraph passes relevant state into each node and merges returned partial updates. The state is a set of typed channels; it is not a separate agent or a mutable global object shared by worker threads.

```mermaid
sequenceDiagram
    autonumber
    participant Graph as LangGraph scheduler
    participant State as Typed state channels
    participant D as Destination node
    participant L as Logistics context node
    participant O as Merge node - orchestrator

    Graph->>State: Set attempt ID and reset previous draft/findings
    Note over Graph,State: Keep validated requirements, dataset snapshot, and revision history
    State-->>Graph: Immutable input view for this attempt

    par Destination branch
        Graph->>D: Read requirements and destination-specific context
        D-->>Graph: Return destination_findings and execution events
        Graph->>State: Update destination field and merge events by ID
    and Logistics branch
        Graph->>L: Read requirements and logistics-specific context
        L-->>Graph: Return logistics_context and execution events
        Graph->>State: Update logistics field and merge events by ID
    end

    Graph->>Graph: Wait for both branches to complete
    Graph->>State: Read current-attempt results
    State-->>Graph: Destination findings and logistics context
    Graph->>O: Invoke merge with both results
    O->>O: Check matching attempt IDs and supported candidate IDs
    O-->>Graph: Return selected_candidates
    Graph->>State: Replace selected_candidates for this attempt
```

Use an explicit barrier edge, conceptually `add_edge(["destination_research", "logistics_context"], "merge_findings")`. Both branches write different result fields. Only genuinely shared channels, such as events, need a merge reducer.

Drafts, budgets, findings, and review reports are replaced, not appended across attempts. Revision/event history uses stable IDs so checkpoint replay does not duplicate records. If either required branch fails without a supported fallback, stop and report the failure; never merge a fresh result with an older branch result.

## 6. Sequence D — Ask for Clarification and Resume

Example: “Plan a cultural trip to Dubai” supplies neither the budget nor the number of days. The system asks for those values before selecting an itinerary.

```mermaid
sequenceDiagram
    autonumber
    actor Traveler
    participant UI as Next.js frontend
    participant API as Authorized planning API
    participant Store as Durable job store
    participant Worker as Backend worker
    participant Graph as LangGraph
    participant O as Orchestrator parsing node
    participant CP as Checkpointer

    Worker->>Graph: Invoke request in its existing thread
    Graph->>O: Parse and validate requirements
    O-->>Graph: Missing duration and total AED budget
    Graph->>CP: Save interrupted thread state and question payload
    Graph-->>Worker: Interrupt with clarification questions
    Worker->>Store: Set awaiting_input and current run version
    UI->>API: GET run status
    API->>Store: Read authorized paused run
    Store-->>API: Questions and run version
    API-->>UI: clarification_required
    UI-->>Traveler: Ask for days and total party budget

    Traveler->>UI: Provide 4 days and AED 5,000
    UI->>API: POST clarifications with run version and idempotency key
    API->>Store: Validate ownership/version and enqueue resume once
    Store-->>API: Same run queued for resume
    API-->>UI: Resume accepted
    Worker->>Store: Claim resume job
    Store-->>Worker: Existing thread and validated answers
    Worker->>Graph: Invoke Command(resume=answers)
    Graph->>CP: Restore interrupted thread
    CP-->>Graph: Preserved request and state
    Graph->>O: Revalidate full request with supplied answers
    O-->>Graph: Ready requirements and assumptions
    Note over Graph,O: Continue with the parallel agent sequence
```

Clarification uses the same run/thread and authorized snapshot. It does not increment the itinerary revision count. A duplicate submission resolves to the same resume operation, while a stale run version is rejected.

Code before an interrupt may execute again on resume. Keep it replay-safe, avoid duplicate side effects, and place expensive model/network work in separately checkpointed steps where appropriate. Missing values must not be silently defaulted when they determine budget or trip length.

## 7. Sequence E — Review and Call Agents Again for Revision

The sample numbers below illustrate the mechanism: an AED 5,280 initial planning total exceeds an AED 5,000 budget, and a supported change reduces the total to AED 4,268. These are example fixtures, not verified travel prices or executed results.

```mermaid
sequenceDiagram
    autonumber
    participant Graph as LangGraph
    participant R as Review agent
    participant O as Orchestrator
    participant D as Destination agent
    participant L as Logistics agent
    participant B as Budget agent
    participant State as Shared state and history

    Graph->>R: Review initial draft and AED 5,280 total
    R-->>Graph: Blocking BUDGET_EXCEEDED for AED 5,000 budget

    alt Revisions remain and a supported alternative exists
        Graph->>O: Create directives from review issue codes
        O-->>Graph: Replace costly experience with supported heritage option
        Graph->>State: Increment revision_count once and clear attempt fields
        Note over Graph,State: Preserve budget, hard constraints, and dataset snapshot
        par Revised destination research
            Graph->>D: Requirements and targeted revision directives
            D-->>Graph: Supported revised candidates and alternatives
        and Revised initial logistics
            Graph->>L: Requirements and targeted revision directives
            L-->>Graph: Current-attempt accommodation and transport context
        end
        Graph->>O: Join and merge both current-attempt findings
        O-->>Graph: Revised selected candidates
        Graph->>L: Rebuild schedule and travel legs
        L-->>Graph: Revised draft
        Graph->>B: Recalculate actual revised cost lines
        B-->>Graph: Sample total AED 4,268
        Graph->>R: Check revised schedule, budget, and all hard constraints
        R-->>Graph: No blocking issues, retain any warnings
        Graph->>State: Record resolved issues, changed stops, and before/after costs
        Graph->>O: Assemble completed itinerary
        O-->>Graph: Completed result with revision history
    else Limit reached, repeated unchanged failure, or no viable alternative
        Graph->>O: Assemble best draft and unresolved issue report
        O-->>Graph: constraints_unresolved
    end
```

A further failed review can repeat this sequence while the limit permits it. There are at most **two revisions after the initial draft**, for three complete attempts. Each attempt reruns both research branches before scheduling, budgeting, and reviewing; selective reruns are deferred to avoid stale joins.

Changing the hotel area, activity, or transport mode must preserve explicit exclusions and must-haves. The orchestrator cannot increase the requested budget or remove a hard constraint to make the review pass. Stop early when no supported alternative exists or identical drafts/issues recur.

## 8. Sequence F — Resolve an Uncertain Start Without Duplicate Jobs

```mermaid
sequenceDiagram
    autonumber
    participant UI as Next.js frontend
    participant API as Authorized planning API
    participant Store as Durable job store
    participant Worker as Backend worker

    UI->>API: POST start with submission S and key K
    API->>Store: Atomically insert or find job for session and K
    Store-->>API: Run R durably recorded
    Note over UI,API: The browser loses the start response
    Worker->>Store: Claim R and continue independently

    UI->>API: GET /v1/submissions/S
    API->>Store: Find submission owned by this session
    alt Submission is already recorded
        Store-->>API: Existing run R and its current status
        API-->>UI: Existing run reference
        UI->>API: Read R status and events
        Note over UI,Worker: No second job or generation request is needed
    else No recorded submission is currently found
        Store-->>API: Authorized not-found response
        API-->>UI: Submission not found
        UI->>API: Deliberately retry unchanged request with the same S and K
        API->>Store: Atomic insert or find under the same uniqueness constraint
        Store-->>API: Exactly one run for the session and K
        API-->>UI: Run reference
    end
```

A not-found read is not proof that the earlier request could never arrive. Retrying with the same key and unchanged request remains essential to prevent duplicates. Reusing a key for different input returns a conflict.

Browser refresh reads the existing authorized run and does not automatically resubmit. Backend restart reconciles expired leases against durable jobs, graph checkpoints, and terminal results before resuming. Replayed event/revision writes use stable IDs; model calls repeated after interruption still count toward the call budget.

## 9. Agent Invocation Contracts

These node names and signatures are proposed implementation conventions. The graph supplies typed state and injected execution context; they do not require a new messaging service or an agent base-class hierarchy.

| Called node / role | When LangGraph invokes it | Relevant input | Returned state update |
| --- | --- | --- | --- |
| `parse_requirements` / orchestrator | Initial request or clarification resume | Request text, explicit fields, supplied answers | Validated requirements, questions, assumptions, or unsupported scope |
| `prepare_attempt` / orchestration | Before each complete planning attempt | Requirements, revision count/directives, snapshot reference | Current attempt identifier and cleared replaceable fields |
| `destination_research` / destination | Parallel branch after preparation | Interests, constraints, permitted candidates, directives | `destination_findings` and concise events |
| `logistics_context` / logistics | Other parallel branch after preparation | Accommodation/transport preferences and catalog context | `logistics_context` and concise events |
| `merge_findings` / orchestrator | After both branches finish | Two matching-attempt results | `selected_candidates` |
| `build_schedule` / logistics | After candidate merge | Requirements, selected places, accommodation, routes/hours | `draft_itinerary` |
| `calculate_budget` / budget | After schedule construction | Actual stops/legs/stay, price units, traveler counts | `cost_lines`, `budget_summary`, affordable alternatives |
| `review_itinerary` / review | After budget calculation | Requirements, draft, totals, evidence | `review_report` |
| `coordinate_revision` / orchestrator | Blocking issues with attempts/alternatives remaining | Issues, affected IDs, previous draft, alternatives | Incremented count and targeted `revision_directives` |
| Terminal assembly / orchestrator | Review passes, scope is unsupported, or revision cannot continue | Current state and selected outcome | `final_result` and authoritative status |

Conceptual call shape:

```python
# Illustrative contract, not a runnable implementation.
def destination_research_node(state, context):
    candidates = context.catalog.search_places(state["requirements"])
    findings = context.destination_service.research(
        requirements=state["requirements"],
        candidates=candidates,
        revision_directives=state["revision_directives"],
        attempt_id=context.current_attempt_id,
    )
    return {"destination_findings": findings}
```

The service may call a structured-output LLM with a bounded supported candidate set. The node returns a partial update; it does not mutate shared state, instantiate provider clients, load secrets, render frontend content, or call logistics/budget/review nodes itself. The composition root injects dependencies, and graph edges handle downstream calls.

## 10. Shared Context and State Rules

| Context | Lifetime | Rule |
| --- | --- | --- |
| Run/thread identity and session ownership | Entire run | Stable across retries and clarification; every API operation is authorized |
| Dataset snapshot and version | Entire run | Immutable; a refresh affects later runs |
| Validated requirements | Until explicit clarification changes input | Preserve through itinerary revisions; do not repeatedly parse unchanged input |
| Current-attempt findings, draft, budget, review | One attempt | Replace/clear before the next attempt; verify result attempt IDs |
| Revision history | Entire run | Append idempotently with changed stops, costs, and resolved/unresolved issues |
| Execution events | Entire run | Stable IDs and ordered sequence/cursor; no private reasoning or secrets |
| Provider clients and catalog access | Execution context | Injected read-only access where applicable; not serialized wholesale in graph state |

An `attempt_id` may be metadata attached to findings or execution context. It is distinct from the durable API `run_version`, which guards clarification writes. `revision_count=0` means the initial draft; values 1 and 2 mean the permitted revision attempts.

The graph owns state transitions. A reviewer returns issues; a conditional route selects the next step. A terminal `completed` status is persisted only after required checks pass and the result is assembled successfully.

## 11. Permitted Tools and Data Access

| Capability | Typical caller | Boundary |
| --- | --- | --- |
| Structured requirement extraction | Orchestrator | Validate returned requirements; missing essentials trigger clarification |
| `search_places` / `get_place` | Destination and orchestrator | Supported catalog IDs, bounded results, source references |
| `list_accommodation_options` | Logistics | Area/property estimates with occupancy, nights, and fee assumptions |
| `estimate_route` | Logistics | Curated duration ranges or disclosed heuristics; no invented live navigation |
| `get_price_records` | Budget | Applicable units/quantities/eligibility; unknown price is not zero |
| Rule checks | Review and planning services | Deterministic budget, timing, evidence, and hard-constraint acceptance |
| Optional forecast adapter | Data/planning service | Known dates within returned coverage; failure does not block the baseline |
| Optional Overpass preparation | Dataset maintenance | Policy-compatible queries publish reviewed records before runs |

The baseline uses no live travel-data call, although configured AI generation still requires the LLM provider. Paid Google Maps APIs and CrewAI are excluded. Public Nominatim is not automatically integrated. Agents cannot issue unrestricted browser, filesystem, shell, or arbitrary-URL actions.

## 12. Events the Frontend Should Display

| Event | Example summary | What it establishes |
| --- | --- | --- |
| `node_started` | Destination research started, attempt 0 | The node actually began |
| `node_completed` | Returned 8 supported cultural/food candidates | A validated node result is available |
| `data_fallback` | Forecast unavailable; using weather-independent suggestions | An optional-data fallback occurred |
| `review_issue` | Planning total exceeds the budget | A real checked issue exists |
| `revision_started` | Attempt 1 will replace an expensive activity | Another attempt was scheduled |
| `run_completed` | Stored completed result with 1 revision | A completed result was persisted |

Unresolved, unsupported, or failed terminal outcomes use explicit statuses and an outcome event with that status; they are never announced as a validated itinerary. Progress payloads include run ID, attempt, node/role, event ID/sequence, timestamp, and a concise summary. Do not expose credentials, raw prompts/provider responses, or private chain-of-thought.

The horizontal trip brief remains editable UI state. Editing it does not change an existing accepted result until a deliberate new submission creates another run. The UI presents real stage/attempt changes rather than fabricated percentages or simulated agent messages.

## 13. Limits, Failures, and Recovery Decisions

| Situation | Required response |
| --- | --- |
| Missing duration/budget or conflicting explicit inputs | Pause and request clarification before itinerary planning |
| Unsupported destination or invalid scope | Return unsupported scope or a field error; do not silently substitute Dubai/dates |
| Malformed model output | At most one bounded repair, counted toward the call cap; otherwise a typed failure |
| Optional provider timeout/empty response | Use supported local data and emit a concise fallback event |
| Core catalog corrupt or missing | Fail startup/run explicitly; do not fabricate data |
| Required branch fails without a viable fallback | Stop the dependent join and return a technical failure |
| Over-budget or infeasible draft | Review issue and bounded revision, if supported alternatives remain |
| Repeated unchanged failure or no affordable supported option | Return `constraints_unresolved` with the best draft and exact unmet constraints |
| Duplicate start/resume | Resolve under scoped idempotency; do not run again |
| Stale clarification version | Reject conflict and read current run state |
| Another session's run ID | Deny access without exposing private state |
| Browser disconnect | Backend continues; later reads restore status/result |
| Backend restart | Reconcile leases/checkpoints before resuming; prevent duplicated history |
| Execution/model limit reached | Return the honest unresolved/technical outcome and preserve useful draft evidence where available |

Use the [implementation plan's efficiency policy](implmentation-plan.md#13-model-data-and-runtime-efficiency): target roughly 2–4 structured model calls for an ordinary run and initially cap the entire run at 12, including repairs/retries and all revisions. These are proposed limits to validate, not measured performance. Permit two itinerary revisions, with separate bounded provider retries and network/node/total-run deadlines.

Model calls, including calls repeated after an interrupted checkpoint, must be counted durably. Arithmetic and rule review do not need an LLM; an LLM's output is never sufficient evidence of feasibility.

## 14. Demonstration Walkthrough

Use this walkthrough after the corresponding implementation phases are complete. The existing HTML preview remains a separate sample-data design artifact.

1. Submit the 4-day AED 5,000 cultural/local-food/beach request in **Your trip brief**.
2. Inspect the extracted requirements and explicit assumptions; answer clarification if required.
3. Show destination research and initial logistics overlapping, with separate findings.
4. Show that scheduling waits for both research branches and includes actual travel estimates.
5. Inspect category costs, source/estimate labels, and deterministic review results.
6. Replay the controlled over-budget integration scenario; show the blocking issue and the next attempt's supported change.
7. Confirm that the updated schedule and costs are reviewed again, and inspect the recorded differences.
8. Export the stored result, preserving its status, assumptions, sources, and revisions.
9. Refresh the browser and confirm that a status read restores the same authorized run without generation.
10. Demonstrate an impossible budget and show bounded termination with unresolved constraints.

### Evidence Checklist

- [ ] Both parallel results belong to the same attempt and dataset snapshot.
- [ ] All scheduled place IDs and price/route references resolve.
- [ ] Category totals, contingency, and planning total reconcile in AED.
- [ ] A genuine constraint violation is detected and corrected in the integration scenario.
- [ ] A correction is accepted only after another review; unresolved constraints stay explicit.
- [ ] Clarification resumes the same thread without incrementing revision count.
- [ ] Duplicate submissions, refreshes, and exports do not trigger extra generation.
- [ ] Session ownership and backend-restart recovery pass their checks.
- [ ] Actual model-call/revision counts are recorded separately from the sample UI.

Build these behaviors in the phased order in [implmentation-plan.md](implmentation-plan.md). This playbook describes the runtime interactions; it does not replace implementation checks or claim that live/provider/hosted verification has already passed.
