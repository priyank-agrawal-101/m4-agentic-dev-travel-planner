# Implemented Backend API Contract

**Source:** [FastAPI handlers](../src/dubai_planner/api/app.py),
[Python DTOs](../src/dubai_planner/api/contracts.py),
[domain result](../src/dubai_planner/domain/result.py), and
[schema exporter](../src/dubai_planner/api/openapi.py).
**Generated artifact:** [contracts/openapi.json](../contracts/openapi.json).

Phase 4 implements this HTTP surface, SQLite jobs/checkpoints, session authorization
and recovery. The exported contract is the real FastAPI OpenAPI document, generated
without starting a server or constructing providers. Phase 5 consumes this contract.

## Endpoints

| Method and path | Behavior |
| --- | --- |
| `POST /v1/runs` | Validate and commit a job before returning `202`; unchanged retries resolve to the same run |
| `GET /v1/submissions/{submission_id}` | Resolve a lost start/resume response without generation |
| `GET /v1/runs/{run_id}` | Stored job status, run version, attempt, stage and pending questions |
| `GET /v1/runs/{run_id}/events?after=0&limit=50` | Ordered cursor page; limit 1–100, `next_cursor` and `has_more` |
| `POST /v1/runs/{run_id}/clarifications` | Validate question answers/version and durably enqueue the same graph thread |
| `GET /v1/runs/{run_id}/result` | Authoritative stored `PlanningResult`; unavailable results return `404` |
| `GET /v1/runs/{run_id}/export?format=json` | JSON, Markdown or PDF from the stored result (`format=json|markdown|pdf`); attachment headers, no model call |
| `GET /health` | Public readiness and explicit fixture/live mode; `200` or `503` |

Private reads and writes return `Cache-Control: no-store`. Errors use `ErrorResponse`
with sanitized codes/messages: `401` for failed proxy identity/origin, `404` for
missing or unowned records, `409` for stale versions or conflicting submissions,
`422` for invalid fields, `429` for session allowance exhaustion and `503` for
backend failure. Oversized requests return `413`. No validation error echoes raw input.

## Trusted proxy identity

Every `/v1` request requires these server-to-server headers:

| Header | Value |
| --- | --- |
| `X-Backend-Service-Token` | Private `BACKEND_SERVICE_TOKEN` |
| `X-Session-Id` | Canonical UUID from the validated application session |
| `X-Session-Timestamp` | Integer UTC Unix seconds |
| `X-Session-Signature` | Lowercase hex HMAC-SHA256 of `session_uuid.timestamp`, using `SESSION_SIGNING_SECRET` |

The signature timestamp must be within 300 seconds. Tokens/signatures are compared
in constant time. Both configured secrets must have at least 32 characters.
Every write also requires `Origin` in `ALLOWED_FRONTEND_ORIGINS` and a stable
`Idempotency-Key` of 1–120 ASCII letters/digits or `_.:-`.

The implemented Phase 5 Next.js proxy owns an HttpOnly, Secure, SameSite signed application
cookie. It strips browser-supplied identity/service headers, validates the cookie,
then creates these headers itself. Neither secret belongs in `NEXT_PUBLIC_*`.
The backend verifies session ownership for submission/status/events/resume/result/
export. A run UUID alone grants no access. Direct browser requests cannot supply a
trusted session identity. Backend CORS is unnecessary for the same-origin proxy.

## Durable request and recovery semantics

The submission UUID and idempotency key are a stable pair for each write. Preserve
both on retries; use submission lookup after an uncertain response. A changed pair
or changed input that conflicts with an existing submission returns `409`. Keys
and submission IDs are unique within the authorized session. Different sessions
can use the same key without sharing a job.

Start returns `202` only after SQLite commit. Handlers do not generate plans. The
single managed worker claims jobs transactionally, renews a bounded lease and
executes synchronous LangGraph checkpoints against the pinned catalog bundle.
Expired leases are recovered; stale workers cannot commit checkpoint/event/result
writes. Replayed model calls still consume the durable budget. Completed graph
checkpoints reconcile into stored results without generating again.

Clarification includes `run_version`, a new submission/key pair and exactly one
answer for each pending question. Invalid answers never enqueue. An accepted
clarification increments the version and queues the same run; repeated identical
writes return the original accepted reference, even after completion. Read status
for the current version/state. Recovery tracks the target clarification round so
old answers cannot be applied to a later interrupt.

The default active execution deadline is 90 seconds, with 12 shared model calls and
at most two revisions. Clarification waiting is excluded. Anonymous sessions are
limited to two active jobs and 20 new runs per rolling 24 hours. Runs/checkpoints
expire after 24 hours by default; worker cleanup runs at startup and hourly.
Request bodies are capped at 64 KiB and responses/results at 2 MiB.

## DTOs and frontend handoff

`StartRunRequest` accepts text and optional structured inputs. Missing duration or
budget can trigger clarification. `TravelRequirements` requires essentials before
construction. Job status `awaiting_input` differs from result status
`clarification_required`. Completed results retain the original party budget and
include consecutive populated days, deterministic review and a dataset version.

JSON AED values use fixed two-decimal strings. Source/event times are aware;
itinerary times use `Asia/Dubai`. Events expose contributions and issues, with no
raw prompts, provider payloads, credentials or private reasoning.

Fixture backend mode makes no live-provider calls and does not infer text essentials:
provide structured inputs or answer clarification. Results include a fixture
assumption and health reports `execution_mode`. Explicit live mode uses the configured
Phase 3 provider roles. JSON/Markdown export renders the same stored object.

Run `.venv/bin/python scripts/export_contracts.py` after DTO/handler changes and its
`--check` mode during verification. Phase 5 generates TypeScript DTOs and runtime JSON schemas from this
artifact with pinned `openapi-typescript`; do not hand-copy another schema.
Run `npm run contracts` and `npm run contracts:check` from `frontend/` after changes.
No Next.js dependencies are required for Phase 4. See
[Phase 4 verification](phase-reports/phase-4-verification.md).

PDF exports return binary `application/pdf` and an attachment filename ending in
`.pdf`. They use the same ownership and retention checks as other stored exports.
The Next.js proxy validates the PDF response type/signature and forwards the original
bytes without UTF-8 decoding/re-encoding. Failures remain JSON `ErrorResponse`.
