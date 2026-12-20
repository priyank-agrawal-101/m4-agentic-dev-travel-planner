# Saved project checkpoint

Saved on 20 December 2026 for the public GitHub handoff.

Repository: https://github.com/priyank-agrawal-101/m4-agentic-dev-travel-planner.

## Current implementation

The Dubai planner includes the reviewed local catalog, deterministic costs/schedules,
LangGraph roles and bounded revisions, session-owned durable FastAPI jobs, the
responsive Next.js frontend, clarification/reload recovery and stored exports.

Recent review changes are saved:

- Essential meals may finish after the default meal-start cutoff while still fitting
  the available day. The seven-day/two-person/AED 10,000 case includes 21 meals and
  completes at AED 9,279.60 in the verified local fixture scenario.
- Submitting a valid brief scrolls and moves focus to the itinerary region, with
  reduced-motion support.
- PDF download is available alongside JSON and Markdown, generated from the same
  authorized stored result. The binary proxy, status/evidence, source links and
  responsive export buttons are verified.

Latest completed checks: 201 Python tests and 19 Chrome browser tests, Python quality
and API-contract checks, frontend types/lint/build, dependency checks and Python
package build. See [phase reports](phase-reports/README.md) for detailed evidence.

## Deferred work

Fresh local real-provider testing is now complete. Eight deployment-profile scenarios
have passing evidence across the main evaluation and one isolated quota retry; the
original profile also passed its smoke test. See
[live API verification](phase-reports/live-api-verification.md) and
[replay instructions](live-api-testing.md). Hosted verification remains pending.

Hosting verification remains pending after Railway renewal. The Vercel project and
runtime/deployment configuration exist. Use the
[manual deployment checklist](../deploy/MANUAL-DEPLOYMENT.md) and
[operations guide](deployment.md) when resuming.

USD/INR currency switching, current-events internet search, weather/temperature and
map visualization remain future requests in [feature-requests.md](feature-requests.md).

## Local-only files

Credentials, private manual deployment packs, runtime SQLite databases, cached source
pages, generated exports and test artifacts remain local and excluded from Git.
Public files include credential-free environment examples, reviewed curated JSON,
source code, tests, contracts, setup/deployment files and project documentation.
Fresh clones should follow the README setup instructions and supply their own private
provider and shared backend/frontend secrets. Local artifact paths in verification
reports describe evidence in the original workspace and are not tracked files.
