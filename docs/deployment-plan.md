# Final deployment plan: Railway and Vercel

Deploy the persistent Python backend to Railway first, connect the Next.js frontend
on Vercel, verify a held release candidate, then promote it. Run commands from the
repository root unless a step explicitly says otherwise.

**Prepared on 20 December 2026.** Local acceptance passed with 201 Python tests and
19 browser tests. [Live API validation](phase-reports/live-api-verification.md)
covers all eight release-profile scenarios across the recorded runs and isolated
retry; it is not a fresh, single all-green run or a hosted load test. Railway project
creation was last blocked by an expired trial. The Vercel project is configured;
the Railway service/volume and hosted verification are pending. This plan does not
assume billing has been renewed or a release has been deployed.

## 1. Deployment layout

```mermaid
flowchart LR
    U[Browser] --> V[Vercel: Next.js and session proxy]
    V -->|HTTPS, service token and signed session| R[Railway: FastAPI and one worker]
    R --> D[(Persistent /data/planner.sqlite3)]
    R --> G[Groq: main and independent reviewer clients]
    R --> C[Bundled reviewed Dubai catalog]
```

| Setting | Railway backend | Vercel frontend |
| --- | --- | --- |
| Repository | `priyank-agrawal-101/m4-agentic-dev-travel-planner` | Same repository |
| Project/service | New project `m4-dubai-travel-planner`, service `dubai-planner-api` | Existing project `m4-dubai-travel-planner` |
| Root Directory in dashboard | Repository root `/` | `frontend` |
| Runtime | Python 3.13, root `Dockerfile` | Node `22.x`, Next.js |
| Build | Dockerfile with `requirements-runtime.lock` | `npm ci`, then `npm run typecheck && npm run build` |
| Start | Docker CMD `dubai-planner-server` | Vercel-managed Next.js runtime |
| Networking | Public HTTPS domain, target port `8000` | Stable HTTPS frontend origin |
| Persistence | Volume `/data`; database `/data/planner.sqlite3` | Backend holds all durable state |
| Scale | One replica, `JOB_CONCURRENCY=1`; service sleep disabled | Short proxy requests; function limit 15 seconds |
| Health | `/health`, timeout 120 seconds | Proxy `/api/v1/health` |

The graph runs on Railway independently of browser polling and Vercel requests.
`frontend/vercel.json` and `railway.json` already contain the applicable settings.
Vercel's proxy times out its upstream request after eight seconds; changing the
function limit does not extend the backend graph's 90-second active-work limit.

## 2. Prepare the release and choose origins

1. Confirm Railway allows project creation after renewal. Use the intended
   workspace; do not create a duplicate if the project already exists.
