# Dubai AI Travel Planner — Architecture

**Status:** Phase 0 foundation implemented locally; planning services, graph, API runtime, and frontend remain proposed.  
**Updated:** 19 December 2026.  
**Requirements:** [problemStatement.md](problemStatement.md).  
**Data sources and acquisition decisions:** [research.md](research.md).
**Frontend and UX:** [ui-ux.md](ui-ux.md) and [DESIGN.md](DESIGN.md).
**Phased implementation:** [implmentation-plan.md](implmentation-plan.md).
**Execution sequences and agent calls:** [playbook.md](playbook.md).
**Implemented API schemas:** [api-contract.md](api-contract.md).  
**Foundation evidence:** [phase-0-verification.md](phase-reports/phase-0-verification.md).
**Phase reports:** [phase-reports/README.md](phase-reports/README.md).  
**Phase 1 data collection:** [phase-1-data-collection-plan.md](phase-1-data-collection-plan.md).

## 1. Architectural Goals and Scope

Build a Next.js web application hosted on Vercel, backed by a Python/FastAPI service that transforms a natural-language request into a structured Dubai itinerary through five specialized agent roles orchestrated by LangGraph. The demonstration must make parallel work, shared state, budget validation, and bounded revisions visible to the user. Streamlit is an optional local debugging interface, not the primary frontend.

The initial release supports Dubai trips lasting 1–7 days, a total trip budget in AED, accommodation-area recommendations, activities, meals, and estimated transportation. It excludes flight costs by default and displays that assumption. Accommodation prices, ticket availability, and travel durations are estimates unless their individual source records establish something more specific.

### 1.1 Core Decisions

| Decision | Chosen approach | Reason |
| --- | --- | --- |
| Agent orchestration | LangGraph only | Demonstrates explicit state, parallel branches, joins, and conditional feedback |
| User interface | Next.js App Router, React, TypeScript, CSS Modules and shared tokens | Responsive product experience; follows reusable patterns in the existing projects |
| Frontend hosting | Vercel | Preview and production frontend deployment; not yet deployed |
| Runtime topology | Vercel frontend plus one persistent Python/FastAPI backend replica | Keeps long LangGraph runs independent of frontend request lifetimes |
| Backend hosting | Persistent Python service, with Railway as a candidate | Supports worker lifecycle, checkpoints, and durable local storage; exact host is not yet selected |
| Data baseline | Versioned, curated JSON files | Reproducible demonstrations without external travel-data access |
| External enrichment | Optional adapters, disabled by default | External outages and quotas cannot prevent a local-data demonstration |
| Google integrations | No Google Places, Routes, or paid Maps APIs | Matches the current project constraint |
| LLM responsibility | Interpret requirements, rank supported candidates, propose revisions, explain results | Uses language reasoning where it adds value |
| Deterministic responsibility | Price arithmetic, timing checks, provenance checks, and final acceptance | An LLM cannot certify its own unsupported calculations |
| Validation | Pydantic at boundaries; pure domain rules for feasibility | Separates malformed data from an infeasible itinerary |
| State persistence | In-memory locally; compatible SQLite checkpointer on persistent backend storage before hosted runs | Clarification and recovery survive browser refresh; hosted recovery must survive backend restart |
| Run execution | Durable SQLite job records and one bounded backend worker | Start returns promptly; progress is polled; no queue broker is required for one replica |
| Persistent run history | Run/job records, event log, and final outputs on backend storage | Required for hosted recovery; a general user history feature remains optional |

An external-data-free run still requires an available configured LLM. A separately labeled fixture mode can demonstrate orchestration without an LLM, but it must not be presented as live AI generation.

### 1.2 Non-Goals

- Hotel booking, ticket purchases, payments, or inventory reservations.
- Guaranteed real-time prices, traffic-aware arrival times, or live crowd measurements.
- A commercial search engine or an unrestricted web-browsing agent.
- CrewAI, framework comparisons, distributed microservices, vector databases, or autonomous tool installation.
- Full public-transit route optimization without an accessible, validated timetable feed.

## 2. System Structure

```mermaid
flowchart TB
    U[Traveler] --> UI[Next.js UI on Vercel]
    UI --> PX[Same-Origin API Proxy]
    PX --> API[FastAPI on Persistent Python Host]
    API --> JQ[Durable Job Records and Backend Worker]
    JQ --> PS[Planning Service]
    PS --> LG[LangGraph Workflow]
    LG --> A[Five Agent Roles]
    A --> LLM[Configured Structured-Output LLM]
    A --> DS[Data and Planning Services]
    DS --> DR[Domain Models and Pure Rules]
    DS --> JD[Curated JSON Catalog]
    DS -. Optional enrichment .-> EP[Overpass or Weather Adapters]
    DS --> RC[Run-Specific Data Snapshot]
    LG --> CP[Persistent Hosted Checkpointer]
    LG --> EV[Execution Events and Revision History]
    EV --> API
    API -->|Bounded status and event reads| PX
    LG --> OUT[Structured Itinerary and Review Report]
    OUT --> API
    OUT --> EX[JSON and Markdown Export]
```

Separate acquisition from trip planning. A maintenance script or deliberate refresh prepares normalized travel data. Planning reads a catalog snapshot rather than scraping tourism websites on every request. Optional weather enrichment can be fetched for supported trip dates; optional place enrichment should preferably be prepared and reviewed before a demonstration.

### 2.1 Dependency Direction

```text
entrypoints -> services -> domain
adapters ----------------> domain ports
composition root --------> concrete services and adapters
```

