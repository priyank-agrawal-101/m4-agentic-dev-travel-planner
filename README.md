# Dubai AI Travel Planner

Repository: [https://github.com/priyank-agrawal-101/m4-agentic-dev-travel-planner](https://github.com/priyank-agrawal-101/m4-agentic-dev-travel-planner).

Phases 0–5 provide the Python package, reviewed local catalog, immutable indexed
snapshots, complete deterministic planning services, AED budget/schedule rules,
PDF/JSON/Markdown exports, configuration, fake providers and API schema contracts.
Phase 3 adds LangGraph parsing, parallel research, clarification and bounded revisions.
Phase 4 adds FastAPI endpoints, durable SQLite jobs/checkpoints, a managed worker,
session authorization and restart recovery. Phase 5 adds the connected responsive
Next.js interface, signed session proxy, recovery, source inspection and exports.

Use Python **3.13**. The default system Python 3.9 on this workstation is incompatible.

## Setup

Run from this directory:

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install --no-cache-dir -r requirements.lock
.venv/bin/python -m pip install --no-cache-dir --no-build-isolation --no-deps -e .
cp .env.example .env
```

The lock contains the tested runtime and development dependencies. `.env` is read
only by the composition root; it is ignored by Git. External-data features default
to off, and the Phase 0 check makes no network or live-model calls.

## Foundation Check

```sh
.venv/bin/python -m dubai_planner
.venv/bin/dubai-planner
```

Both validate a scripted request through an injected fake model client and print
the foundation status, requirements, dependency versions, and call counts.
This is **fixture mode**, not an itinerary or a live agent run.

`EXECUTION_MODE=live` requires provider/model/key configuration. Phase 0 does not
construct a live provider adapter, so the fixture check rejects that mode rather
than silently substituting fake generation. Use the explicit Phase 3 live command below for model integration.

## Complete Planning — Phase 2

Plan from validated JSON requirements using the local catalog. No model credentials
or live travel-data calls are required:

```sh
.venv/bin/dubai-planner plan --requirements examples/phase-2-four-day-request.json
.venv/bin/dubai-planner plan --requirements examples/phase-2-four-day-request.json --format markdown
```

Use `--options file.json` for `candidate_ids` (permitted candidates),
`required_place_ids`, `excluded_place_ids`, `accommodation_area_id` or an explicit
`hotel_nights` override. Use `--output file` to save the same result/export.
Successful plans exit 0; unresolved plans preserve their draft and exit 2; malformed
inputs/file failures exit 1. The default command still runs the foundation check.

The service normalizes requirements, ranks supported candidates, groups activities
geographically, selects accommodation, schedules three meals/rest/travel, calculates
costs, reviews constraints and assembles `PlanningResult`. It evaluates at most
eight supported stay/cost-profile combinations without reloading the snapshot.
Exports render that object directly. No graph or export-time model call is involved.

Deterministic hard constraints support `include:place_id`, `exclude:place_id`,
`Include beach time`, `Include culture`, `Include local food`, `No taxis` and
`Walking only`. Other hard constraints remain unresolved; free-text soft preferences
receive explicit verification warnings. Phase 3 adds natural-language parsing before these same deterministic checks.

Generate reviewable examples and check the four-day, one-day and impossible-budget cases:

```sh
.venv/bin/python scripts/check_phase2.py --export-dir data/runtime/phase-2-demo
```

The four-day AED 5,000 example checks at AED **3,775.75** for one adult, with three
hotel nights, all 10 attractions and a named Al Fanar meal. The one-day example has
zero hotel nights. Hotel/fee amounts, generic meal locations and last-mile routes
remain labeled estimates. See [Phase 2 verification](docs/phase-reports/phase-2-verification.md).

## Agent Workflow — Phase 3

Run repeatable graph scenarios without credentials or network calls:

```sh
.venv/bin/python scripts/check_phase3.py --export-dir data/runtime/phase-3-demo
```

For real model calls, configure `LLM_PROVIDER`, `LLM_MODEL` and `LLM_API_KEY`
in `.env`. The separate reviewer uses `REVIEW_LLM_PROVIDER`, `REVIEW_LLM_MODEL`
and `REVIEW_LLM_API_KEY`; optional destination reasoning uses the corresponding
`REASONING_LLM_*` fields. Supported providers are `groq`, `openai`, `openrouter`
and native `ollama`. Set a complete triple for each enabled role.

Current private configuration uses Groq `openai/gpt-oss-120b` for parsing,
OpenRouter `nvidia/nemotron-3-ultra-550b-a55b:free` for optional reasoning and
OpenRouter `nvidia/nemotron-3.5-super-vl:free` for review. Declare a shared key
before any `${OPENROUTER_API_KEY}` references in `.env`; dotenv expands in file
order. Free endpoints remain subject to provider availability and quotas.

```sh
.venv/bin/dubai-planner agent --live --request "Plan 4 days in Dubai, one adult, AED 5000 excluding flights, culture, food and beaches"
.venv/bin/python scripts/check_phase3.py --live --export-dir data/runtime/phase-3-live
```

Use `--inputs file.json` for explicit structured inputs, `--answers file.json` for
same-process clarification, and `--format markdown --output file.md` for export.
Library callers can resume the same in-memory thread through `AgentWorkflow.resume`.
The CLI remains in-memory; the Phase 4 backend supplies process-restart recovery.

Destination and logistics branches write separate state and meet at an explicit
join. Each revision rebuilds schedule and budget against the pinned immutable
catalog. Two revisions, 12 shared model calls and a 90-second active deadline bound
each run. Optional reasoning failure emits a fallback event before using the main
model; reviewer failure preserves the checked draft and returns a failed result.
An undersized model shortlist gains distinct attractions and a requested local-food
candidate from permitted catalog choices, with an explicit completion event.
Explicit candidate restrictions and exclusions remain enforced. The corrected
live four-day check completed at AED 3,418.25 with no blocking issues; its artifacts
are in `data/runtime/phase-3-resolved-live`.
Qualitative review cannot override deterministic constraints. Events contain
contributions and issues without private model reasoning.

See [Phase 3 verification](docs/phase-reports/phase-3-verification.md).

## Durable Backend — Phase 4

Run the implemented FastAPI service from this directory:

```sh
.venv/bin/dubai-planner-server --port 8000
```

`BACKEND_SERVICE_TOKEN` and `SESSION_SIGNING_SECRET` must each contain at least
32 characters. The local private `.env` is configured. New installations can
generate each value with `python3.13 -c 'import secrets; print(secrets.token_urlsafe(48))'`.
Keep both values server-only and use one backend replica with persistent storage.

`GET /health` reports readiness and `execution_mode`. `EXECUTION_MODE=fixture`
makes no live-provider calls: structured inputs supply essentials, and missing
fields trigger clarification. Results carry a fixture assumption. Set
`EXECUTION_MODE=live` explicitly to use the configured Phase 3 providers.

All `/v1` operations require the trusted proxy service token plus a signed session
identity. Writes also require an allowed `Origin` and `Idempotency-Key`. See the
[implemented API contract](docs/api-contract.md) for headers, signature format,
endpoints and recovery semantics. The Phase 5 Next.js proxy owns browser sessions.

The managed worker claims SQLite jobs, renews leases, writes ordered events and
checkpoints, and preserves model-call limits across restarts. Reads/exports use stored
data and never generate. Anonymous runs expire after 24 hours by default.

Run HTTP, idempotency, clarification, restart and lease-recovery fixtures:

```sh
.venv/bin/python scripts/check_phase4.py --export-dir data/runtime/phase-4-demo
```

See [Phase 4 verification](docs/phase-reports/phase-4-verification.md).

## Connected Web Application — Phase 5

The responsive application is in `frontend/`. From that directory:

```sh
npm ci
npm run dev -- --port 3000
```

Start the backend from the project root in another terminal:

```sh
EXECUTION_MODE=live .venv/bin/dubai-planner-server --port 8000
```

Use explicit fixture mode for provider-free exploration. The UI labels the mode,
keeps the trip brief above results, uses real backend stages, and preserves previous
results on read failures. The local private frontend `.env.local` is configured
with backend URL/origin and the shared server secrets; no model credentials were
copied. See [frontend setup and checks](frontend/README.md).

Production build, TypeScript, lint and generated contract checks pass. **189 Python tests and 18 Chrome browser tests pass.** Browser
checks cover clarification, revisions, unresolved/failed outcomes, export, refresh,
session isolation and 390/768/1280/1440px layouts. The integrated live browser request
completed four days at AED **3,244.45** within AED 5,000, with no blocking issues.
See [Phase 5 verification](docs/phase-reports/phase-5-verification.md).

For step-by-step local fixture and AI testing, see [local testing](docs/local-testing.md).

## Acceptance and Hosting — Phase 6

Replay all 15 acceptance scenarios with deterministic providers and the isolated
browser suite (build the frontend first):

```sh
npm --prefix frontend run build
.venv/bin/python scripts/check_phase6.py --browser
```

The catalog supports one through seven days without expansion. A follow-up
[meal-window correction](docs/phase-reports/meal-window-fix.md) now accepts full meals
that start within the default meal windows while still enforcing the available day. All local scenarios,
**201 Python tests and 19 Chrome browser tests pass**. A real fixture budget violation
is corrected to AED 3,152.05 within AED 3,400 after one supported revision. Missing
requirements clarify the same run; impossible constraints retain unresolved drafts.

For opt-in live evaluation with the measured faster profile, explicitly configure
independent destination/reviewer clients on the main provider:

```sh
.venv/bin/python scripts/check_phase6.py --live --main-provider-roles
# Retry only an observed failed case after resolving the provider problem:
.venv/bin/python scripts/check_phase6.py --live --main-provider-roles --case AC-03 --export-dir data/runtime/phase-6-retry
```

Earlier Phase 6 four-/one-/seven-day library samples used three calls and took 2.1–2.8 seconds,
including a later isolated seven-day retry. Original reviewer timeouts and a quota
failure remain recorded. These are small live samples, not a throughput guarantee.
The flag preserves `.env`; omit it to evaluate the original provider configuration.
Results, timings and event evidence are written under ignored `data/runtime/`.

Fresh [live API verification](docs/phase-reports/live-api-verification.md) now covers
eight real-provider UI/API scenarios, stored-result/clarification recovery after
restart, exports and session isolation. One quota failure passed an isolated retry;
the failure record is retained. Use the [live testing guide](docs/live-api-testing.md)
to replay the isolated app on **http://localhost:3066**.

`Dockerfile`, `requirements-runtime.lock` and `railway.json` prepare one persistent
backend replica. The server honors `HOST`/`PORT`; readiness verifies writable storage
and worker health. Vercel is configured for `frontend/`, Node 22 and the short proxy,
with separate sensitive Production/Preview session secrets. The Docker/Linux build
and public workflow still require verification after Railway billing is activated
or another persistent Python host is supplied.

Stored results now offer **Download PDF** alongside JSON and Markdown. The PDF
includes day plans and transport, AED budget/stay, review/revisions, assumptions and
sources. PDF export uses the existing stored result and no additional model call.

The four requested future features are documented in
[feature-requests.md](docs/feature-requests.md): USD/INR currency switching, current
events search, weather/temperature and map visualization. They remain deferred.

The [final Railway and Vercel deployment plan](docs/deployment-plan.md),
[manual checklist](deploy/MANUAL-DEPLOYMENT.md) and prepared private
Production/Preview packs support deployment after Railway renewal. Regenerate/check
the packs with `scripts/prepare_deployment.py` once the exact URLs are known.

The [operations guide](docs/deployment.md) covers readiness, migrations,
backup/cleanup, recovery, rollback and troubleshooting. From `frontend/`, the
replay command for a configured hosted origin is:

```sh
TARGET_FRONTEND_ORIGIN=https://YOUR_FRONTEND_ORIGIN node scripts/check-hosted.mjs
# After a documented backend restart with the same persistent volume:
TARGET_FRONTEND_ORIGIN=https://YOUR_FRONTEND_ORIGIN node scripts/check-hosted.mjs --verify-restart
```

Both steps passed a local process-restart rehearsal; hosted persistence remains open.
[Phase 6 verification](docs/phase-reports/phase-6-verification.md) separates offline,
live, browser and hosting evidence.

## Catalog and Rules

Load once and pass the same immutable snapshot to every service/revision in a run:

```python
from dubai_planner.bootstrap import load_catalog, load_settings
from dubai_planner.domain.common import Interest, TransportMode

catalog = load_catalog(load_settings())
places = catalog.search_places((Interest.CULTURE,), limit=5)
price = catalog.get_price("entry_shindagha")
route = catalog.estimate("al_fahidi", "al_seef", TransportMode.WALKING)
stay_options = catalog.list_accommodation_options()
```

ID/price/route reads use dictionary indexes; interest/area selections reuse
precomputed indexes. Reads perform no file/network access. Explicit reload creates
a new snapshot; missing records and corrupt core files raise typed errors.

`domain.budget` owns AED quantities, room nights, fees and conservative contingency;
`domain.schedule.review_schedule` returns blocking issues and estimate warnings.
`domain.transport_costs` handles prepaid fare credit and card cash outlay. The fixed
Phase 1 sample checks those rules; Phase 2 constructs plans through `PlanningService`.

Hotel prices/fees and many hours/routes remain explicit provisional estimates.
See the [catalog guide](data/curated/README.md) for data ownership, methods, supported
scope and publication instructions. Measure local indexed reads with:

```sh
.venv/bin/python scripts/benchmark_catalog.py
```

## Verification and Contracts

```sh
.venv/bin/python -m pytest
.venv/bin/python scripts/validate_dataset.py
.venv/bin/python scripts/check_phase1.py
.venv/bin/python scripts/check_phase2.py
.venv/bin/python scripts/check_phase3.py
.venv/bin/python scripts/check_phase4.py
.venv/bin/python scripts/check_phase6.py
.venv/bin/ruff check src scripts tests
.venv/bin/mypy
.venv/bin/python scripts/export_contracts.py --check
.venv/bin/python -m build --no-isolation
```

Regenerate the implemented OpenAPI contract with
`.venv/bin/python scripts/export_contracts.py`. Models in Python own the DTOs;
the checked-in [contract](contracts/openapi.json) is generated, not hand-edited.
It is generated from the actual FastAPI handlers. See the
[contract guide](docs/api-contract.md) for the frontend handoff.

## Project Guides

- [Phase 0 verification](docs/phase-reports/phase-0-verification.md) — implemented locally; 41 tests passed
- [Phase 1 verification](docs/phase-reports/phase-1-verification.md) — implemented locally; 105 total tests passed
- [Phase 2 verification](docs/phase-reports/phase-2-verification.md) — implemented locally; 135 total tests passed
- [Phase 3 verification](docs/phase-reports/phase-3-verification.md) — agent workflow and bounded live checks
- [Phase 4 verification](docs/phase-reports/phase-4-verification.md) — durable authorized backend; 187 tests at phase close
- [Phase 5 verification](docs/phase-reports/phase-5-verification.md) — connected web application, browser checks and integrated live evidence
- [Phase 6 verification](docs/phase-reports/phase-6-verification.md) — acceptance, measured live checks and hosting status
- [Fresh live API verification](docs/phase-reports/live-api-verification.md) — real providers, recovery and observed quota limits
- [Saved handoff](docs/handoff.md) — current implementation and deferred live/hosting work
- [PDF export verification](docs/phase-reports/pdf-export-verification.md) — printable stored itinerary and download checks
- [Future feature requests](docs/feature-requests.md) — currency, current events, weather and maps
- [Final deployment plan](docs/deployment-plan.md) — Railway/Vercel instructions, hosted acceptance and promotion
- [Hosting operations](docs/deployment.md) — persistence, backups, recovery, rollback and troubleshooting
- [Curated catalog and access](data/curated/README.md)
- [Phase reports](docs/phase-reports/README.md)
- [Phase 1 data collection plan](docs/phase-1-data-collection-plan.md)
- [Problem statement](docs/problemStatement.md)
- [Architecture](docs/architecture.md)
- [Implementation plan](docs/implmentation-plan.md)
- [Execution playbook](docs/playbook.md)
- [Data research](docs/research.md)
- [UI/UX](docs/ui-ux.md) and [design preview](docs/design-preview.html)

Phase 6 local acceptance and deployment preparation are implemented. The Vercel
project is configured, but public end-to-end hosting remains blocked: Railway
rejected backend project creation because the account trial expired. No frontend
release has been promoted. CrewAI and paid Google Maps APIs remain excluded.

See [Phase 6 verification](docs/phase-reports/phase-6-verification.md) and
[final deployment plan](docs/deployment-plan.md) for evidence and continuation steps.
