# Phase 4 — Durable Backend Verification

Implemented and verified locally on 20 December 2026 with Python 3.13.

## Completed tasks

| Task | Evidence |
| --- | --- |
| P4-01 | Start, submission lookup, status, cursor events, clarification, result, JSON/Markdown export and health endpoints in `api/app.py` |
| P4-02 | SQLite job/submission ownership, hashes, versions, events, terminal results, pinned catalog bundles and LangGraph checkpoints |
| P4-03 | Transactional enqueue before `202`; stable submission/key pairs resolve to one run; conflicting input returns `409` |
| P4-04 | One lifespan-managed worker; transactional claims, renewed leases and restart reconciliation |
| P4-05 | Stable event IDs and durable model-call reservations; terminal checkpoints recover without generation or duplicated revisions |
| P4-06 | Service-token authentication, HMAC-signed anonymous session identity, origin validation and ownership on every private endpoint |
| P4-07 | Sanitized errors, no-store responses, input/page/result/call limits, per-session generation caps and automatic retention cleanup |
| P4-08 | HTTP and real graph tests for lost responses, duplicate/stale resume, cursors, isolation, interrupted calls, leases and restart recovery |

## Execution and persistence

The API commits jobs before returning and never runs the graph in request handlers.
A single managed worker polls SQLite, claims transactionally, renews a 20-second
lease and executes the existing Phase 3 graph. Checkpoints use the supported
`langgraph-checkpoint-sqlite` 3.2.0 adapter with the project's registered-model
serializer; graph execution uses synchronous checkpoint durability.

Checkpoint writes, public events, call reservations and terminal commits check
the current lease. Checkpoint writes hold the same SQLite transaction as that
check, preventing an expired worker from overwriting recovered state. Repeated
model calls count against the original budget, including a crash between a model
response and checkpoint persistence. Active time survives claims/restarts; paused
clarification waiting is excluded. An abandoned lease is charged conservatively
through its expiry.

Catalog file bundles are persisted and checksum-validated when restored. A run
does not reload current published files after restart. Events use stored contiguous
sequences and stable IDs, while graph attempts replace draft findings and retain
idempotent revision history. An already-terminal graph checkpoint is committed to
the job record without rerunning providers. Clarification operations retain their
target round so recovery cannot apply old answers to a later interrupt.

The SQLite schema is version 1. `runs`, `submissions`, `events`, `catalog_snapshots`,
`checkpoints` and `writes` live in the configured persistent database. Cleanup runs
at worker startup and hourly, deleting expired anonymous jobs and their private
checkpoints; the current catalog remains available for new jobs.

## Verification results

- **187 tests passed**, including 15 new backend cases.
- Ruff and strict mypy passed; the actual FastAPI OpenAPI artifact is current.
- Dependency checks and curated dataset validation passed.
- The Phase 3 fixture scenarios still pass, including the genuine budget revision.
- `scripts/check_phase4.py` passes all 11 HTTP/job/restart checks. Its database,
  exports, events and verification summary are in `data/runtime/phase-4-demo`.
- A real localhost Uvicorn smoke check returned health `200`, durable start `202`,
  completed result `200` at **AED 3,775.75**, and unauthenticated result denial `401`.
  The server shut down cleanly. Evidence is `data/runtime/phase-4-demo/server-smoke.json`.

Fault-injection tests recover after interrupted model responses and after a completed
graph checkpoint but before terminal job commit. A real AED 3,400 budget revision
survives recovery with one revision and unchanged call counts. Other tests cover
exclusive claims, stale-worker checkpoint denial, input/page limits,
retention cleanup, later-round clarification and pinned catalog restoration.

## Run and handoff

```sh
.venv/bin/dubai-planner-server --port 8000
.venv/bin/python scripts/check_phase4.py
.venv/bin/python -m pytest
```

The private local backend secrets are configured; credentials are not in reports
or generated contracts. Fixture mode is explicit and requires structured essentials
or clarification. Live mode uses configured main/reasoning/reviewer providers.
Phase 4 verification uses fake providers and makes no external model calls.

Phase 5 is next: Next.js components, the signed browser session and trusted proxy,
polling, clarification, refresh recovery and exports. Hosted storage/restart
verification belongs to Phase 6. No frontend or public deployment is claimed here.