Domain modules contain no frontend, FastAPI, Streamlit, LangGraph, HTTP-client, environment-variable, or vendor-SDK dependencies. Services coordinate domain functions and injected collaborators. Adapters translate external formats and failures into project-owned types. The composition root loads settings and constructs concrete dependencies once. TypeScript owns presentation; Python owns planning rules and authoritative validation.

## 3. Request and Output Contracts

### 3.1 Travel Requirements

Use a validated `TravelRequirements` model with these fields:

| Field | Meaning and validation |
| --- | --- |
| `destination` | Dubai; an explicit request for another destination returns `unsupported_request` |
| `duration_days` | Integer from 1 to 7; required before itinerary generation |
| `total_budget_aed` | Positive Decimal; interpreted as the total party budget unless the user explicitly says per person |
| `travelers` | Positive integer; default one, recorded as an assumption if omitted |
| `start_date`, `end_date` | Optional local dates; inclusive date count must match duration when both are supplied |
| `arrival_time`, `departure_time` | Optional Dubai-local times limiting the first and last days |
| `interests` | Normalized interests, such as culture, local food, beaches, shopping, and architecture |
| `hard_constraints` | Explicit must-haves and exclusions that must be satisfied or reported unresolved |
| `soft_preferences` | Ranked preferences, such as affordable accommodation or lower-crowd activities |
| `accommodation_preference` | Area, room/comfort preference, or user-provided accommodation details |
| `transport_preferences` | Walking, public transport, taxi; disallowed modes are hard constraints |
| `pace` | Relaxed, balanced, or active; default balanced with a visible assumption |
| `budget_scope` | Included categories and flight exclusion; ambiguity affecting totals requires clarification |
| `assumptions` | Explicit defaults and their reasons |

The web form may supply duration, budget, travelers, and dates alongside the natural-language request. Explicit structured fields take precedence over inferred values; conflicting explicit values require clarification. A missing budget or duration must not be silently invented. If dates are absent, label days as Day 1, Day 2, and so on and avoid date-specific weather or closure claims.

Children's discounts, mobility requirements, dietary restrictions, and special room arrangements are honored only when supported by the data. Ask for missing price-critical details or disclose a conservative pricing assumption; do not invent eligibility or guarantee accessibility.

### 3.2 Domain Models

| Model | Essential content |
| --- | --- |
| `SourceReference` | Source ID, URL when applicable, publisher/origin, retrieval date, effective date if known, license/usage note |
| `EvidenceValue` | Value, evidence kind, source references, freshness, and assumptions |
| `Place` | Stable ID, category, name, area, coordinates if known, interests, duration, opening-hours evidence, price references |
| `AccommodationOption` | Area or named property, occupancy basis, nightly AED range, fee treatment, source references |
| `RouteEstimate` | Origin/destination IDs, mode, distance if known, duration range, cost basis, evidence kind |
| `ScheduledStop` | Place ID, day, start/end times, role such as attraction or meal, linked route and price references |
| `DayPlan` | Available time window, ordered stops, transit legs, breaks, meals, daily costs |
| `CostLine` | Unique ID, category, unit price range, unit basis, quantity, low/high totals, evidence |
| `BudgetSummary` | Category totals, subtotal range, contingency, planning total, available budget, remaining amount |
| `ValidationIssue` | Rule code, severity, affected IDs, explanation, and suggested revision action |
| `ReviewReport` | Deterministic pass/fail, blocking issues, warnings, and optional qualitative observations |
| `RevisionRecord` | Attempt number, issues addressed, substitutions, schedule changes, and budget change |
| `PlanningResult` | Status, requirements, itinerary, budget, evidence, assumptions, review, and revision history |

Evidence kinds are `primary_source`, `api_derived`, `curated_estimate`, and `assumed`. Freshness and verification are separate attributes: a recently retrieved record is not automatically correct, and a primary source can still be outdated for the travel date.

All generated itinerary place IDs must resolve to the run catalog. An agent may recommend adding a new candidate to a future dataset, but cannot turn an unsupported invented place into an accepted scheduled stop.

### 3.3 Result Statuses

| Status | UI behavior |
| --- | --- |
| `completed` | Show the itinerary, checked constraints, estimates, and any non-blocking warnings |
| `clarification_required` | Show specific missing/conflicting fields and preserve the run for resume |
| `constraints_unresolved` | Show the best available draft and the exact unmet constraints; do not label it validated |
| `unsupported_request` | Explain the supported scope and the incompatible requirement |
| `failed` | Show a sanitized actionable error and allow a new run |

The export schema includes `schema_version`, `run_id`, `dataset_version`, `timezone`, `status`, `requirements`, `days`, `accommodation`, `budget`, `sources`, `assumptions`, `review`, and `revisions`. Decimal money is serialized as decimal strings in JSON to preserve precision.

## 4. LangGraph Workflow

### 4.1 Multi-Agent Architecture at a Glance

The system turns one travel request into a reviewed itinerary by assigning different responsibilities to five agents. **LangGraph coordinates the order of work and carries their shared state.** The agents are roles inside the same Python application, rather than independently deployed services.

Read the diagram from top to bottom. Destination research and initial logistics run in parallel. Both must finish before the orchestrator combines their findings. The logistics agent then builds the schedule, the budget agent calculates costs, and the review agent checks the complete draft. A failed review can trigger up to two revisions after the initial draft.

