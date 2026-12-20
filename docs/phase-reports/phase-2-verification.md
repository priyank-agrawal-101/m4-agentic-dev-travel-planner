# Phase 2 — Complete Planning Services Verification

**Date:** 20 December 2026, Asia/Kolkata.  
**Scope:** P2-01 through P2-08 in [the implementation plan](../implmentation-plan.md).  
**Result:** Implemented and verified locally using structured inputs and the pinned seed.

## Delivered Work

| Task | Implementation |
| --- | --- |
| P2-01 | Validated requirement normalization, duplicate removal, dates/nights, transport modes, required/excluded IDs and explicit assumptions |
| P2-02 | Grounded ranking, geographical grouping and standard/lower-cost candidate profiles; unsupported IDs cannot enter accepted plans |
| P2-03 | Accommodation/base-area selection, room occupancy/night quantities, fee allowances and date-applicable room prices; supported route paths and disclosed last-mile estimates |
| P2-04 | Complete day construction with three priced meals, rest, activity windows, stay-area departure/return, intermediate transfers, arrival/departure limits and pace caps |
| P2-05 | Costs from scheduled stops/legs and actual room nights, one cost per meal, shared taxi vehicle quantities and Red ticket acquisition without unsupported fare caps |
| P2-06 | Deterministic budget/schedule/evidence review with affected IDs, suggested actions, hard-constraint coverage and preference warnings |
| P2-07 | One authoritative `PlanningResult`; JSON/Markdown exports preserve status, costs, evidence, assumptions and issues with zero additional model calls |
| P2-08 | Four-day, one-day, seven-day and adverse structured-input cases; CLI and optional reviewable demo exports |

`services.planning.PlanningService` coordinates ordinary service calls. Requirement,
selection, routing, transactional day insertion, day orchestration, review and export
modules have separate responsibilities. The composition root injects the snapshot,
contingency and transition-buffer settings. No graph, HTTP job or LLM is initialized.

## Verified Outcomes

| Scenario | Result |
| --- | --- |
| Four days, one adult, AED 5,000, culture/food/beaches | `completed`; AED **3,775.75** conservative total; three hotel nights; 10 unique attractions and a named Al Fanar meal |
| Same four-day request, two adults | `completed` using supported lower-cost alternatives; AED **4,387.90**; meals scale with party size while taxi charges remain shared |
| One day, one adult | `completed`; AED **488.40**; zero hotel nights and three scheduled meals |
| Four days, AED 1 | `constraints_unresolved`; draft/costs/stay retained; `BUDGET_EXCEEDED`; original budget remains unchanged |
| Seven days, AED 15,000 | `completed`; seven coherent days, three meals daily and no repeated attractions; AED **6,862.35** |
| Unknown/suspended candidates, conflicting required/excluded IDs | Explicit unresolved outcome; no unsupported candidate is invented or activated |
| Unverified accessibility or malformed hard constraints | `HARD_CONSTRAINT_UNMET`; no silent relaxation or false coverage |
| Missing optional standard meal price | Available supported lower-cost profile can still complete |
| Missing required meal evidence or sources | Explicit unresolved issues; unknown costs never become free |

The four-day result contains 37 scheduled stops, 19 transit legs, 32 reconciled cost
lines and 17 sources. Its 72 review warnings preserve provisional route/fee/meal
information rather than claim operator verification. Both JSON and Markdown contain
the authoritative result status and review details.

## Checks

| Check | Outcome |
| --- | --- |
| `python -m pytest -q` | **135 passed**: original 105 plus 30 Phase 2 tests |
| `ruff check src scripts tests` | Passed |
| `ruff format --check src scripts tests` | Passed |
| `mypy` | Strict check passed; 46 source/script files |
| `python scripts/check_phase2.py --export-dir data/runtime/phase-2-demo` | Four-day/one-day/impossible cases passed; JSON/Markdown exports written; zero model calls |
| CLI `plan --requirements examples/phase-2-four-day-request.json` | Produced the checked structured result |
| `python scripts/validate_dataset.py` | Existing seed still validates; dataset content/hash unchanged |
| `python scripts/export_contracts.py --check` | Generated contract current |
| `python -m pip check` | No broken requirements |
| `python -m build --no-isolation` | Wheel and source distribution built with current services and catalog |

Tests exercise daily meal counts, costs/references, occupancy/night overrides,
required/excluded places, Friday closures, hard constraints, transport modes,
arrival/departure conflicts, atomic insertion rollback, stale room applicability,
missing facts, duplicate inputs, long constraints, exact export round trips and CLI
error/unresolved behavior. Ordinary checks make no network/model calls.

## Efficiency and Contracts

Planning pins the existing immutable snapshot once. Each request evaluates at most
four accommodation options × two supported cost profiles, without refreshing files
or relying on a model to do arithmetic. Routes traverse only supported directional
area edges; intermediate transfers become actual stops/legs. Same-area/last-mile
access uses explicit bounded planning estimates, not paid routing APIs.

A local seven-repeat measurement of the four-day service had a **9.52 ms median**,
excluding initial catalog loading. This is a local deterministic service measurement,
not a promise for future model, API or hosted latency.

`ScheduledStop.area_id` allows generic meal, rest and accommodation-area locations
to participate in transfer validation. Place/area mismatches fail review. The result
schema version is aligned to `1.1.0`; ingestion subclasses are normalized to the
declared result DTO once so JSON round trips preserve the authoritative result.
The OpenAPI artifact remains a draft contract, without implemented HTTP handlers.

## Scope and Remaining Limits

Hotel bands/fees, generic vendor locations and last-mile access remain provisional;
no booking, availability, crowd, dietary or accessibility guarantee is added. The
default daily window is 07:30–21:30, narrowed by arrival/departure times, with paced
activity caps and explicit rest. A tight window or disconnected mode request can
remain unresolved. Starting areas are assumptions when an exact origin is absent.

Supported hard constraints use deterministic place-ID/mode/interest checks. Arbitrary
natural language is not interpreted in Phase 2. Phase 3 adds parsing, the five roles,
parallel research/join, clarification and bounded revisions. HTTP jobs, frontend,
live-provider evaluation and deployment remain later phases.
