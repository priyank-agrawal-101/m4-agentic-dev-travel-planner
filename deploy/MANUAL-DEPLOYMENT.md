# Manual deployment after Railway renewal

Local acceptance is complete. No backend is hosted and no frontend release has been
promoted. This checklist prepares the existing Vercel project and a new persistent
Railway backend; it does not assume the trial has already been renewed.

## 1. Prepared files

From the project root, these private packs already exist:

- `data/runtime/phase-6-hosting/manual/production/backend.env`
- `data/runtime/phase-6-hosting/manual/production/frontend.env`
- `data/runtime/phase-6-hosting/manual/production/release-record.json`
- `data/runtime/phase-6-hosting/manual/preview/` with the same files and separate secrets.

Backend files contain the configured model key and the matching service/session
secrets. Frontend files contain only four server variables. Each private file has
mode 0600 and is excluded from Git, Docker and Vercel uploads. Production/Preview
secrets already configured in Vercel were reused. Keep the packs private.

Only the frontend/backend origins remain placeholders. Do not deploy a pack until
they are replaced. Regenerate with the actual origins after creating the services:

```sh
.venv/bin/python scripts/prepare_deployment.py \
  --frontend-origin https://YOUR-FRONTEND-ORIGIN \
  --backend-url https://YOUR-BACKEND-ORIGIN
.venv/bin/python scripts/prepare_deployment.py --check
```

`--check` must report `ready_for_manual_deployment`. It validates typed backend
settings, matching secrets, exact origins, persistent storage and disabled optional
data. It contacts no provider. Generation rewrites the generated env files, preserves
shared secrets and leaves an existing release record intact. For Preview, use
`--environment preview` with its own two origins and persistent backend environment.

## 2. Create the Railway backend

After renewing Railway, in its dashboard create an **empty project**, then an empty
service named `dubai-planner-api`. Attach a persistent volume at `/data`. Keep one
replica, one worker, and no service sleep/serverless setting that suspends job work.

For CLI creation instead, from this project root:

```sh
railway whoami
railway init --name m4-dubai-travel-planner --workspace 8517a30d-c548-4823-b23c-b0892adeed44 --json
railway add --service dubai-planner-api --json
railway volume --service dubai-planner-api add --mount-path /data --json
```

If the project/service already exists, use `railway link` and select it; do not create
it again. Check the linked project before upload with `railway status`.

Choose a stable frontend HTTPS origin first. For acceptance before assigning the
main production domain, use an available alias such as
`m4-dubai-travel-planner-acceptance.vercel.app`. The alias must be available in your
Vercel account. Regenerate the pack with that exact origin. Until the backend domain
exists, the frontend `BACKEND_URL` may stay a placeholder; the backend file itself
needs only the final frontend allowlist and its private values.

In the Railway service **Variables → Raw Editor**, import the matching `backend.env`.
Confirm `BACKEND_DATABASE_PATH=/data/planner.sqlite3`, `DATASET_PATH=/app/data/curated`,
`HOST=0.0.0.0`, `PORT=8000`, `EXECUTION_MODE=live`, and the exact frontend allowlist.
Optional reasoner/enrichment/weather remain disabled; the reviewer is a separate
client explicitly configured on the main provider.

Upload the project from this directory:

```sh
railway up --service dubai-planner-api --detach
railway deployment list --service dubai-planner-api --limit 5 --json
railway logs --service dubai-planner-api --build --lines 100
railway domain --service dubai-planner-api --port 8000 --json
```

The root `Dockerfile` and `railway.json` supply the build, start and health settings.
If using GitHub instead, set the backend root to this project's directory containing
both files. The public repository is
`priyank-agrawal-101/m4-agentic-dev-travel-planner`; use the repository root for the
backend and `frontend/` for Vercel. CLI upload also works without a GitHub connection.

In Railway **Settings → Networking**, the generated public domain must target port
8000. Check `https://YOUR-BACKEND-ORIGIN/health`: expect HTTP 200,
`status: "ok"`, `execution_mode: "live"`. The first real Linux build, writable volume
and job execution must be verified here; local checks do not establish them.

## 3. Connect Vercel

The existing project is **m4-dubai-travel-planner**. Its root is `frontend/`, Node is
22.x, install is `npm ci`, and build is `npm run typecheck && npm run build`.
The workspace is linked at the project root. Use `vercel` or `npx vercel` if needed.

Now regenerate the Production pack using the real Railway HTTPS domain and the exact
stable frontend origin, then run `--check`. Import `frontend.env` in Vercel **Project
Settings → Environment Variables**, selecting **Production**. Service/session secrets
are already present: their values must match the generated file. Add/update only
`BACKEND_URL` and `APP_ORIGIN` if the matching sensitive secrets already exist.
No model credentials belong in Vercel.

For a release candidate, deploy from the project root:

```sh
vercel deploy --prod --skip-domain
```

Copy the resulting deployment URL. If using a separate acceptance alias, assign it
manually without assigning the primary production domain:

```sh
vercel alias set YOUR_DEPLOYMENT_URL YOUR-ACCEPTANCE-ALIAS.vercel.app
```

Open the **exact alias matching `APP_ORIGIN`**, not an arbitrary generated deployment
URL. Writes from another origin will correctly be denied. If Deployment Protection
blocks the browser, use your Vercel-authenticated browser or configure access for
your acceptance deployment before running automated checks.

## 4. Verify, restart, and record

From `frontend/`, using the configured frontend origin:

```sh
TARGET_FRONTEND_ORIGIN=https://YOUR-FRONTEND-ORIGIN node scripts/check-hosted.mjs
```

It must report `passed:true`. It verifies starts, status/events, five roles,
clarification, refresh, PDF/JSON/Markdown exports, submission lookup, session isolation,
keyboard/source interaction and mobile layout. Record the actual URLs, IDs and
artifact locations in the private `release-record.json`.

Restart the backend without replacing its volume:

```sh
railway deployment list --service dubai-planner-api --limit 5 --json
railway redeploy --service dubai-planner-api --yes --json
```

Record the old and new deployment IDs. Wait for `/health` to recover. From the same
`frontend/` directory and origin, with the saved browser-reference file still present:

```sh
TARGET_FRONTEND_ORIGIN=https://YOUR-FRONTEND-ORIGIN node scripts/check-hosted.mjs --verify-restart
```

It must report `passed:true` and identical stored result/event hashes. The verifier
does not restart the service itself. Also verify in-flight recovery and a controlled
hosted revision demo before marking P6-06 complete; see
[hosting operations](../docs/deployment.md#hosted-acceptance-and-restart). A production
request is never deliberately made worse to force a revision.

## 5. Promote when ready

If acceptance used the final production origin, promote the verified candidate with
`vercel promote YOUR_DEPLOYMENT_URL`.

If acceptance used a separate alias, update both the backend allowlist and Vercel
`APP_ORIGIN` to the final production origin, regenerate/check the pack, and rebuild
with `vercel deploy --prod --skip-domain`. Promote that new deployment, then repeat
hosted seed/smoke verification on the final production origin. Session cookies are
host scoped, so the final origin starts a new anonymous session.

Fill `release-record.json` with actual evidence. Set `hosted_checks_passed` and
`promoted` only after their corresponding checks/actions succeed. Keep Phase 6 hosted
verification pending until those facts are recorded. For backup, migrations, cleanup
and rollback, use [deployment.md](../docs/deployment.md).

## Local testing while hosting is pending

See [local-testing.md](../docs/local-testing.md). Railway renewal is not needed for
local fixture or configured-AI testing.
