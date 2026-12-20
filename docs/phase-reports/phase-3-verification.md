# Phase 3 — Agent Graph Verification

Verified locally on 20 December 2026 with Python 3.13.

## Implemented behavior

Typed LangGraph state pins one immutable indexed catalog snapshot for every attempt.
Destination research and initial deterministic logistics run concurrently, write
separate fields and meet at an explicit wait-for-both join that checks attempt IDs.
Scheduling, budget calculation and deterministic review then run in dependency order.
The main model parses structured requirements; explicit inputs are reconciled and
missing/conflicting essentials trigger replay-safe same-thread clarification.

Review issues drive up to two complete revisions with fresh branch findings,
recalculated costs and recorded changes. Repeated drafts/issues terminate as
`constraints_unresolved`; hard constraints and budgets are preserved. Ordered,
idempotent events record node contributions, issues, revisions and fallback use.
A registered-model JSON-safe serializer handles Pydantic checkpoints without pickle.

Main, optional reasoning and optional reviewer clients are independently injected.
OpenAI-compatible adapters support Groq, OpenAI and OpenRouter; a native Ollama
Cloud adapter supports locally validated JSON. Model output and catalog IDs are
validated, with one malformed-output repair and bounded network retries. Known
OpenRouter degraded deployments receive no immediate retry. All roles share the
12-call budget and 90-second active deadline; clarification waiting is excluded.
HTTP/model timeouts are 10 seconds for the main client and 30 seconds for each
optional role. Optional reasoning failure emits an explicit fallback event and
uses the configured main model. Reviewer failure returns a failed result while
preserving the deterministic review and available draft.

## Verification

172 tests pass. Ruff and mypy pass; the generated API contract is current,
`pip check` passes, the curated dataset validates and wheel/sdist builds succeed.
Tests cover the real graph barrier/concurrency, stale attempts, independent clients,
clarification without reparsing, budgets, impossible constraints, repairs, limits,
timeouts, serialization and degraded-provider fallback.
Regression tests also cover an undersized model shortlist, a restricted candidate
pool and exclusions that must remain unresolved rather than being widened.

The default `scripts/check_phase3.py` uses fake clients only. Its baseline completes
at AED 3,775.75. A genuine AED 3,400 budget violation is corrected by a supported
substitution to AED 3,152.05 after one revision, five model calls and 37 events.
Clarification resumes the same thread and completes with three model calls.
Original artifacts are in `data/runtime/phase-3-demo`. The refreshed check adds a
three-attraction shortlist case that completes all four days at AED 3,538.15,
including a named Al Fanar meal; artifacts are in `data/runtime/phase-3-resolved-demo`.

An earlier live Groq main `openai/gpt-oss-120b` plus independent Groq reviewer
`openai/gpt-oss-20b` run completed at AED 3,641.55 after a genuine day-count revision,
five calls and 37 events. Those artifacts remain in `data/runtime/phase-3-groq-live`.
The user subsequently replaced the reviewer; that old model is no longer configured.

## Current OpenRouter configuration and live result

The main model remains Groq `openai/gpt-oss-120b`. Optional reasoning is OpenRouter
`nvidia/nemotron-3-ultra-550b-a55b:free`. The separate reviewer is OpenRouter
`nvidia/nemotron-3.5-super-vl:free`, using the user-supplied OpenRouter credential.
Credentials are confined to ignored `.env`; shared-key declarations precede dotenv
references so they expand correctly.

The earlier bounded live run called the OpenRouter reviewer successfully on both
attempts. The Ultra reasoning deployment returned a degraded-provider error on
each attempt, causing two explicit fallbacks to the main model. The run used seven
calls and 40 events, with one revision, and ended `constraints_unresolved` at
AED 3,225.75 because day 4 had no supported attraction. It preserved the blocking
`DAY_COUNT_INVALID` issue despite qualitative reviewer notes; this final run is
not recorded as a compliant itinerary. JSON, Markdown and event artifacts are in
`data/runtime/phase-3-final-live`.

## Resolved day-count criterion

The model returned three attractions for four days. Its IDs were supported, but
the shortlist did not provide enough distinct attractions. Repeating that selection
left day 4 empty even though the pinned catalog contained usable alternatives.

The merge now fills missing attraction coverage and a missing requested local-food
candidate from the permitted catalog pool, preferring inexpensive additions. A
`data_fallback` event identifies the additions. Explicit `candidate_ids`, excluded
places, original duration and budget remain authoritative; scheduling and budget
review can still reject infeasible results. No extra model call or invented record
is needed for shortlist completion.

The corrected live check completed on 20 December 2026 at **AED 3,418.25**, with
four populated days, no blocking issues, zero revisions, four model calls and 21
events. It scheduled Kite Beach, Al Fahidi, Al Seef and Jumeirah Mosque, plus a named
Al Fanar meal. The Ultra reasoner remained unavailable and fell back explicitly to
the main model. The configured OpenRouter reviewer completed successfully. The
merge added Al Seef to fill the fourth day.

Current successful JSON, Markdown and event evidence is in
`data/runtime/phase-3-resolved-live`. The earlier unresolved artifacts are retained
as historical evidence. `EVIDENCE_GAP`, `UNKNOWN_HOURS` and `ESTIMATED_ROUTE` warnings
remain explicit: provisional rates/routes and undated opening-hour assumptions
have not become verified facts.

Ollama Cloud Ultra and Super checks returned HTTP 402 on this account; the exact
`nemotron-3-super:120b` direct-cloud name also returned 404. No purchase was made.
Free OpenRouter endpoints remain subject to quotas and availability.

## Run and remaining work

```sh
.venv/bin/python scripts/check_phase3.py
.venv/bin/python scripts/check_phase3.py --live --export-dir data/runtime/phase-3-live
.venv/bin/dubai-planner agent --live --request "Plan four days in Dubai for AED 5000 excluding flights"
```

Configure complete `LLM_*`, `REVIEW_LLM_*` and optional `REASONING_LLM_*` triples as
shown in `.env.example`. Live checks are explicit opt-in. CLI `--inputs`, `--answers`,
`--format` and `--output` support structured overrides, same-process clarification
and exports. In-memory checkpoints do not survive process restart. HTTP endpoints,
durable SQLite jobs, session authorization and recovery belong to Phase 4; the
Next.js application and deployment remain later phases.

The next implementation step is P4-01 through P4-03: implement the FastAPI contract,
SQLite session/submission/run persistence and durable enqueue/idempotency. Then
complete worker leases/checkpoints, authorized reads/resume and restart tests before
connecting the frontend. The day-count defect is closed; Phase 4–6 acceptance work
remains planned.
