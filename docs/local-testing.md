# Test the app locally

This workspace already has the Python virtual environment, frontend dependencies,
backend `.env`, and matching frontend `.env.local`. Railway is not needed.

## Open the app without live model calls

In Terminal 1:

```sh
cd "/Users/priyank/Downloads/Priyank Explore/m4-agentic-dev-travel-planner"
EXECUTION_MODE=fixture .venv/bin/dubai-planner-server --port 8000
```

In Terminal 2:

```sh
cd "/Users/priyank/Downloads/Priyank Explore/m4-agentic-dev-travel-planner/frontend"
npm run dev -- --port 3000
```

Open **http://localhost:3000**. Use `localhost`, since this is the configured browser
origin. Click **Use example**, then **Plan my trip**. The UI should show **Fixture
mode** and a checked four-day itinerary. You can select days, inspect sources, download
PDF or export JSON/Markdown and refresh without starting another plan.

To test clarification, clear the Days and Total trip budget fields, enter a request
such as “A cultural trip to Dubai”, and submit. Supply the missing values when asked;
the same run should continue. Fixture mode does not infer essentials from prose.
To test unresolved constraints, use the example with a total budget of AED 1.
The controlled revision case is exercised by the browser acceptance suite; ordinary
fixture mode does not force a supported initial draft to be worse.

Stop servers with Ctrl+C in each terminal.

## Test real AI providers

Stop the backend and restart it with:

```sh
# From the project root; leave the frontend running.
EXECUTION_MODE=live .venv/bin/dubai-planner-server --port 8000
```

Reload the page; it should show **AI planning**. Submit a natural-language Dubai
request, for example “Plan four days in Dubai for one adult, AED 5000 excluding
flights, with culture, local food and beaches.” Existing keys are in the private
backend `.env`. Provider quotas/timeouts can produce a failed run with its available
draft preserved; check the recorded failure before trying again.

The current developer `.env` retains its original independent provider configuration.
For the explicitly measured faster role configuration, run the opt-in CLI evaluation:

```sh
.venv/bin/python scripts/check_phase6.py --live --main-provider-roles
```

This makes real model calls and saves results/timings; it does not change `.env` or
the running web backend configuration.

## Run automated checks

From the project root:

```sh
.venv/bin/python -m pytest -q
.venv/bin/python scripts/validate_dataset.py
npm --prefix frontend run typecheck
npm --prefix frontend run lint
npm --prefix frontend run build
.venv/bin/python scripts/check_phase6.py --browser
```

The last command runs the offline matrix and Chrome browser suite against isolated
fixture servers on ports 8015 and 3055. It needs a production frontend build and
Chrome installed; it does not use model credentials. The main app can remain on
ports 8000/3000. Current evidence is 201 Python tests, 19 browser tests and all 15
acceptance scenarios passing. Run only `npm --prefix frontend test` to replay the
browser suite, or omit `--browser` for the non-browser matrix.

## If the page cannot reach the backend

- Check `http://127.0.0.1:8000/health` returns `status: "ok"`.
- Confirm `frontend/.env.local` uses `BACKEND_URL=http://127.0.0.1:8000` and
  `APP_ORIGIN=http://localhost:3000`.
- The two backend service/session secrets must match on both sides. Backend
  `ALLOWED_FRONTEND_ORIGINS` must include `http://localhost:3000`.
- Restart Next.js after changing `.env.local`. Stop any existing process already
  using port 8000 or 3000, or update both origin configurations if choosing other ports.

Do not paste private environment files into browser code. The frontend proxy owns
session signing; `/v1` backend endpoints require its trusted headers, so direct
unauthenticated calls to private endpoints should be denied.

For the fresh real-provider pre-deployment matrix, use the isolated app/commands in
[live-api-testing.md](live-api-testing.md). [Live API verification](phase-reports/live-api-verification.md)
records the successful flows and observed provider limits.