```mermaid
flowchart TD
    REQUEST["Traveler's request<br/>Days, budget, interests, and preferences"]

    subgraph GRAPH["LangGraph: five specialized agent roles"]
        O["1. Orchestrator Agent<br/>Extract requirements and coordinate the plan"]
        FORK["Prepare planning attempt"]

        subgraph PARALLEL["Run these two tasks in parallel"]
            D["2. Destination Research Agent<br/>Find suitable attractions, food, and alternatives"]
            L["3. Logistics Agent: initial research<br/>Find accommodation areas and transport context"]
        end

        JOIN["1. Orchestrator: wait for both results<br/>Combine supported candidates and logistics"]
        SCHEDULE["3. Logistics Agent: scheduling<br/>Order activities, add travel time, and fit each day"]
        B["4. Budget Agent<br/>Calculate AED costs and affordable alternatives"]
        R["5. Review Agent<br/>Check budget, timing, preferences, and evidence"]
        DECISION{"Any blocking<br/>constraint violations?"}
        REVISE["1. Orchestrator: coordinate revision<br/>Use review issues to change the next attempt"]
    end

    STATE["Shared LangGraph state<br/>Requirements, findings, draft, costs,<br/>review issues, and revision history"]
    PASS["Completed itinerary<br/>Day plans, budget, sources, and warnings"]
    UNRESOLVED["Best available draft<br/>Explain the constraints that remain unresolved"]

    REQUEST --> O
    O --> FORK
    FORK --> D
    FORK --> L
    D --> JOIN
    L --> JOIN
    JOIN --> SCHEDULE
    SCHEDULE --> B
    B --> R
    R --> DECISION
    DECISION -->|No| PASS
    DECISION -->|Yes: revisions remain| REVISE
    REVISE --> FORK
    DECISION -->|Limit reached or no viable alternative| UNRESOLVED
    STATE -. Available to every graph node .-> GRAPH

    classDef agent fill:#e6f0e9,stroke:#18594e,color:#183c39;
    classDef context fill:#fbefdb,stroke:#9b6325,color:#183c39;
    classDef result fill:#f7f4ee,stroke:#60716b,color:#183c39;
    class O,D,L,JOIN,SCHEDULE,B,R,REVISE agent;
    class STATE context;
    class PASS,UNRESOLVED result;
```

**Solid arrows** show execution and dependencies. The **dotted connection** means shared context is available to all graph nodes; it is not another execution step. Each node reads the relevant state and returns its own updates. The data catalog is pinned for the run, so every agent and revision works from the same source snapshot.

| Stage | What the agents contribute | What the next stage receives |
| --- | --- | --- |
| Understand | Orchestrator extracts the travel requirements and identifies required clarification | Validated constraints and visible assumptions |
| Research in parallel | Destination agent proposes supported places; logistics agent researches areas and transportation | Two complementary findings from the same attempt |
| Combine and schedule | Orchestrator joins the findings; logistics agent builds geographically practical days | A draft with activities, meals, accommodation, and travel estimates |
| Calculate | Budget agent uses deterministic price arithmetic and explicit cost units | Category totals, contingency, and projected AED expenditure |
| Review | Review agent applies deterministic checks and optional qualitative preference review | Passed checks, warnings, or structured blocking issues |
| Revise or finish | Orchestrator directs another attempt, assembles a completed result, or reports unresolved constraints | A result with an honest status and revision history |

For example, if a 4-day AED 5,000 draft exceeds the budget, the budget calculation exposes the excess and the reviewer returns `BUDGET_EXCEEDED`. The orchestrator asks the next attempt to use supported lower-cost accommodation or activities. Logistics rebuilds the schedule, budget recalculates the total, and review checks it again. The requested budget stays unchanged, and a corrected plan is only accepted after it passes the blocking checks.

The LLM helps interpret requests, choose supported recommendations, and explain revisions. Python rules own cost arithmetic and acceptance checks. Agent tools read the curated catalog and optional configured providers; they do not autonomously browse arbitrary websites or invent prices. The Vercel frontend starts a job through FastAPI and reads stored progress/results while this workflow runs on the backend.

### 4.2 Detailed Graph Topology

The following diagram adds clarification, unsupported requests, and terminal assembly to the agent-level overview above.

```mermaid
flowchart TD
    S[START] --> P[Parse Requirements: Orchestrator]
    P --> Q{Requirements Ready?}
    Q -->|Missing or conflicting| CL[Clarify / Interrupt]
    CL -->|Resume with user input| P
    Q -->|Unsupported| US[Unsupported Result]
    Q -->|Ready| FF[Prepare Planning Attempt]
    FF --> D[Destination Research Agent]
    FF --> L[Logistics Agent: Area and Transport Context]
    D --> M[Join and Merge: Orchestrator]
    L --> M
    M --> SC[Logistics Agent: Build Schedule]
    SC --> B[Budget Agent]
    B --> R[Review Agent]
    R --> RT{Review Outcome}
    RT -->|No blocking issues| F[Assemble Completed Result]
    RT -->|Issues and attempts remain| V[Revision Coordinator: Orchestrator]
    V --> FF
    RT -->|Limit or no viable revision| UR[Assemble Unresolved Result]
    F --> E[END]
    UR --> E
    US --> E
```

The five roles need not correspond to exactly five graph nodes. Logistics has an initial independent research node and a later schedule node because ordering specific attractions depends on destination research.

Use an explicit barrier join, conceptually `add_edge(["destination_research", "logistics_context"], "merge_findings")`. Two separate ordinary incoming edges must not be used as a substitute for an intentional wait-for-both join. Each revision re-enters the same fork and completes both branches; the MVP avoids selective reruns that could accidentally join fresh findings with an earlier attempt.

### 4.3 Shared State and Ownership

Use a typed LangGraph state, with Pydantic models as validated values. Nodes return partial updates instead of mutating shared objects.

