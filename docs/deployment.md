# Hosting and operations

Phase 6 is accepted locally. The Vercel project is configured, but public end-to-end
hosting is pending. On 20 December 2026 Railway rejected creation of the dedicated
backend project: **“Your trial has expired. Please select a plan to continue using
Railway.”** No backend service or volume was created, and no frontend deployment
was promoted. Activating Railway billing or supplying another persistent Python
host is the remaining infrastructure dependency. The user explicitly chose to leave
hosted verification pending and complete local acceptance/deployment preparation.

## Manual handoff

Follow [MANUAL-DEPLOYMENT.md](../deploy/MANUAL-DEPLOYMENT.md) for dashboard/CLI steps.
Private matching Production/Preview environment packs are already generated under
`data/runtime/phase-6-hosting/manual/`. Exact URLs remain placeholders; use
`scripts/prepare_deployment.py --frontend-origin URL --backend-url URL`, then
`--check`, before importing. The helper contacts no provider and preserves the
existing shared secrets. [Local testing](local-testing.md) works while hosting is pending.

## Deployment layout

Run one Python 3.13 service with one managed worker and a persistent `/data` volume.
The Docker image includes the reviewed catalog and exact runtime dependency closure
from `requirements-runtime.lock`. `HOST=0.0.0.0` and Railway's `PORT` are honored.
SQLite jobs, submissions, event history, pinned catalogs and LangGraph checkpoints
share `/data/planner.sqlite3`. Never scale this configuration beyond one replica or
use an ephemeral filesystem for that path.

Vercel runs only Next.js and the short session proxy. The account's existing project
is **m4-dubai-travel-planner**, ID `prj_moPqnLUelfhosz7iOPLaQWX5nD1G`, with root
`frontend/`, Node `22.x`, `npm ci`, and `npm run typecheck && npm run build`.
Deploy from the repository root because the linked project already selects
`frontend/`. The root `.vercelignore` excludes backend code, runtime data, local
secrets and build caches. A CLI dry run verified the application source and generated
DTOs are included and private files excluded. `frontend/vercel.json` limits proxy
functions to 15 seconds; the upstream request itself has an eight-second timeout.
The Python job continues independently of either request.

Production and Preview have independent sensitive `BACKEND_SERVICE_TOKEN` and
`SESSION_SIGNING_SECRET` values configured in Vercel. Their corresponding private
local files are `data/runtime/phase-6-hosting/production-secrets.json` and
`preview-secrets.json`, created with mode 0600. Keep these files private. Backend
URLs and exact frontend origins must be set when the services exist. Local developer
credentials and `.env` were preserved.

## Railway setup after billing is available

The account is authenticated. From the project root:

```sh
railway init --name m4-dubai-travel-planner --workspace 8517a30d-c548-4823-b23c-b0892adeed44 --json
railway add --service dubai-planner-api --json
railway volume --service dubai-planner-api add --mount-path /data --json
```

Set the variables listed in [backend.env.example](../deploy/backend.env.example)
on this service before uploading. Copy the two shared secrets from the private
Production file. Supply the already configured main model key as `LLM_API_KEY` and,
explicitly, as `REVIEW_LLM_API_KEY` for an independent reviewer client. The measured
release profile uses Groq `openai/gpt-oss-120b` for both independent clients and leaves
all `REASONING_LLM_*` fields unset. Keep optional enrichment and weather disabled.
Do not copy any model keys to Vercel.

Use `railway variable set KEY --stdin --service dubai-planner-api --skip-deploys`
with a private input file for secret values. Avoid printing `railway variable list`
output: it includes raw credentials. Set `ALLOWED_FRONTEND_ORIGINS` to the exact
chosen HTTPS frontend origin, not a wildcard. Check that the volume is mounted at
`/data` and the database path matches it, then deploy:

```sh
railway up --service dubai-planner-api --detach
railway deployment list --service dubai-planner-api --limit 5 --json
railway logs --service dubai-planner-api --build --lines 100
railway domain --service dubai-planner-api --port 8000 --json
```

Wait for healthy deployment status and check the generated HTTPS domain's `/health`.
`railway.json` configures a single replica, health check and bounded restart policy.
The image has not been built on Railway or locally with Docker in this workspace;
Docker is not installed. Validate the actual Linux build and mounted-volume access
at this step.

## Vercel connection and promotion

Set Production `BACKEND_URL` to the generated backend HTTPS origin and `APP_ORIGIN`
to the intended stable frontend HTTPS origin. The stable alias name must be checked
when Vercel creates the deployment. The backend must allow that same exact origin.
These two URL values can use `vercel env add NAME --environment production --value
VALUE --force`; use the authenticated Vercel CLI (`npx vercel` on a new installation).
The workspace is already linked to this project.

