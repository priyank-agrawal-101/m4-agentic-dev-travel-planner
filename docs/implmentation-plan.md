# Dubai AI Travel Planner — Implementation Plan

**Status:** Phases 0–5 implemented and verified locally; Phase 6 acceptance and deployment preparation implemented, with hosting blocked by Railway billing.  
**Updated:** 20 December 2026.  
**Requirements:** [problemStatement.md](problemStatement.md).  
**Technical design:** [architecture.md](architecture.md).  
**Data strategy:** [research.md](research.md).  
**Phase 1 collection:** [phase-1-data-collection-plan.md](phase-1-data-collection-plan.md).  
**Latest real-provider validation:** [Live UI/API checks and recovery](phase-reports/live-api-verification.md).
**Future feature requests:** [Currency, current events, weather and maps](feature-requests.md).
**Frontend:** [ui-ux.md](ui-ux.md), [DESIGN.md](DESIGN.md), and [design-preview.html](design-preview.html).
**Runtime walkthrough and sequence diagrams:** [playbook.md](playbook.md).

## 1. Goal and Existing Work

Deliver a working Dubai travel planner that accepts natural-language requirements, coordinates five specialized roles in LangGraph, builds a practical itinerary with AED costs, detects and revises constraint violations, and exposes the workflow through a responsive Next.js frontend on Vercel. A separate Python/FastAPI service owns planning, data, jobs, and checkpoints.

The requirements, architecture, data research, and UI design exist. The local HTML preview demonstrates a **full-width horizontal Your trip brief above the itinerary**, day selection, sample budget states, evidence dialogs, and sample export. Its prices, schedules, and revisions are illustrative. It is not a Next.js application, a real agent run, a curated dataset, or a deployment.

Preserve that visual direction and replace sample behavior with backend-backed behavior during implementation. Do not rebuild the design process or copy the other projects' product-specific business logic.

Phase 0 now supplies the installed package, typed settings, domain/DTO models, fake providers, generated API contract, setup instructions, and focused tests. [Phase 0 verification](phase-reports/phase-0-verification.md) records the evidence. Phase 2 now supplies complete planning services and exports. Phase 3 supplies the agent workflow and bounded live adapters. Phase 4 supplies the durable authorized HTTP runtime. Phase 5 supplies the connected Next.js interface and trusted session proxy.

The implemented baseline is schema `1.1.0` and dataset `dubai-seed-2026-12-19.1`.
The suite reached 187 Python tests at Phase 4 close and 189 Python tests plus
18 browser tests at Phase 5 close. Earlier phase test counts below are
historical completion evidence, not the current suite total. Phase 4 was verified
with fake providers and a real localhost fixture server; the separate Phase 3
live result is identified explicitly. Hosted acceptance remains open; local frontend acceptance is recorded in Phase 5.

## 2. Scope and Implementation Principles

### Required for the MVP

- Dubai only, 1–7 days, a positive total party budget in AED, with flights excluded by default.
- Five roles: orchestrator, destination research, logistics, budget, and review.
- LangGraph shared state, parallel destination/initial-logistics research, an explicit join, conditional routing, and bounded revisions.
- Source-backed local data, explicit estimates, category costs, transportation ranges, accommodation areas, and final validation.
- Natural-language parsing and clarification when essential constraints are missing or conflicting.
- Next.js/React/TypeScript frontend, FastAPI endpoints, durable backend jobs, progress reads, and session-owned results.
- A visible real revision example, source/assumption inspection, JSON/Markdown export, and browser-refresh recovery.
- Vercel frontend and a persistent Python backend for the hosted demonstration.

### Keep Outside the Critical Path

CrewAI and paid Google Maps APIs are excluded. Streamlit, weather, Overpass enrichment, maps, larger portal imports, and additional routing engines are optional. Booking, purchases, guaranteed live prices, account dashboards, public trip galleries, and full transit optimization are outside scope.

### Work Efficiently