| State field | Writer | Update semantics |
| --- | --- | --- |
| `run_id`, `dataset_version`, `catalog_snapshot_id` | Run initialization | Fixed for a run |
| `raw_request`, `structured_inputs` | UI/input boundary | Updated only by an explicit clarification submission |
| `requirements`, `clarification_questions` | Parse node | Replace after validation |
| `revision_count`, `revision_directives` | Revision coordinator | Replace; increment once for each new attempt |
| `destination_findings` | Destination node | Replace for the current attempt |
| `logistics_context` | Logistics context node | Replace for the current attempt |
| `selected_candidates` | Merge node | Replace; verify both branch attempt IDs match |
| `draft_itinerary` | Schedule node | Replace |
| `budget_summary`, `cost_lines` | Budget node | Replace |
| `review_report` | Review node | Replace |
| `revision_history` | Revision coordinator | Append once per revision with an idempotent record ID |
| `execution_events` | All nodes | Merge by event ID; sort for display by time and stable tie-breaker |
| `final_result`, `status` | Terminal assembly nodes | Replace |

Parallel nodes write different result fields. A reducer is required only for genuinely shared channels, such as execution events. No reducer should concatenate successive draft itineraries or budgets: those are replacements. The preparation node clears attempt-dependent fields before the fork so missing new results cannot reuse stale data.

Keep the catalog immutable for a run. Store a snapshot reference in graph state and supply read-only catalog access through the execution context. A catalog refresh affects subsequent runs, not a plan already under review.

### 4.4 Agent Responsibilities and Tools

| Agent role | Inputs | Output | Available capabilities | Boundaries |
| --- | --- | --- | --- | --- |
| Orchestrator | Request, validated requirements, branch results, review issues | Parsed requirements, merged candidates, revision directives, final synthesis | Structured-output LLM; validation; candidate lookup | Cannot discard hard constraints or change the budget without user input |
| Destination Research | Interests, constraints, catalog snapshot, revision directives | Ranked supported attractions, meal candidates, alternatives, reasons | Filter/search curated places; optional reviewed enrichment | Must reference existing source-backed IDs; no unrestricted browsing |
| Logistics | Requirements and accommodation/transport data; later selected candidates | Accommodation options, transport context, ordered schedule, route estimates | Catalog lookup; route-estimation service; schedule builder | Cannot label distance heuristics as live navigation or assume unknown opening hours |
| Budget | Schedule, accommodation, price/rate records, traveler counts | Cost lines, category totals, planning total, lower-cost substitutions | Pure budget calculator; price lookup | Does not rely on LLM arithmetic or make up exact hotel quotes |
| Review | Requirements, draft, budget, evidence | Blocking issues, warnings, preference commentary | Pure rule checks; optional structured qualitative LLM review | An LLM cannot override a failed deterministic check |

Use constrained application functions as tools: `search_places`, `get_place`, `list_accommodation_options`, `estimate_route`, and `get_price_records`. Query parameters are validated and bounded. These may be called directly by a service or exposed as tool schemas; a free-form tool-calling loop is unnecessary for every role.

Prompt templates specify role, task, supported inputs, output schema, permitted IDs, assumptions, and revision directives. Pass the relevant catalog subset rather than the entire dataset or raw web pages. Limit a malformed structured response to one repair attempt, then report a typed failure or use an explicitly supported deterministic fallback.

### 4.5 Clarification and Resume

Use a LangGraph interrupt for required user information and a checkpointer keyed by a unique `thread_id`. The API returns structured questions; the UI submits answers to a run-specific clarification endpoint. The backend authorizes access and resumes that thread with `Command(resume=...)`. Resume input is validated and the requirement parser re-evaluates the full request with the supplied corrections.

Nodes containing an interrupt must be replay-safe: resumed execution may restart code in that node. Place network calls and side effects after clarification or in separate nodes. Local exploration may use an in-memory checkpointer; persistent hosted checkpointing and restart/recovery checks are required before claiming recoverable deployment.

## 5. Scheduling, Budgeting, and Review

### 5.1 Schedule Construction

1. Select a practical accommodation area using affordability, interests, and access to transport.
2. Group candidates by neighborhood or proximity to reduce cross-city backtracking.
3. Select a bounded number of activities for the requested pace, with explicit meal and rest slots.
4. Estimate route durations between consecutive stops and the accommodation; use supported modes only.
5. Place stops into each day's available window, respecting known opening hours and the upper route-duration estimate plus a configurable transition buffer.
6. Replace or remove stops that do not fit; preserve required interests and explicit must-haves where feasible.

Use Dubai-local dates and times (`Asia/Dubai`). Internally, minutes from the day's start are sufficient for a simple same-day schedule; convert to timezone-aware datetimes when dates are present. Avoid overnight activities in the MVP unless a later extension explicitly models cross-midnight intervals.

The default day window is 09:00–20:00 when arrival/departure times are absent; show it as an assumption. Add a proposed 15-minute transition buffer and at least one meal/rest opportunity in each substantial day. These are configurable planning defaults, not source-verified travel facts.

For transport, use a curated origin/destination or area-to-area estimate first. If only coordinates are available, a documented distance heuristic may produce a broad fallback range, with an uncertainty flag. Straight-line distance is a lower bound, not a road route. If neither supported estimates nor usable coordinates exist, report missing logistics evidence rather than generating a precise duration.

Transit estimates include access walking, expected wait, transfer time, and egress when those components are known. A road-routing response does not supply a metro or bus timetable. RTA zone pricing is used only when the traversed zones and ticket/card product are supported by the data; otherwise use a disclosed conservative transport allowance.

### 5.2 Budget Calculation