For Preview, create a separate backend environment and volume and use the Preview
secrets. Set its backend URL and a stable preview frontend origin explicitly. Add
only that origin to the preview backend's allowlist. A random deployment URL will
fail origin checks unless it is explicitly configured on both sides; prefer a
stable preview alias. Do not point previews at production storage or reuse production
session secrets. No preview backend exists yet.

Deploy from the project root. Hold domain promotion until the checks below pass:

```sh
vercel deploy --prod --skip-domain
```

Configure/visit the intended alias for testing, or explicitly set the generated
URL as `APP_ORIGIN` and allow it on the backend for the acceptance deployment.
Rebuild if environment values change. Once hosted acceptance passes, use
`vercel promote DEPLOYMENT_URL` and verify the stable production origin again.
A deployment can build successfully while the backend is unavailable; that is
frontend build evidence only.

## Hosted acceptance and restart

The replay script exercises actual UI starts, status/events, five roles,
clarification across refresh, PDF/JSON/Markdown exports, submission lookup, cookie attributes,
keyboard/source interactions, mobile overflow and cross-session denial including
resume. It saves private cookie/reference state only under ignored `data/runtime/`.
Run from `frontend/`:

```sh
TARGET_FRONTEND_ORIGIN=https://YOUR_FRONTEND_ORIGIN node scripts/check-hosted.mjs
```

After seed verification passes, record the deployment IDs and restart the backend
without replacing its volume:

```sh
railway redeploy --service dubai-planner-api --yes --json
railway deployment list --service dubai-planner-api --limit 5 --json
```

Wait for `/health` to return 200 and rerun from `frontend/` with the same origin and
saved evidence directory:

```sh
TARGET_FRONTEND_ORIGIN=https://YOUR_FRONTEND_ORIGIN node scripts/check-hosted.mjs --verify-restart
```

This read-only verification compares stored result/event hashes and resolves the
original submission IDs using the original browser sessions. It does not itself
restart a service; the recorded Railway deployment IDs establish that step.
Local rehearsal passed before and after a real process restart, with identical
results/events for two owned runs. It remains local fixture evidence.

The real budget-revision scenario is reproducible with `scripts/check_phase6.py`
and the browser fixture suite at AED 3,400. Production does not deliberately worsen
initial drafts. For a hosted revision demonstration, use an isolated fixture
backend with the controlled revision client from `scripts/serve_phase5_fixture.py`,
allow the exact hosted origin and mount its database persistently; label the demo
as fixture mode. Keep the configured-AI demo and controlled revision evidence
separate. Hosted fixture revision and in-flight crash recovery remain unverified.

## Readiness, database versions, retention and recovery

`GET /health` checks the running worker, reads the database and attempts a rolled-back
write transaction. A read-only volume returns 503 even if old runs can still be
read. Startup validates service secrets and catalog integrity before starting the
worker. Readiness does not call a model provider; provider quotas are evaluated by
an actual request.

`JobStore` initializes schema version 1 through idempotent DDL and
`PRAGMA user_version=1`. Existing version 1 databases are reused; unsupported future
versions fail closed. There is no schema change in Phase 6, so no new migration is
needed. LangGraph creates its checkpoint tables on first use. Future migrations
must preserve runs, submissions, pinned catalogs and checkpoint compatibility;
back up first and rehearse migration/recovery against the backup before deploying.

SQLite uses WAL. Take a consistent backup with Python's `sqlite3.Connection.backup`
API; copying only the live `.sqlite3` file can omit WAL changes. Store backups outside
the active volume and restrict access because they contain private trip data.
Restore with the service stopped; restore jobs and checkpoints together, retain
the shared signing secret when keeping browser sessions, and verify owned result
reads plus clarification resume before reopening traffic.

The worker cleans expired anonymous runs every hour using
`ANONYMOUS_RETENTION_HOURS` (24 by default), including submissions, events,
checkpoint writes and unreferenced catalog snapshots. An active valid lease is
protected. Cleanup is logical deletion; SQLite/WAL files and external backups do
not imply immediate forensic erasure. Manage backup retention separately.

Queued jobs survive restart. Expired leases are reclaimed with fenced writes;
checkpoints and counted model calls are reused, and terminal checkpoints reconcile
without generating a second result. Keep the same database, dataset snapshots and
service/session secrets. During recovery the UI keeps its brief and previous result;
read errors do not authorize a new start. Model account failures and quota errors
produce explicit failed outcomes while preserving available checked drafts.

Rollback to a prior compatible image using the same volume. Never downgrade across
an incompatible database/checkpoint format. Session-secret rotation invalidates
existing anonymous cookies; coordinate it with the retention/recovery policy.