1. Implement the smallest complete path from requirements to a checked itinerary before expanding data coverage or integrations.
2. Agree on Pydantic models and API shapes early; reuse them instead of maintaining competing itinerary formats.
3. Use a small reviewed catalog and fake model responses while building; do not depend on live providers for ordinary tests.
4. Keep arithmetic, scheduling checks, and final acceptance deterministic. A specialized agent role does not require an LLM call for every operation.
5. Introduce narrow ports for catalog, model, and route providers that need real implementations and test doubles. Keep stable domain rules concrete.
6. Build frontend components against the same DTOs the API returns, with visibly labeled fixture mode until connected.
7. Keep one backend replica, SQLite, and one bounded worker initially. Add a queue broker or multiple services only for a demonstrated need.
8. Close each phase with its completion evidence. Repeat checks when changes or failures justify it; avoid repeatedly running live models or unaffected suites.

## 3. Delivery Order and Dependencies

```mermaid
flowchart LR
    P0["P0: Foundation and contracts"] --> P1["P1: Catalog and domain rules"]
    P1 --> P2["P2: Complete planning services"]
    P2 --> P3["P3: LangGraph and bounded revisions"]
    P3 --> P4["P4: FastAPI and durable jobs"]
    P4 --> P5["P5: Connected Next.js frontend"]
    P5 --> P6["P6: Acceptance, hosting, and handoff"]
    P6 -. Optional follow-up .-> P7["P7: External enrichment"]
```

Frontend shell/components can be developed against agreed fixtures after P0 while backend work proceeds. Connect live start/status/resume flows only after P4 is reliable, using the agreed DTOs and durable backend contract.

| Phase | Priority | Architecture mapping | Status | Completion milestone |
| --- | --- | --- | --- | --- |
| P0 — Foundation | Required | Phase 1 | Complete locally | Reproducible package setup and validated contracts |
| P1 — Data and rules | Required | Phase 1 | Complete locally with explicit estimates | A reviewed seed catalog and deterministic checks |
| P2 — Planning services | Required | Phase 2 | Complete locally | One complete structured itinerary without graph orchestration |
| P3 — Agent graph | Required | Phase 3 | Complete locally | Fake-driven graph detects and fixes a real rule violation |
| P4 — API and jobs | Required | Phase 4 | Complete locally | Durable, authorized, idempotent start/resume/read behavior |
| P5 — Web application | Required | Phase 4b | Complete locally | Responsive frontend connected to the backend |
| P6 — Release demonstration | Required | Phase 6 | Local acceptance complete; hosting blocked | Acceptance evidence and verified hosted workflow |
| P7 — Enrichment | Optional | Phase 5 | Deferred | Optional providers improve results without breaking baseline mode |

Optional architecture Phase 5 does not block hosting or MVP completion. The labels above expand the architecture's broad phases into executable work packages.

## 4. P0 — Foundation and Contracts

**Objective:** establish one working Python package and stable boundaries before implementing planning behavior.

### Tasks