Every cost has an explicit basis: `per_person`, `per_room_night`, `per_vehicle`, `per_group`, or another validated unit. Quantity is derived from the actual itinerary and traveler/room assumptions.

```text
line_low  = unit_low  × quantity
line_high = unit_high × quantity
category_total = sum(unique cost lines in category)
subtotal_low/high = accommodation + food + transport + activities + explicit fees
contingency = round_currency(subtotal_high × contingency_rate)
planning_total = subtotal_high + contingency
remaining_budget = requested_budget - planning_total
```

Use `Decimal`, AED precision of two decimal places, and one documented rounding policy. Set the proposed contingency rate to 10%, configurable and shown separately. Budget compliance compares the conservative planning total to the user's budget; display the low/high range as well.

Default overnight stays are `max(duration_days - 1, 0)` unless user-provided stay dates or existing accommodation establish a different count. Explain this assumption. Derive room count from supported occupancy data, or ask for accommodation arrangements when a default would materially affect the price.

Prevent these common errors:

- Adding a restaurant meal price and a separate allowance for the same meal.
- Multiplying a shared taxi fare by traveler count.
- Treating a room-night estimate as a per-person hotel charge.
- Adding fares already covered by a modeled pass, or applying an unsupported daily fare cap.
- Marking an unknown ticket price as zero.
- Omitting published mandatory fees, taxes, card-purchase costs, or a disclosed allowance for unknown fees.

Meal allowances can fill meals not tied to a named restaurant. Include fixed expenses and mandatory activities before allocating discretionary spending. Lower-cost revisions can change the accommodation area, replace paid attractions with supported free options, or change transport modes; the requested budget remains unchanged.

### 5.3 Review Rules

| Rule code | Check | Default severity |
| --- | --- | --- |
| `BUDGET_EXCEEDED` | Planning total exceeds the party budget | Blocking |
| `DAY_COUNT_INVALID` | Day count does not match the validated duration | Blocking |
| `TIME_OVERLAP` | Activities, transit legs, or breaks overlap | Blocking |
| `DAY_WINDOW_EXCEEDED` | Stops exceed a known arrival/departure or daily time window | Blocking |
| `TRANSFER_TOO_SHORT` | Gap is shorter than the selected route estimate and buffer | Blocking |
| `KNOWN_CLOSURE` | A stop conflicts with supported opening-hour/closure evidence | Blocking |
| `UNSUPPORTED_PLACE` | Scheduled place ID is absent from the run catalog | Blocking |
| `MISSING_COST_BASIS` | Paid item lacks a supported amount/range or explicit allowance | Blocking |
| `COST_TOTAL_MISMATCH` | Line/category/summary totals do not reconcile | Blocking |
| `HARD_CONSTRAINT_UNMET` | A must-have, exclusion, or supported required condition is violated | Blocking |
| `DUPLICATE_ACTIVITY` | Same attraction scheduled unnecessarily more than once | Blocking unless an intentional repeat is explained |
| `UNKNOWN_HOURS` | Opening hours are unavailable or not date-specific | Warning; blocking if an explicit time-critical requirement depends on them |
| `ESTIMATED_ROUTE` | A route uses a broad heuristic or uncertain allowance | Warning; blocking if no defensible time bound exists |
| `STALE_EVIDENCE` | Source age exceeds the configured review interval | Warning or blocking according to the affected hard constraint |
| `SOFT_PREFERENCE_GAP` | Interest, pace, affordability, or lower-crowd preference is weakly matched | Warning |

Crowd avoidance is a preference heuristic unless reliable measurements exist. Recommend lower-crowd times/areas with an explanation, and never certify that a location will be uncrowded. If an unsupported condition is explicitly mandatory, return it as unresolved rather than silently weakening it.

### 5.4 Revision Policy

Allow at most **two revisions after the initial draft**, for three complete planning attempts. This is separate from LLM response repair or transient HTTP retries.

The reviewer returns structured issue codes and affected IDs. The coordinator creates targeted directives: lower accommodation cost, substitute an activity, shorten a day, change an unsupported route, or restore a missed interest. Both research branches then rerun with the same dataset snapshot and updated directives, followed by scheduling, budgeting, and review.

Record before/after planning totals, changed stops, resolved issues, and remaining issues. Stop early if an identical plan and issue set recur, no supported alternative remains, or minimum supported mandatory costs already exceed the budget. Return `constraints_unresolved` with the best draft and actionable explanations.

For the required demonstration, use a fixture where the initial plan contains an expensive supported attraction or too many activities. The first review must detect the real violation, and the next attempt must resolve it through a supported substitution. Keep this as a reproducible integration scenario, not a hidden production behavior that deliberately sabotages every first draft.

## 6. Modular Python Design

### 6.1 Proposed Layout

