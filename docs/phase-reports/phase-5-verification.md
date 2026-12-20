# Phase 5 — Connected Frontend Verification

Implemented locally on 20 December 2026 with Node 22 and Python 3.13.

## Implemented scope

| Task | Evidence |
| --- | --- |
| P5-01 | Pinned Next.js/React/TypeScript frontend, CSS Modules/tokens, lockfile, build/type/lint scripts |
| P5-02 | Full-width horizontal trip brief, wide text input, visible budget/days/travelers, interest controls and optional details; stacked mobile layout |
| P5-03 | Day plans, transfer ranges, whole-party budget/stay, source dialogs, review warnings, real revisions and About |
| P5-04 | Narrow same-origin proxy, signed anonymous HttpOnly session, server-only service configuration, generated DTOs/runtime schema checks |
| P5-05 | Idempotent starts/resume, actual status/event polling, clarification, stored result reads and JSON/Markdown exports |
| P5-06 | Editing, submitting, queued, running, clarification, completed, unresolved, unsupported and failed states; preserved drafts/previous results |
| P5-07 | Same-tab references only; submission lookup before uncertain retries; refresh/day navigation do not generate |
| P5-08 | Keyboard forms/tabs/dialogs, focus return, error messages, reduced motion, long names, missing evidence and required viewport widths |
| P5-09 | Isolated fake-backend browser checks and one integrated browser-to-configured-AI request |

## Behavior and boundaries

The application preserves the approved sand/teal visual direction and original
decorative SVG. The trip brief spans the workspace above the itinerary. Inputs
remain visible on mobile. Completed agent activity sits below the itinerary;
active planning shows actual backend stages without a fabricated percentage.

Python owns itinerary choices, costs and pass/fail. The frontend renders generated
OpenAPI DTOs and validates responses with the same JSON schemas. It does not
calculate competing authoritative costs or regenerate exports.

The proxy validates allowed paths/UUIDs/queries, JSON input, size limits and write
origins. It strips browser identity/service headers, creates a signed application
session and signs canonical session UUID/timestamps for the backend. Cookies are
HttpOnly and SameSite=Lax, Secure over HTTPS, with a loopback-only local HTTP
exception. No model keys were copied to frontend configuration, and no private
credentials were found embedded in client assets.

The state controller retains visible results/drafts during read failures and marks
previous results while new requests run. Same-tab storage holds only submission/
run references. Unknown start responses trigger lookup; a refreshed tab without
the original body cannot blindly retry. Clarification uses the same run/version
and immutable retry body. Preference conflicts use normal choices rather than a
JSON-entry requirement. A backend regression fix treats reordered identical
interest/transport sets as equivalent, avoiding unnecessary clarification. Raw preference/revision enums use a closed
checkpoint registry, retaining their types across restart without dynamic imports.

## Verification

Frontend type checks, ESLint, production build and generated-contract drift checks
pass. The Python suite passes **189 tests**, including preference-order and typed-enum checkpoint
regressions; the earlier Phase 4 close remains 187 tests historically.

**18 Chrome browser tests passed.** Browser checks use real HTTP calls to an isolated fake backend, with separate
controlled adverse-response fixtures for unsupported/failed states. The checked
flows include:

- A checked four-day itinerary, source inspection, keyboard day switching,
  JSON export and refresh recovery without another start.
- Missing essentials and genuine preference conflicts resuming the same run.
- A real AED 3,400 fixture revision to AED 3,152.05 and an impossible AED 1
  request retaining its unresolved draft.
- Lost start response/submission lookup, uncertain refresh, read failures and
  preservation of the current brief and previous result.
- Cross-session access denial, spoofed headers, tampered cookies, invalid paths,
  oversized requests and invalid idempotency keys.
- Native dialog Escape/focus return, input validation, example protection,
  reduced-motion support, long names and missing evidence.
- 390px, 768px, 1280px and 1440px layouts without horizontal page overflow,
  with the trip brief above results.

Browser result JSON and screenshots are in `data/runtime/phase-5-browser`.
These checks are local Chrome evidence; they do not claim a full screen-reader
audit or hosted acceptance.

## Integrated live result

One real browser request passed through Next.js, the signed proxy and the durable
FastAPI worker to the configured main/reasoning/reviewer roles. It completed four
days at **AED 3,244.45** within the original **AED 5,000** party budget, with no
blocking issues, no revisions, four model calls, 21 events and no browser errors.

The itinerary scheduled Kite Beach, Al Fahidi, Al Seef and Al Shindagha across four
days. The optional reasoning provider failed and fell back to the main model;
shortlist completion added Al Seef. Both fallbacks are recorded. The independent
reviewer completed successfully. Prices, undated hours and route estimates retain
their warning labels.

Actual JSON, events, verification summary, SQLite run and desktop capture are in
`data/runtime/phase-5-live`. This is separate from the fake browser scenarios and
does not rewrite the earlier Phase 3 live result.

## Run and next work

See [frontend setup](../../frontend/README.md). The private local frontend config
contains only backend URL/origin and the two shared server secrets.

```sh
# Project root
EXECUTION_MODE=live .venv/bin/dubai-planner-server --port 8000
# frontend/ in another terminal
npm run dev -- --port 3000
```

Phase 6 is next: broader acceptance, catalog refresh where necessary, measured
performance, deployment configuration and verified hosted persistence. Local
servers were stopped after the integrated check. No public deployment is claimed.
