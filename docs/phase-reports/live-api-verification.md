# Fresh local live AI API verification

**Verified 20 December 2026.** All eight deployment-profile scenarios have successful
live evidence, including one isolated retry after a provider HTTP 429. The original
provider profile also passed a four-day smoke test. Local application behavior is
ready for hosted verification; production capacity and hosted persistence remain open.

## What was exercised

Tests used the production-built Next.js frontend on `http://localhost:3066`, the
signed session proxy, an isolated FastAPI service on port 8026, persistent SQLite,
LangGraph roles and **real external model calls**. No fake model client was injected.
The regular fixture app on 3000/8000, its saved trips and private `.env` were preserved.

The original profile used Groq `openai/gpt-oss-120b` for main planning, OpenRouter
`nvidia/nemotron-3-ultra-550b-a55b:free` for optional reasoning, and OpenRouter
`nvidia/nemotron-3.5-super-vl:free` for qualitative review. It completed four days at
**AED 3,641.55**, with four counted model calls, 17.674 active backend seconds and
18.79 seconds for the browser/check sequence. The optional reasoner was unavailable
and used an explicit main-model fallback; the independent reviewer succeeded.

The tested deployment profile explicitly used separate main/reviewer clients on
Groq `openai/gpt-oss-120b` and disabled the unavailable optional dedicated reasoner.
The same profile is prepared in the deployment environment template. Prices and
routes still come from the reviewed catalog, not live price or navigation APIs.
Schema `1.1.0`, dataset `dubai-seed-2026-12-19.1`; optional weather/enrichment disabled.

## Successful deployment-profile evidence

| Case | Expected/result status | AED total | Model calls | Browser/check seconds |
| --- | --- | ---: | ---: | ---: |
| Four days, one adult, AED 5,000 | completed | 3,418.25 | 3 | 4.86 |
| One day, one adult, AED 1,000 | completed; no hotel night | 377.30 | 3 | 4.66 |
| Seven days, two adults, AED 10,000 | completed; 21 priced meals | 8,069.60 | 3 | 4.70 |
| Missing duration/budget, same-run resume after restart | completed after clarification | 3,491.40 | 3 total | 6.77 for resume/check sequence |
| Text says four days, explicit field says one | clarified to four days, then completed | 3,641.55 | 3 | 7.04 |
| AED 1 impossible budget, isolated retry | constraints_unresolved; budget retained | 3,357.75 | 5 | 6.44 |
| Paris destination | unsupported_request; no substitution | - | 1 | 2.60 |
| Four days, achievable AED 3,400 budget | completed | 3,244.45 | 3 | 4.42 |

All completed plans retained the requested duration/party/budget, three meals per day,
unique attractions, source/assumption evidence and passed deterministic review.
Category high totals, subtotal, contingency and conservative total reconciled.
Five-role events were visible; fixture-mode assumptions were absent. Comparisons
checked behavior and constraints, not exact LLM wording or a fixed shortlist.

JSON, Markdown and PDF exports passed against stored results. Duplicate starts and
resume submissions resolved to the same run without another generation. The baseline
also passed refresh with the same result and no new start, mobile overflow checks,
invalid-duration rejection and cross-session denial for status/events/result/all
export formats. No browser errors were observed in the successful cases.

## Durable live clarification and restart

A real request missing duration/budget paused with exactly those two questions and
one counted parsing call. The isolated backend process was stopped and restarted
using the same database (PID 20273 to 20369). All three completed results and event
hashes were unchanged after restart. The paused clarification's event hash and run ID
were also preserved. UI answers resumed that same run; the completed run had three
model calls total, without reparsing. Duplicate resume did not create another job.

This is local persistent-process recovery with a paused clarification. It does not
claim an abrupt in-flight model crash test or a hosted-volume restart. Those remain
covered by controlled local recovery tests or pending hosted acceptance as applicable.

## Provider failures and readiness limits

The first impossible-budget run correctly preserved its AED 1 requirement and an
available checked draft, but hit **HTTP 429** during its bounded review/revision loop.
It ended `failed` after eight counted calls, with available exports. After a cooldown
of more than 100 seconds, only that case was retried in a separate evidence directory.
It returned the expected `constraints_unresolved` outcome after one revision and
five calls. Its original failure remains recorded.

The initial resume-phase summary therefore remains `passed:false`; a fresh single
all-green suite is not claimed. Every expected deployment-profile scenario has
passing evidence across the main evaluation and isolated retry. The complete test
round used **36 model calls**, including the original profile and failed/retried case;
every run stayed within the 12-call/two-revision/90-active-second bounds.

Observed optional-reasoner unavailability and a free-provider quota failure remain
material release considerations. Use the explicit deployment profile and verify
account capacity for intended traffic. These serial, paced checks establish working
flows, not production throughput or percentile guarantees. No paid plan, private configuration file, prompt or application-domain rule was
changed to force a pass.

## Artifacts and replay

Private artifacts are under `data/runtime/live-api-validation/`:

- `original/`: original-profile result, events, PDF and smoke summary.
- `release/`: core/resume summaries, results/events/PDFs, private browser references,
  runtime-profile metadata and persistent `planner.sqlite3`.
- `release-retry/`: retained isolated impossible-budget retry.
- `release-budget/`: achievable tight-budget result.
- `verification.json`: aggregate cases, actual SQLite call counters and restart checks.

Raw browser cookie/reference files and runtime data remain ignored and private.
The source helpers and this report contain no credentials. Python lint/format/mypy
and frontend lint/syntax checks passed for the new helpers; application source was
unchanged. The prior offline baseline remains 201 Python tests and 19 browser tests.

Replay instructions: [live-api-testing.md](../live-api-testing.md). The isolated live
app is available on **http://localhost:3066** while its two terminals are running.
Hosting remains pending: verify the Linux image, persistent volume, exact production
origins, HTTPS cookie behavior and hosted start/resume/export/restart before promotion.