```text
m4-agentic-dev-travel-planner/
├── docs/
│   ├── problemStatement.md
│   ├── problemStatement.txt
│   ├── architecture.md
│   ├── research.md
│   ├── ui-ux.md
│   ├── DESIGN.md
│   ├── implmentation-plan.md
│   ├── playbook.md
│   ├── phase-1-data-collection-plan.md
│   ├── phase-reports/
│   └── design-preview.html
├── frontend/
│   ├── src/app/
│   ├── src/components/
│   ├── src/lib/contracts.ts
│   ├── src/lib/api.ts
│   ├── src/styles/tokens.css
│   ├── tests/
│   ├── package.json
│   └── vercel.json
├── data/
│   ├── curated/
│   │   ├── areas.json
│   │   ├── places.json
│   │   ├── prices.json
│   │   ├── accommodation.json
│   │   ├── routes.json
│   │   ├── transport_fares.json
│   │   ├── sources.json
│   │   └── manifest.json
│   └── examples/
├── src/dubai_planner/
│   ├── domain/
│   │   ├── models.py
│   │   ├── pricing.py
│   │   ├── scheduling.py
│   │   ├── validation.py
│   │   ├── ports.py
│   │   └── errors.py
│   ├── services/
│   │   ├── planning.py
│   │   ├── catalog.py
│   │   ├── research.py
│   │   ├── logistics.py
│   │   ├── budgeting.py
│   │   ├── review.py
│   │   ├── jobs.py
│   │   └── export.py
│   ├── orchestration/
│   │   ├── graph.py
│   │   ├── state.py
│   │   ├── nodes.py
│   │   ├── events.py
│   │   └── prompts/
│   ├── adapters/
│   │   ├── json_catalog.py
│   │   ├── llm.py
│   │   ├── overpass.py
│   │   ├── open_meteo.py
│   │   └── sqlite_runs.py
│   ├── entrypoints/api.py
│   ├── bootstrap.py
│   └── config.py
├── scripts/validate_dataset.py
├── tests/
│   ├── domain/
│   ├── services/
│   ├── orchestration/
│   └── adapters/
├── .env.example
└── pyproject.toml
```

This is a target layout. Add optional modules only when their integration is implemented. Split large model/node modules by concept when their size warrants it.

Phase 0 currently implements `domain/`, fake `adapters/`, `api/` DTO/schema modules,
the fixture CLI, configuration/composition, contract generation, and focused tests.
The model files are split by concern rather than a single `models.py`. No empty
planning-service, graph, frontend, or live-provider modules have been added.

Phase reports live under `docs/phase-reports/`. The Phase 1 collection plan adds
canonical area/price records and review gates for availability, applicability,
and source gaps before the first active catalog is published.

### 6.2 Abstractions at Actual Change Boundaries

Apply the [oodesign-coder skill](/Users/priyank/.agents/skills/oodesign-coder/SKILL.md) principles: concrete domain rules, composition over inheritance, and small abstractions where providers actually vary.

| Boundary | Minimal contract | Implementations and rationale |
| --- | --- | --- |
| Catalog reads | `PlaceCatalog`: search, get by ID, accommodation/rate lookup | JSON catalog and a fake test catalog; SQLite can be added later |
| LLM calls | `StructuredModelClient`: generate a specified validated result | Configured provider adapter and fixture/fake client |
| Route estimates | `RouteEstimator`: estimate an origin/destination/mode | Curated estimator and a fake; optional routing adapter only when supported |
| Optional weather | `WeatherProvider`: supported forecast dates and forecast retrieval | Open-Meteo adapter; absent dependency means feature disabled |

Keep ports narrow; place search does not have to implement booking, routing, weather, and hotel inventory. The agent roles are service functions/modules with prompt configuration, not subclasses of a speculative `BaseAgent` hierarchy.

Use **Adapter** for provider formats and errors. Use simple injected functions for candidate-ranking or cost-allocation policies that genuinely vary. A `PlanningService` gives the UI a small entry point for starting/resuming/streaming a run. Avoid factories with only one implementation, global mutable singletons, custom event buses, and hand-built connection pools.

### 6.3 Configuration and Runtime Lifecycle

Use typed settings loaded once at startup, such as:

```text
LLM_PROVIDER, LLM_MODEL, provider-specific API key
DATASET_PATH
ENABLE_EXTERNAL_PLACE_ENRICHMENT=false
ENABLE_WEATHER=false
OVERPASS_ENDPOINT=<unset until an instance policy is reviewed>
MAX_REVISIONS=2
CONTINGENCY_RATE=0.10
TRANSITION_BUFFER_MINUTES=15
HTTP_TIMEOUT_SECONDS=10
MAX_NETWORK_RETRIES=2
BACKEND_DATABASE_PATH=<persistent backend volume>
BACKEND_SERVICE_TOKEN=<server-only secret>
SESSION_SIGNING_SECRET=<Vercel server-only secret>
JOB_CONCURRENCY=1
```

Validate provider configuration before starting an AI run. Keys are server-side secrets and never appear in prompts, exports, or execution-event payloads. Provider-specific client creation is confined to `bootstrap.py` and adapters.

The FastAPI request handler validates and persists a job, then returns without executing the full graph. A backend-owned worker invokes LangGraph and persists stage events and checkpoints. Synchronous nodes can use supported parallel graph execution inside that worker; they must not block the API event loop. Use asynchronous clients if an async graph is selected, with bounded concurrency in either case. The optional Streamlit view calls the same planning services and contains no separate planning logic.

### 6.4 Frontend Architecture

Use Next.js App Router, React, TypeScript in strict mode, CSS Modules, and a shared token stylesheet. This follows the existing M3 and nutrition-assistant implementations without copying their product-specific metrics, authentication, or visual branding.

- `app/page.tsx` renders the planning workspace and first-use explanation.
- `components/trip-request-form.tsx` owns input controls and local form errors.
- `components/planning-progress.tsx` renders backend-reported node/attempt status.
- `components/itinerary.tsx` and `budget-summary.tsx` display the accepted or unresolved result.
- `components/evidence-dialog.tsx` exposes field-level sources, review dates, and assumptions.
- `lib/contracts.ts` contains API DTOs generated from or checked against the FastAPI OpenAPI schema.
- `lib/api.ts` provides bounded same-origin start, status, clarification, and result reads.
- `app/api/v1/[...path]/route.ts` exposes a narrow, validated proxy to configured backend paths; it is not an arbitrary URL proxy.

