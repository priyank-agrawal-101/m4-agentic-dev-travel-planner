# Dubai, at your pace — Frontend

Phase 5 implements the responsive Next.js application against the durable Phase 4
backend. It preserves the warm sand/teal design, original SVG, full-width trip brief,
day timelines, budget/stay summaries, evidence dialogs, review and revisions.

Node 22 is tested. Dependencies are pinned in `package.json` and `package-lock.json`:
Next.js 16.5.3, React 19.3.1, TypeScript 5.9.3, CSS Modules, OpenAPI TypeScript 7.13.0
and Playwright 1.66.1. TypeScript 5 satisfies the generator's peer requirement.

## Local setup

From `frontend/`:

```sh
npm ci
npm run dev -- --port 3000
```

The private `.env.local` is already configured in this workspace. For a fresh
installation, copy `.env.example` and set `BACKEND_URL`, `APP_ORIGIN`,
`BACKEND_SERVICE_TOKEN` and `SESSION_SIGNING_SECRET`. Copy only the two server
secrets from the backend; no LLM credential belongs in the frontend.

Start the backend from the project root in another terminal:

```sh
# Explicit fixture mode uses no live providers.
EXECUTION_MODE=fixture .venv/bin/dubai-planner-server --port 8000
```

Use `EXECUTION_MODE=live` for configured AI providers. The UI reads backend health
and labels fixture mode. The example button fills the form without submitting.
Fixture mode needs structured essentials or clarification; it does not infer
duration/budget from natural-language text.

Production build locally:

```sh
npm run build
npm run start -- --port 3000
```

## Proxy and sessions

The browser uses `/api/v1/...`. Route handlers accept only the specified health,
start, submission, status, events, clarification, result and export paths. They
validate UUIDs, query keys, idempotency keys, JSON schemas, origins and size limits.
They forward only generated backend identity headers and short requests; they do
not load a catalog, open SQLite, run Python or read model credentials.

An anonymous signed HttpOnly, SameSite=Lax cookie identifies the application
session. Cookies are Secure for HTTPS origins; local HTTP is allowed only for
loopback development. Cookie and proxy signatures use separate message formats.
The server signs canonical session UUID/timestamps for the backend. Browser-supplied
identity/service headers are discarded. Private proxy responses are uncached.

`APP_ORIGIN` must match the browser's exact origin and an allowed backend origin.
Use HTTPS for hosted origins. Both secrets remain server-only; never add them to
`NEXT_PUBLIC_*`. The backend independently authorizes every private read/write.

## State and recovery

A fresh page shows the trip form without the empty itinerary/budget panels or
reserved itinerary space. Those panels appear after any nonblank input, an interest
selection, or Use example. Clearing the draft hides them again when there is no
active plan or stored result. Active planning and refresh recovery remain visible.

Submitting a valid trip brief scrolls to the planning/itinerary region and moves
keyboard focus there. The region remains stable while planning becomes a result.
Scrolling is smooth unless the browser requests reduced motion. Validation errors
stay with the form.

The UI handles editing, submitting, queued, running, clarification, completed,
unresolved, unsupported and failed outcomes. Polling uses actual backend stages,
events and elapsed time; it backs off on errors and polls less in hidden tabs.
The browser never calculates another authoritative itinerary or budget.

Only run/submission references go into same-tab session storage. Requests, credentials,
costs, results and provider details are not persisted in browser storage. Start
retries keep the original in-memory submission/body; uncertain starts are resolved
through submission lookup before a retry. After refresh without that body, the UI
requires lookup or a deliberate new request. Status reads and day navigation never
generate. Clarification reuses the existing run and version with an idempotent write.

The current draft and previously visible plan survive read failures. A new request
keeps the old result labeled until the new stored result arrives. JSON/Markdown
downloads use the backend export endpoint. Unsupported constraints, missing
evidence and estimates remain visible. Leaving a view does not cancel a backend job.

## Contracts and checks

Python DTOs and actual FastAPI OpenAPI own the contract. Generated files under
`src/lib/generated` contain TypeScript DTOs and JSON schemas. Ajv validates request/
response shapes at runtime. Do not edit generated files or copy another DTO model.

```sh
npm run contracts
npm run contracts:check
npm run typecheck
npm run lint
npm run build
npm test
```

Regenerate the backend contract first when Python handlers/DTOs change. Browser
tests launch isolated fake backend/frontend servers on 8015/3055 and Chrome. Install
Chrome with `npx playwright install chrome` if unavailable. They cover real fixture
revision, clarification, lost responses, recovery, errors, exports, sessions,
keyboard dialogs/tabs, reduced motion, missing evidence, long names and layouts at
390/768/1280/1440px. Adverse unsupported/failed responses are controlled test fixtures.

`node scripts/check-live.mjs` performs one browser-to-AI request only when the local
frontend and explicit live backend are already running. It stores its actual
outcome and events separately from fake browser checks.

Verification and screenshots are under `../data/runtime/phase-5-browser`; the
integrated live evidence is under `../data/runtime/phase-5-live`.
Hosting and hosted persistence remain Phase 6 work.


## Phase 6 hosting

The Vercel project is configured for this directory, Node 22, `npm ci`, and
`npm run typecheck && npm run build`. Deploy from the project root with the existing
Vercel link and `frontend/` project root. The backend must run separately on persistent
storage. Separate sensitive Production/Preview service/session secrets are configured;
backend URL/origin settings and actual deployment await Railway billing.

`vercel.json` gives the proxy a 15-second function limit; each backend request times
out after eight seconds. Only starts/resume enqueue work. See the
[final deployment plan](../docs/deployment-plan.md) for exact origin/preview isolation
and promotion, and [operations](../docs/deployment.md) for backup and rollback.

After a configured deployment, run the real browser/proxy acceptance, then repeat
read-only verification after restarting the backend with its volume intact:

```sh
TARGET_FRONTEND_ORIGIN=https://YOUR_FRONTEND_ORIGIN node scripts/check-hosted.mjs
TARGET_FRONTEND_ORIGIN=https://YOUR_FRONTEND_ORIGIN node scripts/check-hosted.mjs --verify-restart
```

The script saves private browser cookie/reference state in ignored `data/runtime/`.
It does not restart the service itself. Both steps passed against owned localhost
fixture servers; actual hosted persistence remains unverified. See
[Phase 6 evidence](../docs/phase-reports/phase-6-verification.md).

## PDF itinerary download

Stored plans offer **Download PDF**, JSON and Markdown. PDF is generated by the
backend from the same stored result and includes itinerary/transport, AED budget,
stay, review/revisions, assumptions and sources. Unresolved/failed stored results
keep their actual status. The signed proxy preserves binary bytes and session
ownership; exporting does not start a model run.

Future currency, current-events search, weather/temperature and map requests are
tracked in [feature-requests.md](../docs/feature-requests.md).
