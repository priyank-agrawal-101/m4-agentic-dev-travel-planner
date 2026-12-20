# Local live AI API evaluation

This is an opt-in real-provider evaluation through the production-built Next.js UI,
signed proxy, durable FastAPI worker and LangGraph roles. It uses localhost ports
3066/8026 and a separate persistent SQLite test database. Your regular fixture app
on 3000/8000 and original private configuration can stay unchanged.

## Profiles

- `original`: main/reasoning/reviewer settings from the project's private `.env`.
- `release`: explicitly configure independent main and reviewer clients on the main
  provider; leave the optional dedicated reasoner disabled. This matches the proposed
  deployment profile and preserves `.env`.

Both profiles make real model calls. The current main provider is Groq. Original
OpenRouter reasoning/reviewer availability is evaluated separately; an optional
reasoner fallback is recorded rather than hidden. The catalog remains the reviewed
local dataset. These checks do not implement live prices, events, weather or maps.

## Run the isolated backend and frontend

The project's existing backend/frontend shared secrets must match. Start from the
project root in Terminal 1:

```sh
.venv/bin/python scripts/serve_live_acceptance.py \
  --profile release --directory data/runtime/live-api-validation/release
```

In Terminal 2, from `frontend/`, build if necessary and start the isolated frontend.
Existing `.env.local` supplies the two server-only shared secrets:

```sh
npm run build
BACKEND_URL=http://127.0.0.1:8026 APP_ORIGIN=http://localhost:3066 npm run start -- --port 3066
```

Visit **http://localhost:3066**. The badge must read **AI planning**. The backend
`/health` must report `execution_mode: "live"`. Keep credentials in private files;
the profile metadata and logs do not contain them.

## Evaluate the full core flow

From `frontend/` in Terminal 3:

```sh
LIVE_FRONTEND_ORIGIN=http://localhost:3066 \
LIVE_EVIDENCE_DIR=../data/runtime/live-api-validation/release \
LIVE_PHASE=core node scripts/check-live-api.mjs
```

This submits four-day, one-day and seven-day natural-language requests and verifies
requirements, three meals per day, costs/budget, source evidence, unique attractions,
five roles, exports, duplicate starts, refresh and session isolation. It then pauses
an actual request missing budget/duration. Twenty-second gaps between cases limit
burst traffic; the backend also enforces 12 calls per run, two revisions and a
90-second active deadline. Quotas can still fail a run and are recorded honestly.

After core evaluation finishes, stop/restart only Terminal 1 with the same command
and database. Then run from `frontend/`:

```sh
LIVE_FRONTEND_ORIGIN=http://localhost:3066 \
LIVE_EVIDENCE_DIR=../data/runtime/live-api-validation/release \
LIVE_PHASE=resume node scripts/check-live-api.mjs
```

This compares the stored completed results/events after restart, resumes the same
clarification through the UI, and tests conflicting explicit fields, an impossible
budget and an unsupported destination. It verifies duplicate resume handling too.
It expects impossible constraints to remain unresolved and unsupported requests to
retain their scope error, rather than treating those outcomes as successful plans.

## Original-profile smoke test and targeted reruns

Use an `original` backend with its own directory, then run:

```sh
LIVE_FRONTEND_ORIGIN=http://localhost:3066 \
LIVE_EVIDENCE_DIR=../data/runtime/live-api-validation/original \
LIVE_PHASE=smoke node scripts/check-live-api.mjs
```

Do not switch backend profiles while an evaluation is running. For an observed
failed case, diagnose the failure first, retain its evidence and run only that case
with `LIVE_CASE=baseline`, `one-day`, `seven-day`, `conflict`, `impossible` or
`unsupported` or `tight-budget`. A rerun overwrites that case's current output, so use a separate
`LIVE_EVIDENCE_DIR` when preserving an earlier failure. Use `LIVE_CASE_GAP_MS` to set
a gap from 0 to 60000 ms; a smaller gap is not a throughput guarantee.

## Evidence and limits

Private result/event JSON, PDFs, browser session references, profile metadata and
SQLite are under ignored `data/runtime/live-api-validation/`. Cookie/session files
must stay private. Summaries record final status, latency, revisions, fallbacks,
blocking issues and observable checks. Local SQLite call counters establish actual
model-call counts across the restart; exported/read results do not call a model.

The full report is stored in [live-api-verification.md](phase-reports/live-api-verification.md).
This is local real-provider acceptance. Hosted Linux builds, mounted-volume behavior,
production origins and provider capacity still require deployment verification.