2. Use the release commit on `main` in the
   [public repository](https://github.com/priyank-agrawal-101/m4-agentic-dev-travel-planner).
   Record `git rev-parse HEAD` in the release record. Install from the lockfiles
   using [local setup instructions](../README.md#setup).
3. Recheck the release locally if the application or dependencies changed:

   ```sh
   .venv/bin/python -m pytest -q
   .venv/bin/ruff check src scripts tests
   npm --prefix frontend run contracts:check
   npm --prefix frontend run typecheck
   npm --prefix frontend run lint
   npm --prefix frontend run build
   .venv/bin/python scripts/check_phase6.py --browser
   ```

4. Install/authenticate the Railway and Vercel CLIs if using the CLI steps. On macOS
   with Homebrew and Node 22 installed:

   ```sh
   brew install railway
   npm install -g vercel
   railway login
   vercel login
   ```

   Skip installation for existing CLIs. The commands were checked against Railway
   5.81.1 and Vercel 69.1.0. Dashboard deployment is also supported below. Local browser
   verification uses Playwright's **Google Chrome** channel and needs Chrome
   installed on the machine running it.
5. Select an available **stable acceptance alias** and the final production
   hostname in Vercel's Domains settings. An acceptance name such as
   `YOUR-AVAILABLE-ACCEPTANCE-ALIAS.vercel.app` is a placeholder, not an allocated
   domain. A custom domain needs ownership and DNS configured in Vercel.

Use an acceptance alias to test before assigning the primary production domain.
Keep automatic Git-based production deployments disconnected or disabled during
this first release; otherwise a push to `main` may bypass the promotion gate.

Set these non-secret shell variables to actual values. Origins have `https://` and
no trailing slash or path; the alias command takes a bare hostname:

```sh
export TRAVEL_ACCEPTANCE_HOST='YOUR-AVAILABLE-ACCEPTANCE-ALIAS.vercel.app'
export TRAVEL_ACCEPTANCE_ORIGIN="https://${TRAVEL_ACCEPTANCE_HOST}"
export TRAVEL_PRODUCTION_ORIGIN='https://YOUR-FINAL-PRODUCTION-HOST'
```

## 3. Generate the private environment pack

The examples in `deploy/` are safe templates. The helper generates credential-filled
files under ignored `data/runtime/phase-6-hosting/manual/production/`:

```sh
.venv/bin/python scripts/prepare_deployment.py \
  --environment production \
  --frontend-origin "$TRAVEL_ACCEPTANCE_ORIGIN"
```

This first pack can report `configuration_pending` because `BACKEND_URL` is not known
yet. Its backend file is usable once the actual frontend allowlist and model key
are present. The frontend file must wait for the Railway public domain in step 4.

The helper reads the local `.env` main model configuration and reuses existing
Production service/session secrets. It explicitly configures the reviewer as an
independent client on that same provider/model/key and leaves the optional reasoner
unset. **Confirm the generated main and reviewer are both Groq
`openai/gpt-oss-120b`**, the measured release profile. A different local main model
requires explicit reconfiguration and new live evidence before release. A fresh
clone needs its own private `.env` and provider key; see `.env.example`.

| Variable | Railway | Vercel Production |
| --- | --- | --- |
| `EXECUTION_MODE` | `live` | — |
| `HOST`, `PORT` | `0.0.0.0`, `8000` | — |
| `DATASET_PATH` | `/app/data/curated` | — |
| `BACKEND_DATABASE_PATH` | `/data/planner.sqlite3` | — |
| `ALLOWED_FRONTEND_ORIGINS` | JSON array containing the exact acceptance origin | — |
| `BACKEND_URL` | — | Public Railway HTTPS origin |
| `APP_ORIGIN` | — | Exact acceptance origin |
| `BACKEND_SERVICE_TOKEN` | Private generated value | The same value |
| `SESSION_SIGNING_SECRET` | Private generated value | The same value |
| `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY` | `groq`, `openai/gpt-oss-120b`, private key | — |
| `REVIEW_LLM_PROVIDER`, `REVIEW_LLM_MODEL`, `REVIEW_LLM_API_KEY` | Same explicit profile/key; independent client | — |
| `REASONING_LLM_*` | Unset | — |
| `ENABLE_EXTERNAL_PLACE_ENRICHMENT`, `ENABLE_WEATHER` | `false`, `false` | — |
| `JOB_CONCURRENCY`, `MAX_MODEL_CALLS_PER_RUN`, `MAX_REVISIONS` | `1`, `12`, `2` | — |
| `RUN_TIMEOUT_SECONDS`, `REVIEW_TIMEOUT_SECONDS` | `90`, `30` | — |
| `ANONYMOUS_RETENTION_HOURS` | `24` | — |

Additional operational defaults are explicit in
[backend.env.example](../deploy/backend.env.example). Vercel needs exactly the four
fields in [frontend.env.example](../deploy/frontend.env.example), all server-only.
Do not add `NEXT_PUBLIC_` prefixes or provider keys there.

Generated values are single-quoted dotenv values. A dotenv import parses the quotes;
when entering an individual value in a dashboard, copy the value **without its outer
single quotes**, preserving JSON double quotes inside the allowlist. Keep the packs,
cookie evidence, databases and backups private. Regeneration preserves shared secrets
and an existing release record but rewrites both environment files.

## 4. Deploy Railway with persistent storage

### Dashboard route

1. Create an empty project, then an empty service `dubai-planner-api`.
2. Select the `production` environment. Attach a persistent volume to this service
   with mount path `/data` **before the first application start**.
3. Import `backend.env` using **Variables → Raw Editor**, save the variables, and
   check the parsed values against step 3. Keep one replica and disable service sleep.
4. Connect the public GitHub repository on `main`, with root `/`, Dockerfile
   `Dockerfile`, and Railway config `railway.json`. Ensure variables and the volume
   are ready before triggering the application deployment. Alternatively use the
   CLI upload below without a GitHub connection.
5. Wait for the build and deployment health check. In **Settings → Networking**,
   generate a public HTTPS domain targeting port `8000`.

### CLI route

From the repository root, create once:

```sh
railway whoami
railway init --name m4-dubai-travel-planner --json
railway add --service dubai-planner-api --json
railway volume --service dubai-planner-api add --mount-path /data --json
```

Select the intended workspace when prompted. For an existing project, instead use
`railway link --project YOUR_PROJECT_ID --environment production --service
dubai-planner-api`. Run `railway status` and confirm the project, environment and
service before upload. Import the backend variables through the dashboard as above.
For individual CLI imports, `railway variable set KEY --stdin --service
dubai-planner-api --environment production --skip-deploys` accepts a file containing
only that variable's value; use stdin for credentials.

```sh
railway up --service dubai-planner-api --environment production --detach
railway deployment list --service dubai-planner-api --environment production --limit 5 --json
railway logs --service dubai-planner-api --environment production --build --lines 100
railway domain --service dubai-planner-api --port 8000 --json
```

Record the project/service/volume IDs and backend deployment ID. Use the generated
**public** domain; Vercel cannot reach a private `.railway.internal` hostname.

```sh
export TRAVEL_BACKEND_ORIGIN='https://YOUR-RAILWAY-PUBLIC-HOST'
curl --fail --silent --show-error "$TRAVEL_BACKEND_ORIGIN/health"
```

Require HTTP 200, `status: "ok"`, and `execution_mode: "live"`. Also confirm the
mounted `/data` volume in Railway. The first real Linux Docker build and volume
write have not been verified locally; Docker is not installed in this workspace.
Health checks storage/worker readiness, not model-account availability.

## 5. Configure Vercel and hold a candidate

Regenerate using both real origins and validate the pack:

```sh
.venv/bin/python scripts/prepare_deployment.py \
  --environment production \
  --frontend-origin "$TRAVEL_ACCEPTANCE_ORIGIN" \
  --backend-url "$TRAVEL_BACKEND_ORIGIN"
.venv/bin/python scripts/prepare_deployment.py --environment production --check
```

Require `ready_for_manual_deployment`. This validates local configuration only;
it does not prove DNS, a remote build or provider availability.

In the existing Vercel project **m4-dubai-travel-planner**:

1. Confirm framework Next.js, Root Directory `frontend`, Node `22.x`, install
   `npm ci`, build `npm run typecheck && npm run build`, and source files outside
   the root directory disabled. Generated contracts are committed; contract checks
   run locally because their generator reads the parent `contracts/` directory.
2. In **Settings → Environment Variables**, select **Production** and import the
   four parsed `frontend.env` values. The service/session secrets are already
   configured in this account; confirm they match the pack. Keep them Sensitive.
   Update `BACKEND_URL` and `APP_ORIGIN`. Environment changes require a new deployment.
3. Link the existing project if needed, then deploy from the **repository root**:

   ```sh
   vercel link --project m4-dubai-travel-planner --yes
   vercel deploy --prod --skip-domain
   ```

   Do not run this inside `frontend/`: the linked project already applies that root.
   The CLI-held candidate uses Production variables without automatically assigning
   the primary production domain. A successful build alone is not acceptance.
4. Record the returned deployment URL and assign the acceptance alias:

   ```sh
   export TRAVEL_CANDIDATE_URL='https://YOUR-RETURNED-DEPLOYMENT-URL'
   vercel alias set "$TRAVEL_CANDIDATE_URL" "$TRAVEL_ACCEPTANCE_HOST"
   ```

Open the exact acceptance alias matching `APP_ORIGIN`. Arbitrary generated URLs
will fail write-origin checks. If Vercel Deployment Protection blocks access,
configure the intended public acceptance access or perform authenticated manual
checks. The current replay has no protection-bypass support; a login page is not a
passing replay.

## 6. Hosted acceptance and a real restart

Check the frontend proxy health separately and require live mode:

```sh
curl --fail --silent --show-error "$TRAVEL_ACCEPTANCE_ORIGIN/api/v1/health"
```

From `frontend/`, run the actual hosted browser replay:

```sh
TARGET_FRONTEND_ORIGIN="$TRAVEL_ACCEPTANCE_ORIGIN" \
  HOSTED_EVIDENCE_DIR=../data/runtime/phase-6-hosted/acceptance \
  node scripts/check-hosted.mjs
```

Require `passed:true` **and** `execution_mode:"live"` in `verification.json`.
The script's pass calculation does not enforce live mode itself. It covers the
example trip, roles/events, clarification, reload, exports, submission lookup,
session isolation, source interaction and mobile layout. The live-specific local
script `check-live-api.mjs` intentionally accepts localhost only; do not use it
against hosting.

Manually verify these additional release cases, recording run IDs and outcomes:

| Case | Required outcome |
| --- | --- |
| Fresh page, then input and submit | Empty itinerary panels stay hidden until input; submit scrolls/focuses the itinerary |
| One day / AED 1,000 | Completes within budget; no overnight hotel |
| Seven days / two adults / AED 10,000 | Completes within budget; breakfast, lunch and dinner each day |
| Missing days/budget; conflicting day counts | Clarifies; answers resume the same run |
| AED 1 impossible budget | Explicit unresolved constraint with the requested budget retained; checked draft/export if available |
| Paris request | Explicit unsupported destination |
| PDF, JSON, Markdown | Owned stored result downloads correctly without another planning call |
| Review/revision | Record a real revision when triggered; retain before/after totals and issue codes |

Pace requests and confirm sufficient provider quota. Local measurements include an
HTTP 429 failure followed by a successful isolated retry; preserve failures and label
retries instead of treating them as a clean first pass.

Record the current Railway deployment ID, then perform an actual redeploy with the
same volume and unchanged secrets:

```sh
railway deployment list --service dubai-planner-api --environment production --limit 5 --json
railway redeploy --service dubai-planner-api --environment production --yes --json
```

Wait for backend health to recover, record the new deployment ID, and run from
`frontend/` using the **same** origin and saved evidence directory:

```sh
TARGET_FRONTEND_ORIGIN="$TRAVEL_ACCEPTANCE_ORIGIN" \
  HOSTED_EVIDENCE_DIR=../data/runtime/phase-6-hosted/acceptance \
  node scripts/check-hosted.mjs --verify-restart
```

Require `passed:true` and unchanged stored result/event hashes. This verifier reads
saved sessions/results; it does not restart Railway. Separately restart during an
active run and during a paused clarification; verify eventual recovery on the same
run, retained call counts/history, and no duplicate terminal result. A completed
result surviving restart does not establish in-flight crash recovery.

A tight AED 3,400 trip may pass without revision. Do not degrade production planning
to force a demo. If a controlled resolved-revision demonstration is needed, adapt
the local fixture into a **separate, explicitly labeled test service**, with its own
origins, secrets and volume. `serve_phase5_fixture.py` is localhost-only and is not
included in the production Docker image; it cannot be deployed as-is. Record
fixture evidence separately from live evidence and keep the applicable Phase 6
revision/recovery gates open until verified.

Fill the private `release-record.json` with actual IDs, commit, URLs and evidence
paths. Existing records are preserved by the helper: add new template fields manually
when needed, and update stale counts only from recorded evidence.

## 7. Build for the final origin and promote

After acceptance and recovery gates pass, change both sides to the final production
origin. With a separate acceptance alias, this requires a new build:

```sh
.venv/bin/python scripts/prepare_deployment.py \
  --environment production \
  --frontend-origin "$TRAVEL_PRODUCTION_ORIGIN" \
  --backend-url "$TRAVEL_BACKEND_ORIGIN"
.venv/bin/python scripts/prepare_deployment.py --environment production --check
```

1. Import the updated backend allowlist in Railway and apply/redeploy it with the
   same volume. Import the updated Vercel Production `APP_ORIGIN`; keep the same
   backend URL and secrets. Check Railway health again.
2. From the repository root run `vercel deploy --prod --skip-domain`. Record the
   **new** production-origin candidate URL. Promote that deployment:

   ```sh
   vercel promote YOUR_NEW_PRODUCTION_ORIGIN_DEPLOYMENT_URL
   ```

3. Verify the final production origin immediately: live proxy health, then the
   hosted seed replay from `frontend/`, using
   `HOSTED_EVIDENCE_DIR=../data/runtime/phase-6-hosted/production` and
   `TARGET_FRONTEND_ORIGIN="$TRAVEL_PRODUCTION_ORIGIN"`. Confirm planning, reload,
   clarification, exports and session isolation. Cookies are host scoped, so this
   starts fresh anonymous sessions.
4. Record final URL, deployment, final-origin evidence and UTC verification time.
   Set `hosted_checks_passed` only after the required acceptance/recovery evidence
   passes; set `promoted` after promotion occurs, and `production_verified` only
   after final-origin checks pass. Announce the public URL after that verification.

The final origin cannot be fully tested before its domain is assigned. The acceptance
candidate establishes functionality first; the final build changes origins and gets
an immediate post-promotion check. Do not promote a Preview-secret or acceptance-origin
build as the final release. If acceptance already used the final production origin,
the verified Production candidate can be promoted directly and rechecked.

## 8. Preview environments and future releases

Use a separate Railway `preview` environment/service and **its own `/data` volume**,
a stable preview frontend alias, and separate service/session secrets. Generate with
`--environment preview --frontend-origin https://YOUR-PREVIEW-HOST --backend-url
https://YOUR-PREVIEW-BACKEND-HOST`; validate with `--environment preview --check`.
Import the frontend file into Vercel **Preview**, deploy without `--prod`, and assign
its stable alias. Configure the preview backend allowlist to that same exact origin.
Do not route Preview to the production database or reuse Production secrets.

Before enabling Git auto-deploys for later releases, establish a release process
that holds production domain assignment until acceptance, records frontend/backend
commit compatibility, and preserves a last verified deployment for rollback.
See [hosting operations](deployment.md) for backups, retention, recovery and rollback.

## Release checklist

- [ ] Railway billing permits deployment; actual Linux build and `/data` volume are healthy.
- [ ] One replica/worker; exact origins, matching secrets and explicit live model profile confirmed.
- [ ] Held Vercel candidate builds and hosted live acceptance passes with recorded evidence.
- [ ] Completed/paused runs survive actual backend restart; in-flight recovery and revision evidence recorded.
- [ ] Final-origin build promoted; production live smoke/replay passes and public URL recorded.
- [ ] Backup and compatible rollback procedures ready; Phase 6 status updated from actual evidence.

## Related files

- [Manual operator checklist](../deploy/MANUAL-DEPLOYMENT.md)
- [Hosting operations and troubleshooting](deployment.md)
- [Release record template](../deploy/release-record.example.json)
- [Local testing](local-testing.md) and [live API testing](live-api-testing.md)
- [Phase 6 implementation tasks](implmentation-plan.md#10-p6--acceptance-hosting-and-handoff)
