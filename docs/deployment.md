# Hosting operations

Follow the [final Railway and Vercel deployment plan](deployment-plan.md) for initial
setup, variables, acceptance and promotion. This guide covers the running service.
Actual hosted verification remains pending; local acceptance and live model results
are documented in [Phase 6 evidence](phase-reports/phase-6-verification.md) and
[live API verification](phase-reports/live-api-verification.md).

## Readiness and runtime

Keep one Python 3.13 Railway replica with one managed worker, a persistent `/data`
volume, and service sleep disabled. Jobs, submissions, events, pinned catalogs and
LangGraph checkpoints share `/data/planner.sqlite3`. Vercel holds the frontend and
short authenticated proxy, with no database or model keys.

`GET /health` checks the worker, reads the database and attempts a rolled-back write
transaction. A read-only volume returns 503 even when old results can still be read.
Startup validates secrets and catalog integrity. Require `execution_mode: "live"`
on the backend and `/api/v1/health` through Vercel. Readiness does not call a model;
verify account capacity with an actual trip. Do not print raw environment values in
logs or publish cookie/reference evidence.

## Database versions and retention

`JobStore` initializes schema version 1 through idempotent DDL and
`PRAGMA user_version=1`. Existing version 1 databases are reused; unsupported future
versions fail closed. There is no Phase 6 schema migration. LangGraph creates its
checkpoint tables on first use. Future migrations must preserve runs, submissions,
pinned catalogs and checkpoint compatibility; back up and rehearse first.

The worker cleans expired anonymous runs every hour using
`ANONYMOUS_RETENTION_HOURS` (24 by default), including submissions, events,
checkpoints and unreferenced catalogs. An active valid lease is protected. Cleanup
is logical deletion; manage backup retention separately.

## Consistent backup and restore

SQLite uses WAL. Use `sqlite3.Connection.backup`; copying only the live `.sqlite3`
file can miss committed WAL changes. Through a Railway shell connected to the
correct service/environment, create a uniquely named snapshot, for example:

```sh
railway ssh --service dubai-planner-api --environment production
```

Then, **inside the Railway container**:

```sh
python - <<'PYTHON'
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

os.umask(0o077)
destination = Path('/data/backups')
destination.mkdir(mode=0o700, exist_ok=True)
stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
backup = destination / f'planner-{stamp}.sqlite3'
with sqlite3.connect('/data/planner.sqlite3') as source:
    with sqlite3.connect(backup) as target:
        source.backup(target)
with sqlite3.connect(backup) as check:
    assert check.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
print(backup)
PYTHON
```

Download that snapshot off the active volume using Railway's volume browser, or
from the local machine with the same linked service/environment:

```sh
mkdir -p data/runtime/backups
railway volume --service dubai-planner-api --environment production files download \
  /backups/YOUR-SNAPSHOT.sqlite3 data/runtime/backups/YOUR-SNAPSHOT.sqlite3
```

Volume-browser paths are relative to the volume root, so `/backups` corresponds to
container `/data/backups`. Keep an access-controlled off-volume copy; an on-volume
snapshot alone does not protect against volume loss. Record the snapshot time,
release commit and schema/checkpoint versions. Backups contain private trip data.

Restore while the application service is stopped. Restore jobs and checkpoints
from the same snapshot together; remove stale WAL/SHM sidecars only while no process
has the database open. Retain the service/session secrets when preserving browser
sessions. Restart and verify owned reads, submission lookup and clarification resume
before reopening traffic. Never restore over a running database.

## Recovery and hosted acceptance

Queued work survives restart. Expired leases are reclaimed with fenced writes;
checkpoints and counted calls are reused, and terminal checkpoints reconcile without
generating a second result. Preserve the database, pinned catalogs and secrets.
Provider quota/account failures produce explicit failed outcomes while retaining
available checked drafts; an HTTP read error must not trigger another start.

The [hosted acceptance steps](deployment-plan.md#6-hosted-acceptance-and-a-real-restart)
require a real Railway restart and recorded before/after deployment IDs. The replay's
`--verify-restart` only reads saved sessions and compares hashes. In-flight recovery,
paused clarification and revision evidence need separate checks.

## Rollback

Record a last verified backend commit/image, a verified **production-origin** Vercel
deployment, and a compatible database backup before each release. Preserve the same
volume and secret pair during compatible rollbacks. Never downgrade across an
incompatible database/checkpoint format.

For a Railway service connected to GitHub, select a known-good deployment in the
dashboard, or deploy its known-good commit explicitly:

```sh
railway redeploy --service dubai-planner-api --environment production \
  --commit YOUR_LAST_GOOD_COMMIT_SHA --yes --json
```

A plain `railway redeploy` redeploys the latest existing image; it is not rollback.
For a CLI-upload service without a connected repository, create an isolated checkout
of the known-good commit and upload it with explicit project/service/environment:

```sh
git worktree add --detach ../travel-planner-rollback YOUR_LAST_GOOD_COMMIT_SHA
cd ../travel-planner-rollback
railway up --project YOUR_PROJECT_ID --service dubai-planner-api \
  --environment production --detach
```

Confirm runtime variables and the existing volume still match the known-good code.
For Vercel, use `vercel rollback YOUR_LAST_VERIFIED_PRODUCTION_DEPLOYMENT_URL` from
the linked repository root. The previous deployment must have the correct production
`APP_ORIGIN`, backend URL and compatible secrets. An acceptance-origin or Preview
build is not a production rollback target. On the first release there may be no
verified production deployment to restore; recover the held candidate/backend before
announcing the app. Verify live health and the production workflow after rollback.

## Troubleshooting

| Symptom | Check and action |
| --- | --- |
| Railway trial-expired rejection | Activate the intended plan, then resume project creation; local tests remain usable |
| Backend build fails | Inspect Railway build logs; use root Dockerfile and runtime lockfile |
| `/health` returns 503 | Check running worker, `/data` attachment/write access and database path |
| Vercel 502 or backend unreachable | Use the public Railway HTTPS origin and target port 8000; check backend health |
| Writes return 403 | Match browser origin, Vercel `APP_ORIGIN` and Railway exact allowlist; use the configured stable alias |
| Authentication/session failures | Match the shared secret pair; a rotated signing secret invalidates anonymous cookies |
| Deployment shows login page | Resolve Vercel Deployment Protection for intended access; replay has no bypass support |
| Groq 429 or provider failure | Check account quota, pace requests, record the failed run and label a later retry |
| Old runs disappear after deploy | Verify the same `/data` volume and database; distinguish expiry from storage loss |
| Frontend variables updated but behavior unchanged | Redeploy Vercel; existing builds do not receive new environment values |