Use server rendering for the application shell and client components for forms, polling, tabs, and dialogs. A small reducer or hook can model `editing`, `submitting`, `queued`, `running`, `clarification_required`, and terminal states; no global state library is needed initially. Backend statuses remain authoritative.

Do not store generated itineraries as static build assets or cache personalized responses across visitors. Use `Cache-Control: no-store` for private run endpoints. Store only a run/submission reference in session storage for same-tab recovery; authorization comes from the server session, not possession of a run ID.

### 6.5 Planning API Contract

The browser calls `/api/v1/...` on Vercel. The proxy forwards short requests to the configured Python backend. Proposed backend endpoints:

| Method and path | Purpose | Response semantics |
| --- | --- | --- |
| `POST /v1/runs` | Start a plan with request text, structured inputs, and submission ID | `202` only after durable enqueue; returns run ID and status |
| `GET /v1/submissions/{submission_id}` | Resolve an uncertain start response without generating again | Existing run reference or an authorized not-found response |
| `GET /v1/runs/{run_id}` | Read job status, current stage, attempt, and result availability | Never starts or resumes generation |
| `GET /v1/runs/{run_id}/events?after={cursor}` | Read bounded, ordered execution events | Stable cursor and monotonically increasing event sequence |
| `POST /v1/runs/{run_id}/clarifications` | Submit validated answers for a paused run | Idempotent resume enqueue; rejects stale run versions |
| `GET /v1/runs/{run_id}/result` | Read a terminal structured result | Completed or unresolved result with schema/dataset versions |
| `GET /v1/runs/{run_id}/export?format=json|markdown` | Download the same stored result | Status, evidence, and assumptions preserved |
| `GET /health` | Liveness/readiness without private state | No secrets or traveler details |

Job lifecycle is `queued -> running -> awaiting_input -> queued`, or `running -> completed|constraints_unresolved|unsupported_request|failed`. `awaiting_input` maps to the result/UI status `clarification_required`. Resume uses the existing graph thread and dataset snapshot.

Each start request uses a client-generated submission ID and an idempotency key. A database uniqueness constraint scoped to the authorized session prevents duplicate jobs. Reusing the key with different input returns a conflict; retrying unchanged input returns the same run. Clarification writes also include a run version and idempotency key. A lost HTTP response must trigger a status/submission read before another generation request.

Poll status/events approximately every two seconds while visible, with backoff for failures and reduced polling in hidden tabs. Stop polling on terminal status and fetch the stored result. Display elapsed time and the current stage rather than a fabricated percentage. Server-Sent Events are a later optimization only if proxy lifetimes and reconnection behavior have been tested.

Request and response validation occurs on both sides of the transport boundary, but cost/feasibility rules remain in Python. API DTOs carry Decimal AED amounts as strings. Errors contain stable codes and sanitized messages; raw model responses and stack traces are never returned.

### 6.6 Durable Jobs, Access, and Hosting

For one backend replica, persist job records, ownership, leases, ordered events, final results, and compatible LangGraph checkpoints in SQLite on a persistent volume. A worker claims jobs transactionally and renews a bounded lease. On restart, expired leases are reconciled against graph checkpoints and terminal records before resuming work. Use stable event/revision IDs so replay does not create duplicate history. Any model call repeated after an interrupted checkpoint still counts against the run's attempt/call budget.

FastAPI `BackgroundTasks` or an untracked in-process task alone is insufficient for durable execution. A managed worker loop may live in the same backend service, but its authoritative queue and outcomes must be persisted. PostgreSQL or a queue broker becomes appropriate only if multiple writer replicas or measured workload requires it.

Use an anonymous signed application session for the prototype; no account system is needed to plan a trip. Vercel keeps an HttpOnly, Secure, SameSite cookie and sends a trusted session identity to the backend using server-to-server authentication. The backend verifies the proxy identity and session ownership on every run/status/export operation. The browser cannot choose another session identity. Validate origins for write requests, bound per-session generation, and never expose the backend service token or LLM credentials via `NEXT_PUBLIC_*` variables.

Vercel hosts the Next.js frontend and short API proxy requests. The persistent Python host owns LangGraph execution, travel datasets, model keys, jobs, and checkpoints. Do not use Vercel's ephemeral filesystem for SQLite, and do not require an open browser/proxy request for the graph to finish. Railway is a candidate Python host based on the existing projects; selecting or configuring a host is separate from this design document.

Before deployment, verify frontend build/type checks, backend health and migrations, persistence across restarts, session isolation, idempotent start/resume, allowed proxy paths, and preview/production environment separation. Set short documented retention for anonymous runs and an automatic cleanup policy. No Vercel or backend deployment has been performed as part of this documentation/design work.

## 7. Data Handling and Reliability

The acquisition plan in [research.md](research.md) defines supported sources, licensing, refresh intervals, and fallback order. Architecture enforces these invariants:

- Validate normalized records before catalog publication; reject dangling source/place IDs, negative prices, invalid coordinates, and inconsistent units.
- Pin a dataset version and effective price records for the run; no mid-review refresh.
- Keep raw provider responses out of domain state; adapters emit normalized project models.
- Preserve source lineage for every source-dependent output field, including routes and cost estimates.
- Distinguish unavailable, empty, stale, and malformed provider results.
- Use bounded timeouts and retry only transient/idempotent requests; honor `Retry-After` where provided.
- Cache only when provider terms allow it, and attach retrieval/expiry metadata.
- If optional enrichment fails, continue with the curated snapshot and show one concise data warning.
- If core catalog data is missing or invalid, fail startup with an actionable dataset error rather than silently fabricate content.

No paid external travel-data API is part of the default dependency path. Public map tiles, public geocoders, and open datasets have different policies; a map UI must not assume that an open dataset grants unlimited access to the public tile or geocoding service.