- [x] **P0-01:** Create `pyproject.toml`, `src/dubai_planner/`, and tests; select compatible Python, LangGraph, FastAPI, and Pydantic versions and lock dependencies. Verify the existing environment before adding tooling.
- [x] **P0-02:** Add typed configuration and `.env.example`. Default external enrichment to off; load provider settings only at the composition root.
- [x] **P0-03:** Define `TravelRequirements`, place/accommodation/route models, evidence/source models, `CostLine`, `DayPlan`, `BudgetSummary`, `ReviewReport`, `RevisionRecord`, and `PlanningResult`.
- [x] **P0-04:** Define statuses, typed errors, currency serialization, `Asia/Dubai` time handling, and schema/dataset versions. Keep job status separate from terminal planning-result status.
- [x] **P0-05:** Introduce only necessary catalog/model/route ports and fake implementations. Define the expected structured model-response contract.
- [x] **P0-06:** Define request/result/event DTOs for the [architecture API contract](architecture.md#65-planning-api-contract). Decide how TypeScript DTOs are generated from or checked against OpenAPI.
- [x] **P0-07:** Write concise setup/run instructions in `README.md`, with clear distinction between fixture and live-provider modes.

### Completion Evidence

The package installs and imports; representative requirements/results validate; Decimal AED values serialize without precision loss; malformed inputs return explicit errors; a fake model adapter can be injected. No live provider call is required.

**Verified:** Python 3.13.16 environment; 41 passing tests; Ruff formatting/lint, strict mypy, dependency checks, schema drift checks, and sdist/wheel build passed. See [phase-0-verification.md](phase-reports/phase-0-verification.md).

**Do not add yet:** empty integration adapters, base-agent inheritance, booking interfaces, database tables for speculative features, or frontend dependencies without a used component.

## 5. P1 — Reviewed Catalog and Deterministic Rules

**Objective:** make reliable data and arithmetic available before asking an LLM to plan around them.

Use [phase-1-data-collection-plan.md](phase-1-data-collection-plan.md) to execute
source review before publication. Expanded source observations and unresolved
fields are recorded in [research section 15](research.md#15-phase-1-focused-source-research).
P1-01 through P1-08 are implemented and verified locally. See [Phase 1 verification](phase-reports/phase-1-verification.md) for source dates, counts, checks and provisional-data limitations.

### Tasks

- [x] **P1-01:** Create `data/curated/areas.json`, `places.json`, `prices.json`, `accommodation.json`, `routes.json`, `transport_fares.json`, `sources.json`, and `manifest.json`. Reuse P0 domain models and add minimal ingestion/reference/applicability schemas where required.
- [x] **P1-02:** Publish 10 active attractions/experiences, one named Al Fanar Al Barsha restaurant branch, six meal allowances and four accommodation options. The catalog covers six geographic areas and 28 directional routes, including culture, food, beaches and supported lower-cost alternatives. Meal allowances are estimates, not six distinct restaurants.
- [x] **P1-03:** Review applicable primary sources and operator menus/property pages from [research.md](research.md). Preserve dates, branch/room/product scope, closure notices, and price/fee applicability. Distinguish facts from estimates; do not bypass blocks or invent missing prices.
- [x] **P1-04:** Add validation for unique area/place/price/source IDs, linked references, coordinates, units/ranges, lineage, availability/date exceptions, and coverage. Suspended/discovery-only records cannot silently enter the active catalog.
- [x] **P1-05:** Implement the concrete JSON catalog and immutable run snapshots. Reuse lookups rather than repeatedly loading files within a run.
- [x] **P1-06:** Implement AED cost lines, room-night quantities, per-person/shared costs, category totals, fee handling, and configurable contingency. Use the conservative high estimate plus contingency for compliance.
- [x] **P1-07:** Implement schedule checks: day count/window, overlap, route-duration buffers, known closures, unsupported places, duplicates, and hard-constraint coverage.
- [x] **P1-08:** Add meaningful tests for wrong cost units, shared taxi fares, one-day/night assumptions, missing prices, duplicate cost IDs, timing conflicts, and evidence gaps.

### Completion Evidence

The seed catalog passes schema/reference validation. Pure rules detect over-budget and infeasible schedules and reconcile category totals. Unknown price is not treated as free. Every active scheduled candidate has usable evidence or an explicit supported estimate.

**Verified at Phase 1 close:** 105 tests passed, the catalog validated, and the fixed four-day/two-adult draft passed with an AED 4,604.60 conservative total. The published seed contains 6 areas, 13 place records (11 active including the restaurant, 2 excluded), 44 prices, 4 accommodation options, 28 routes, 6 fare products and 19 sources. Museum of the Future is suspended and Dubai Frame is discovery-only; neither can enter active planning. Hotel/fee bands, many opening windows and manual routes remain explicit estimates. See [phase-1-verification.md](phase-reports/phase-1-verification.md).

The research catalog counts are growth targets. Add records when the 1–7-day acceptance cases need better supported choices; do not delay the first complete path for a city-wide dataset.

## 6. P2 — Complete Planning Services

**Objective:** produce a structured, checked itinerary through ordinary service calls before adding graph control flow.

### Tasks

- [x] **P2-01:** Implement requirement normalization for validated inputs: party budget, duration, interests, transport preferences, hard constraints, and visible assumptions.
- [x] **P2-02:** Implement catalog filtering/ranking and alternative selection. Candidate IDs must resolve to the pinned catalog.
- [x] **P2-03:** Implement accommodation-area selection, occupancy/night assumptions, and supported route estimates with honest uncertainty labels.
- [x] **P2-04:** Implement geographical grouping and day construction, including meals, rest, travel legs, arrival/departure constraints when known, and reasonable pace limits.
- [x] **P2-05:** Calculate cost lines and budget from the actual schedule; avoid duplicate meal allowances, per-person multiplication of shared costs, and unsupported fare caps.
- [x] **P2-06:** Run deterministic review and return structured issues with affected IDs and suggested changes.
- [x] **P2-07:** Assemble `PlanningResult` and export JSON/Markdown from the same object. Never run another model call just to format an export.
- [x] **P2-08:** Exercise the 4-day case, a 1-day case, and an impossible budget with injected fakes or explicit structured inputs.

### Completion Evidence

A sample service invocation produces a complete day-by-day result with accommodation, route ranges, reconciled AED totals, source references, assumptions, and review issues/status. It handles unavailable required evidence without fabricating success.

**Verified at Phase 2 close:** 135 tests passed. The four-day service result checks at AED 3,775.75 for one adult with three hotel nights; the one-day result has zero hotel nights; an impossible budget returns an unresolved draft. A seven-day/AED 15,000 structured-input case completed at AED 6,862.35 without repeated attractions. JSON/Markdown exports and the structured CLI are implemented. See [phase-2-verification.md](phase-reports/phase-2-verification.md).

Deterministic hard constraints support place inclusion/exclusion, culture, beach
time, local food, no taxis and walking only. Other hard constraints remain explicit
unresolved issues. Meal/vendor locations, accommodation rates/fees and last-mile
routes retain their estimate labels; unknown prices are never treated as free.

This milestone validates domain behavior; it does not yet prove natural-language interpretation or multi-agent orchestration.

## 7. P3 — LangGraph Agents and Revision Loop

**Objective:** wrap the planning services in meaningful specialized roles with observable shared-state coordination.

### Tasks

- [x] **P3-01:** Define typed graph state and ownership as specified in [architecture.md](architecture.md#43-shared-state-and-ownership). Parallel branches write separate fields; shared event/history channels use idempotent reducers.
- [x] **P3-02:** Implement orchestrator parsing through structured LLM output. Reconcile explicit form fields with inferred values; require clarification for missing budget/duration or conflicting explicit requirements.
- [x] **P3-03:** Implement destination research and initial logistics as parallel nodes. Use bounded catalog subsets, permitted IDs, and the same dataset snapshot.
- [x] **P3-04:** Add an explicit wait-for-both join, then scheduling, budgeting, review, and terminal assembly. Verify attempt IDs to prevent mixing earlier and current findings.
- [x] **P3-05:** Add structured revision directives from review issues. Allow two revisions after the initial draft, re-enter the complete fork/join path, and recalculate schedule and budget each time.
- [x] **P3-06:** Stop on repeated unchanged drafts/issues, exhausted supported alternatives, or the attempt limit. Return `constraints_unresolved` rather than relaxing the user's budget or hard constraints.
- [x] **P3-07:** Add clarification interrupts and same-thread resume with an in-memory local checkpointer initially; keep interrupted nodes replay-safe.
- [x] **P3-08:** Emit concise node/attempt events and revision records; include contribution summaries and changed costs/stops, not private chain-of-thought.
- [x] **P3-09:** Build a deterministic graph scenario with an initially over-budget supported plan that becomes compliant after a supported substitution. This is a test scenario, not a rule that deliberately worsens every initial production draft.
- [x] **P3-10:** Add one configured LLM provider behind the adapter, then run a bounded live check using the reviewed local catalog. Additional providers remain configuration/adapter extensions only when needed.

### Completion Evidence

Fake-driven tests prove that both parallel branches finish before merging, state from an earlier attempt is not reused, clarification resumes correctly, a genuine violation is detected and fixed, and impossible constraints terminate. A bounded live run demonstrates actual natural-language interpretation and supported recommendations.

**Verified at Phase 3 close:** 172 tests passed, including a genuine supported budget substitution from an over-budget draft to AED 3,152.05 within an AED 3,400 budget after one revision, replay-safe clarification, an explicit parallel join and independent model roles. Undersized model shortlists now gain supported day/local-food coverage without widening explicit candidate restrictions or exclusions. The corrected live Groq/OpenRouter-reviewer run completed four days at AED 3,418.25 with no blocking issues, four model calls and no revision. The optional OpenRouter Ultra reasoning provider remained unavailable and used an explicit fallback. See [Phase 3 verification](phase-reports/phase-3-verification.md).

Runs share a 12-call budget, a 90-second active deadline and at most two revisions.
Main, optional destination-reasoning and optional qualitative-review clients are
independent. The CLI/library defaults use in-memory checkpoints; Phase 4 adds
durability through the backend. Provider availability does not turn a failed
deterministic check into success.

Five roles may occupy more than five nodes. Scheduling and budget calculation can call deterministic services directly. Optional qualitative review can add value, but cannot override a failed rule check.

## 8. P4 — FastAPI and Durable Backend Jobs

**Objective:** make planning independent of browser connections and safe to start/resume repeatedly.

**Status:** P4-01 through P4-08 are implemented and verified locally. The FastAPI
contract is backed by SQLite ownership/submissions/runs, a leased managed worker,
durable graph checkpoints and recovery tests. See [Phase 4 verification](phase-reports/phase-4-verification.md).
Phase 5 now connects the Next.js frontend and trusted session proxy; hosted verification remains Phase 6 work.

### Tasks

- [x] **P4-01:** Implement the specified start, submission lookup, run status, cursor-based events, clarification, result, export, and health endpoints.
- [x] **P4-02:** Persist session ownership, submission/idempotency keys, request hashes, run versions, job status, ordered events, results, and compatible LangGraph checkpoints in SQLite.
- [x] **P4-03:** Return `202` only after durable enqueue. Same-session retries preserve the submission UUID/idempotency-key pair and unchanged input to resolve to the same run; conflicting input or key/submission reuse returns `409`.
- [x] **P4-04:** Add one managed worker with transactional claims, bounded concurrency, leases, and restart reconciliation. An untracked task or `BackgroundTasks` alone is not the durable-job implementation.
- [x] **P4-05:** Make event/revision writes replay-safe and terminal results authoritative. Repeated calls after interruption still count toward the model budget.
- [x] **P4-06:** Implement the trusted frontend-proxy identity and anonymous session ownership contract. Check authorization on status, events, resume, result, and export; possessing a run ID is insufficient.
- [x] **P4-07:** Add bounded responses, sanitized error codes, no-store private reads, provider timeouts, and input/call limits. Configure retention and cleanup for anonymous records.
- [x] **P4-08:** Verify start-response loss, duplicate resume, stale clarification version, cursor recovery, cross-session denial, backend restart, and lease recovery with a fake model.

### Completion Evidence

The API starts one durable job per submission, exposes ordered progress, resumes the correct paused graph, and survives browser disconnection/reload. Restart tests confirm checkpoint/job reconciliation without duplicate revision history or false completion. Sessions cannot read or alter each other's plans.

**Verified:** 187 tests pass, including HTTP ownership/idempotency, cursor recovery,
interrupted model-call accounting, stale leases, durable clarification and terminal
checkpoint recovery without duplicated revisions. The standalone Phase 4 fixture
check passes, and a real localhost server completed a four-day request at AED 3,775.75.

The implemented runtime uses SQLite schema version 1, synchronous LangGraph
checkpoints, persisted catalog bundles and one managed worker with 20-second
renewable leases. Proxy identity requires the backend service token plus an HMAC
signature over the session UUID/timestamp; writes require an allowed origin.
Private reads are uncached. Defaults allow two active jobs and 20 new runs per
session per rolling day, retain anonymous runs for 24 hours, cap request bodies at
64 KiB and cap results/responses at 2 MiB. Fixture mode requires structured
essentials or clarification and is visibly identified; live mode is explicit.
See [the implemented API contract](api-contract.md) for exact frontend requirements.

Public deployment is not complete until these behaviors also work on persistent hosted storage.

## 9. P5 — Connected Next.js Frontend

**Objective:** implement the approved design as a real responsive application using backend-owned outcomes.

**Status:** P5-01 through P5-09 are implemented and verified locally. See
[Phase 5 verification](phase-reports/phase-5-verification.md) and
[frontend run instructions](../frontend/README.md). Phase 6 is next.

### Tasks

- [x] **P5-01:** Scaffold `frontend/` with compatible Next.js, React, TypeScript, CSS Modules, shared tokens, and build/type-check scripts. Pin actual compatible versions rather than copying another project's manifest blindly.
- [x] **P5-02:** Implement the full-width horizontal **Your trip brief** section, wide natural-language field, optional structured constraints, interest controls, clear action, and stacked visible mobile inputs.
- [x] **P5-03:** Implement day plans, transportation, budget/stay summary, source dialogs, review/revision comparison, and About. Reuse the preview's visual direction, not its fixed sample calculation as production logic.
- [x] **P5-04:** Add a narrow same-origin Vercel proxy, server-only session/service configuration, validated paths, and DTO compatibility with OpenAPI.
- [x] **P5-05:** Connect idempotent start, status/event polling, clarification submission, final result reads, and stored exports. Show actual stages and elapsed time rather than fabricated percentages.
- [x] **P5-06:** Implement `editing`, `submitting`, `queued`, `running`, clarification, completed, unresolved, unsupported, and failed UI states. Preserve drafts and previously visible results on read failures.
- [x] **P5-07:** Store only same-tab run/submission references for recovery. Resolve uncertain starts before retry; refreshing or changing day tabs must not trigger generation.
- [x] **P5-08:** Verify keyboard forms/tabs/dialogs, focus return, error announcements, reduced motion, long names, missing evidence, and 390/768/1280/1440px layouts.
- [x] **P5-09:** Use the fake backend for repeatable browser checks, then run one integrated local AI request against the configured backend and curated catalog.

### Completion Evidence

The Next.js app builds and type-checks. A user can submit a request, clarify it, observe real stage/attempt events, inspect a reviewed or unresolved result, see revisions, export it, and recover after refresh. Fixture mode is visibly labeled; normal mode uses stored backend outputs.

**Verified:** production build, TypeScript, ESLint and generated-contract checks pass;
18 Chrome browser tests cover the connected flows, recovery, sessions, keyboard
behavior and all four viewport widths. The Python suite passes 189 tests after
preference-order and enum-checkpoint integration fixes. One integrated browser-to-AI
request completed four days at AED 3,244.45 within AED 5,000, with no blocking issues,
four model calls, no revisions and no browser errors. Fallbacks remain explicit.

The horizontal input remains a primary feature of the product. It must not return to a narrow left sidebar during component implementation.

## 10. P6 — Acceptance, Hosting, and Handoff

**Objective:** validate the complete product and demonstrate the same behavior on hosted infrastructure.

**Status:** Local AC-01 through AC-15 acceptance passed, with 201 Python tests and
19 browser tests after the meal-window and [PDF export](phase-reports/pdf-export-verification.md)
follow-ups. Bounded live checks and measured provider failures/retries are
recorded in [Phase 6 verification](phase-reports/phase-6-verification.md). The current
catalog supports the matrix without expansion. Backend runtime/storage configuration
and the Vercel project are prepared; actual hosted verification remains open. Railway
rejected project creation because the account trial expired. Follow the
[final Railway and Vercel deployment plan](deployment-plan.md) for setup, hosted
acceptance and promotion, and [operations](deployment.md) for backup and rollback.

### Tasks

- [x] **P6-01:** Expand the reviewed catalog only where necessary for the full 1–7-day acceptance cases and meaningful preference/budget alternatives.
- [x] **P6-02:** Run the acceptance matrix below with deterministic providers, followed by bounded live evaluation of representative requests.
- [x] **P6-03:** Measure node latency, model-call count, revisions, fallback count, and final status. Tune bottlenecks or prompts against observed failures, not speculative performance concerns.
- [x] **P6-04:** Add backend runtime/deployment configuration, migrations, readiness, persistent storage, cleanup, and recovery documentation. The final plan targets Railway; actual hosted build, volume and recovery verification remain pending.
- [ ] **P6-05:** **Partially configured:** the Vercel project, frontend root/Node/build settings and separate sensitive Production/Preview secrets exist; backend URLs and exact origins await hosting. Configure Vercel's frontend project/root, short proxy requests, server-only secrets, and preview/production separation. The frontend must not initialize SQLite, load LLM keys, or run the Python graph.
- [ ] **P6-06:** Verify hosted start/status/resume/export, session isolation, persistent backend restart, and optional-data-disabled operation before promoting a release.
- [x] **P6-07:** Record supported flows, known limitations, measured checks, run/setup commands, and demo instructions in the README and a concise verification report.

### Completion Evidence

There is a working frontend URL and persistent backend with a verified end-to-end request, real review/revision behavior, and honest estimates. Local build checks, live-model evaluation, browser checks, and hosted persistence are recorded separately. A deployment configuration file alone is not evidence of deployment.

The MVP demonstration can be replayed without depending on paid Google Maps APIs, unverified tourism APIs, or a browser request staying open.

## 11. P7 — Optional External Enrichment

The user-requested backlog is recorded in [feature-requests.md](feature-requests.md):
USD/INR currency switching (fixed rates or a live provider), internet search for
current events, weather/temperature and map visualization. These remain deferred
features; the entries below do not indicate their implementation.


Implement this after the required path works, or only where an acceptance case demonstrates a need.

- [ ] **P7-01:** Add Open-Meteo only for known dates within returned forecast coverage, with permitted usage, attribution, cache metadata, and graceful failure.
- [ ] **P7-02:** Add policy-compatible, preparation-time Overpass queries only after checking the chosen operator's current terms. Publish reviewed records into the catalog rather than querying for every itinerary.
- [ ] **P7-03:** Add portal imports or Wikidata identity enrichment only for a verified useful dataset/service and its reuse terms.
- [ ] **P7-04:** Consider maps or an additional route estimator only if their value justifies separate provider/data/hosting requirements.

### Completion Evidence

Each implemented adapter normalizes validated data, preserves provenance, obeys its limits, and passes recorded-response/error checks. Enabled and disabled runs both work; provider failures fall back visibly to the local catalog. Public Nominatim is not automatically integrated.

## 12. Acceptance Matrix

| ID | Scenario | Required evidence |
| --- | --- | --- |
| AC-01 | Four days, AED 5,000, culture/local food/beaches, affordable stay | Supported day plans, timings, accommodation area, transport, reconciled category costs, and preference coverage |
| AC-02 | One-day trip | Correct duration; default zero hotel nights unless user details establish otherwise; practical schedule |
| AC-03 | Seven-day trip | Seven coherent days, no unnecessary duplicate attractions, supported alternatives, clear estimates |
| AC-04 | Missing budget or duration | Specific clarification; no invented essential values; same-thread resume |
| AC-05 | Conflicting explicit form/text requirements | Conflict identified and resolved before acceptance |
| AC-06 | Over-budget initial test draft | Reviewer detects `BUDGET_EXCEEDED`; supported change is recorded; recalculated plan passes |
| AC-07 | Impossible budget or unsupported hard constraint | Bounded termination; unresolved status and explanation; no silent constraint relaxation |
| AC-08 | Overlap, insufficient transfer time, or known closure | Affected stops identified and revised or reported unresolved |
| AC-09 | Missing price/hours/source or unsupported place ID | Unknown costs never become free; unsupported places fail; evidence uncertainty is displayed appropriately |
| AC-10 | Optional data service disabled/unavailable | Local-data workflow still works; any fallback is explicit; no paid Google dependency |
| AC-11 | Duplicate start/resume or lost start response | Same submission resolves to one job; stale writes rejected; status reads never generate |
| AC-12 | Browser reload or backend restart | Existing authorized run restored or reconciled; no false completion or duplicated history |
| AC-13 | Another visitor's run ID | Status, result, export, and resume denied without exposing private information |
| AC-14 | Mobile/keyboard use and exports | Prominent stacked input; operable tabs/dialogs; no page overflow; exported status/evidence preserved |
| AC-15 | Other destination or invalid duration | Supported-scope response or field error; no silently substituted destination/trip length |

Use realistic reviewed data for the integrated demo and controlled fixtures for reliable adverse scenarios. Compare observable behavior, not exact LLM wording.

## 13. Model, Data, and Runtime Efficiency

### Model Calls

Use the model primarily for requirement parsing and grounded candidate reasoning. Catalog reads, merging known fields, arithmetic, schedule checks, export formatting, and issue-code routing should normally require no model call. Add a logistics reasoning or qualitative-review call only where it measurably improves results.

Start with an ordinary-run target of roughly 2–4 structured model calls and a proposed hard cap of **12 total calls per run**, including repairs/retries and all revisions. This is an initial engineering limit to validate, not an observed measurement. Parse accepted requirements once per unchanged input; do not reparse them on every revision. A malformed response gets at most one repair, still counted toward the run cap.

Keep `MAX_REVISIONS=2` independent of provider retries. Bound node/model timeouts and a total run deadline. If a limit is exhausted, preserve the best available draft and expose the actual unresolved/technical outcome rather than claim validation.

### Data and Context

Pin the catalog once per run, reuse price/route lookups, and supply relevant candidate subsets instead of full catalogs/raw pages. Preserve IDs and evidence references through each attempt. Do not cache private requests/results across visitors. Avoid unnecessary external refreshes during demonstrations.

### Execution and UI

Parallelize only independent destination/initial-logistics work. Scheduling waits for their join; budget and review remain dependency-ordered. Keep one durable worker initially with bounded per-run parallel work.

Poll approximately every two seconds while the page is visible, back off failures, and stop at terminal outcomes. Status/day/source interactions are reads or local UI state; they must not generate another plan. Use measured performance against the architecture's under-90-second ordinary-run target rather than promising it before evaluation.

## 14. Verification Commands and Evidence

Python tests, Ruff/mypy, package builds, and API-contract checks are available for Phase 0. Dataset validation and the fixed Phase 1 check now run offline. Frontend and bounded live-evaluation checks are now implemented; actual hosted checks remain open.

| Area | Target checks |
| --- | --- |
| Dataset | `python scripts/validate_dataset.py` |
| Python behavior | `python -m pytest` with fakes; targeted domain, graph, and API cases during their phases |
| Python quality | `ruff check src tests` and configured type checking, such as `mypy src` |
| Frontend types | `npm --prefix frontend run typecheck` |
| Frontend build | `npm --prefix frontend run build` |
| Browser flows | `npm --prefix frontend run test` against an owned fake backend |
| Acceptance matrix | `.venv/bin/python scripts/check_phase6.py --browser` |
| Live evaluation | `.venv/bin/python scripts/check_phase6.py --live --main-provider-roles`; preserve provider failures and isolate retries with `--case` |
| Hosted checks | Health, authorized jobs, persistence/recovery, and frontend/proxy workflows on the actual deployment |

Record what changed, relevant checks/results, dataset/schema version, and unresolved limitations when a phase closes. Ordinary CI uses fakes and recorded adapter responses, not model credentials. The existing HTML-preview checks remain design evidence and must not be relabeled as application acceptance.

## 15. Dependencies and Decisions to Resolve at the Right Time

| Dependency/decision | Needed by | How to proceed efficiently |
| --- | --- | --- |
| Compatible dependency/runtime versions | P0 | Verify and lock the actual supported environment |
| Reviewed attraction/price/route evidence | P1–P2 | Curate a small useful catalog; use explicit estimates where supported |
| LLM provider/key/model | P3 live evaluation | Continue fake-driven work while configuration is unavailable |
| SQLite/checkpointer compatibility and restart semantics | P4 | Test the chosen library/API versions before hosted claims |
| Session trust, run retention, and limits | P4 | Use the architecture's anonymous/session-owned contract and documented configurable defaults |
| Backend host and persistent volume | P6 | Complete the local runtime and deployment configuration first; validate actual host behavior when configured |
| Vercel project/environment configuration | P6 | Build the frontend and short proxy path locally before deployment |
| Optional API terms/keys/coverage | P7 | Keep the feature disabled unless verified useful and policy-compatible |

Missing optional providers must not block required implementation. Do not invent live success or mark a phase complete because its code/configuration exists without the corresponding evidence.

## 16. Definition of Done

The project is complete when a user can submit a Dubai request through the Vercel frontend, see the five roles collaborating, clarify essential requirements, inspect a practical source-aware itinerary and AED budget, observe a real violation being corrected, and export the stored result. Unresolved constraints remain explicit; requests and results stay session-owned; baseline planning uses the local catalog; and hosted recovery works independently of browser connection lifetime.

**Next implementation action:** unblock Railway billing, follow the [final deployment plan](deployment-plan.md), finish P6-05 URL/origin configuration, and execute P6-06 on the actual deployment before promotion. Local implementation and acceptance evidence are in [Phase 6 verification](phase-reports/phase-6-verification.md).