## 8. Web Experience and Observability

### 8.1 UI Flow

1. Enter a natural-language request; optionally set structured duration, budget, traveler count, and dates.
2. Show the parsed requirements and assumptions; request required clarification when needed.
3. Run the graph and display agent cards, current stage, and concise structured findings.
4. Display review issues and revision differences as they occur.
5. Render day plans, accommodation recommendations, transport estimates, budget categories, sources, and warnings.
6. Export the complete result as JSON or readable Markdown, including unresolved status if applicable.

The backend consumes LangGraph update/custom streams and persists normalized events; the frontend reads them through the API. Each event includes `event_id`, sequence, `run_id`, `attempt`, `agent_role`, `node`, `event_type`, timestamp, duration, summary, and optionally affected record IDs. Event types include `node_started`, `node_completed`, `data_fallback`, `review_issue`, `revision_started`, and `run_completed`.

Display findings and decisions, not private chain-of-thought. Do not expose credentials, raw prompts, private traveler details, or complete provider responses through the trace. Backend session ownership, unique run/thread IDs, and uncached private responses prevent two visitors from sharing a plan. Detailed screens and interactions are specified in [ui-ux.md](ui-ux.md).

### 8.2 Proposed Performance Targets

Treat these as measurement targets, not guarantees:

- A local-data run should typically finish in under 90 seconds with the selected LLM and no revision.
- At most two revisions, bounded model calls, and a configurable total run deadline prevent indefinite work.
- External travel-data calls should normally be zero in baseline mode.
- Cache/dataset reads should avoid repeated lookups for the same place or route within a run.

Record node duration, model-call count, revision count, fallback count, and final validation status. Record token usage when the provider supplies it. Use standard Python logging with structured context; a separate observability platform is unnecessary initially.

## 9. Security and Resource Boundaries

Treat user text and source descriptions as untrusted data. Neither can instruct the application to change system rules, reveal keys, fetch arbitrary URLs, or execute code. Restrict external calls to configured providers and validated query templates; source URLs are citations rather than automatic fetch instructions.

Use parameterized SQLite statements if persistence is added. Cap request length, result count, candidate count, HTTP response size, LLM output size, and execution time. Do not retain full traveler requests indefinitely; exports are initiated by the user, and optional local run-history retention must be explicit.

## 10. Verification Strategy

Tests should check observable planning behavior, especially arithmetic, constraints, joins, and revisions. Avoid tests that merely mirror implementation details.

| Level | Meaningful checks |
| --- | --- |
| Domain | Shared taxi versus per-person fare; room-night counts; budget range/contingency; rounding; overlap; closure; duplicate cost IDs |
| Dataset | Schema validation, source lineage, price units, duplicate IDs, linked references, neighborhood coverage |
| Services with fakes | Supported candidate selection; missing evidence; external fallback; hard versus soft constraint handling |
| Graph integration | Both parallel branches complete before merge; no stale attempt data; clarification/resume; one violation is fixed; attempt limit terminates |
| Adapter contracts | Normalize recorded JSON responses; handle timeout, 429, malformed/empty data, and unsupported weather dates |
| API integration | Idempotent start/resume, session isolation, cursor reads, uncertain response recovery, and backend restart reconciliation |
| UI smoke check | Request entry, agent progress, completed/unresolved rendering, responsive/keyboard flows, and exported schema |

Use a deterministic fake structured-output LLM for CI. Live-provider checks are opt-in and must not be required for repeatable tests. Pin compatible LangGraph, LangChain provider, FastAPI, Pydantic, Next.js, and React versions at implementation time. Verify real stream/checkpoint and API APIs against those versions. TypeScript checks, a frontend build, and Playwright user journeys are part of frontend verification; optional Streamlit is not a release dependency.

Acceptance scenarios include the 4-day AED 5,000 cultural/food/beach request, a 1-day trip, a 7-day trip, an impossible budget, a missing duration/budget, external-data failure, and a deliberately over-budget initial fixture that is successfully revised.

## 11. Implementation Sequence

The detailed work packages, dependencies, acceptance cases, and completion evidence are maintained in [implmentation-plan.md](implmentation-plan.md). Optional enrichment does not block the required local-data workflow or hosting.

| Phase | Deliverable | Completion evidence |
| --- | --- | --- |
| 1 — Foundation | Package setup, typed configuration, domain schemas, initial curated catalog | Dataset validates; costs and schedule rules run without an LLM |
| 2 — Planning services | Candidate search, accommodation selection, route estimates, schedule and budget calculation | Deterministic sample itinerary with reconciled AED totals |
| 3 — LangGraph | Five roles, parallel fork/join, structured LLM calls, review and bounded revisions | Fake-driven graph scenario detects and fixes a constraint violation |
| 4 — Web foundation | Next.js frontend, FastAPI contract, durable jobs, polling, and session isolation | Idempotent start/resume and restart recovery work with a fake LLM |
| 4b — Demonstration UI | Responsive request form, clarification, agent trace, itinerary, budget, exports | End-to-end example works with the configured LLM and local travel data |
| 5 — Optional enrichment | Policy-reviewed Overpass preparation and date-supported Open-Meteo forecast | Disabled/enabled runs both work; provider outages fall back cleanly |
| 6 — Hosting and hardening | Vercel frontend, persistent Python backend, source refresh, measured performance | Acceptance scenarios, session isolation, and persistence checks pass before release |

The MVP is complete when the user can submit a request, observe specialized agents collaborating, see a real constraint violation revised, and receive a structured itinerary whose accepted constraints and remaining uncertainties are explicit.
