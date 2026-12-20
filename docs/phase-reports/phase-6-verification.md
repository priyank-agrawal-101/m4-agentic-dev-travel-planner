# Phase 6 — Acceptance and Hosting Verification

**20 December 2026. Status: local acceptance complete; hosted release pending.**
Follow-up [meal-window correction](meal-window-fix.md) brings the current suite to
198 Python tests and 19 browser tests; the counts below record the original Phase 6 close.

Schema `1.1.0`, dataset `dubai-seed-2026-12-19.1`, snapshot
`be8797c656903764b2c5191a7e9e2f6bb9a018482b604dc0694e815298e98807`.

## Implemented scope

- A repeatable offline acceptance matrix and bounded three-request live evaluation
  in `scripts/check_phase6.py`, with result/event/Markdown artifacts and node latency,
  call, revision, fallback and status measurements.
- Docker runtime configuration, 51 pinned runtime/build dependencies, Railway
  single-replica/readiness configuration, mounted-storage and migration/backup/
  cleanup/recovery instructions. The server honors `HOST`/`PORT`. Readiness now
  rejects a read-only database; a focused regression test proves this condition.
- Vercel project created and linked, `frontend/` root, Node 22, exact build/install
  settings, 15-second proxy function configuration and verified safe upload inputs.
  Production and Preview have independent sensitive service/session secrets.
- A browser/proxy replay script with a separate read-after-restart step, rehearsed
  against owned local servers. README and [hosting guide](../deployment.md) document
  supported flows, demonstration commands and outstanding infrastructure work.

The current catalog supplies all required one- through seven-day cases and supported
lower-cost substitutions. No catalog expansion or invented source observations were
needed. The source review is from 19 December; estimates/excluded places retain their
existing labels and statuses.

## Offline acceptance

All AC-01 through AC-15 passed locally. Controlled faults remain fixtures:

| Cases | Evidence |
| --- | --- |
| AC-01 | Four days at AED 3,775.75, three hotel nights, preferences and reconciled totals |
| AC-02 | One day at AED 546.15, zero hotel nights |
| AC-03 | Seven distinct coherent days at AED 6,862.35, six hotel nights |
| AC-04–05 | Missing essentials and explicit conflicts interrupt, then resume the same run |
| AC-06 | Actual `BUDGET_EXCEEDED` review; supported substitution reaches AED 3,152.05 within AED 3,400 after one revision |
| AC-07 | AED 1 and unsupported accessibility constraints terminate unresolved without relaxing requirements |
| AC-08–09 | Schedule/catalog tests detect overlap, transfer shortage, closures, unsupported IDs and missing prices/evidence; uncertainty remains visible |
| AC-10 | Optional-data-disabled complete workflow and explicit failed-reasoner fallback |
| AC-11 | Lost starts, duplicate/concurrent submissions, duplicate resume and stale-write handling |
| AC-12 | Durable checkpoints, terminal reconciliation, preserved call budgets, pinned catalogs and cleanup; separate browser/process-restart rehearsal |
| AC-13 | All private endpoints require ownership; browser spoofing and cross-session denial |
| AC-14 | 18 Chrome browser cases, keyboard dialogs/tabs, JSON exports, 390/768/1280/1440px layouts |
| AC-15 | Other destination and invalid duration retain unsupported outcomes; API field validation also remains covered |

Offline four-/one-/seven-day graph runs took approximately 6–12 ms with two scripted
model calls. These are fixture timings, not provider-performance predictions.
The revision used three calls; the impossible budget stopped after four.

Artifacts: `data/runtime/phase-6-acceptance/verification.json` (latest offline replay),
`verification-browser.json` (full matrix with browser execution), per-case JSON/Markdown/
events and targeted-test logs. Browser outputs remain under
`data/runtime/phase-5-browser`, with the Phase 6 runner recording their successful
execution. Current suite: **190 Python tests**, including the new readiness case.
Python Ruff/format/mypy, dataset validation, API/frontend contract checks, frontend
TypeScript/ESLint/production build and Python sdist/wheel build passed.

## Live measurements and observed tuning

First, three representative requests used the existing private provider configuration:

| Case | Status | Seconds | Calls | Revisions | Fallbacks | AED total |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Four days | failed: reviewer timeout | 32.225 | 4 | 0 | 2 | 3,418.25 |
| One day | completed | 30.221 | 5 | 0 | 1 | 499.95 |
| Seven days | completed | 26.796 | 4 | 0 | 2 | 6,312.35 |

The four-day deterministic review passed but the independent OpenRouter reviewer
exhausted its 30-second timeout. The optional reasoning endpoint also required
fallback. The failed result and available checked draft are preserved; this run is
not counted as live acceptance success.

Based on those measurements, explicitly configuring separate main/destination and
review clients on Groq `openai/gpt-oss-120b`, with the unavailable optional reasoner
disabled, produced:

| Case | Status | Seconds | Calls | Revisions | Fallbacks | AED total |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Four days | completed | 2.078 | 3 | 0 | 1 | 3,412.75 |
| One day | completed | 2.097 | 3 | 0 | 0 | 499.95 |
| Seven-day retry | completed | 2.757 | 3 | 0 | 1 | 6,526.85 |

The initial fast-profile seven-day request hit HTTP 429 in qualitative review and
correctly failed despite a checked draft. Only that failed case was retried later;
the retry passed. All three representative cases therefore have successful live
evidence under the faster explicit configuration, across the initial run and the
isolated retry. The initial fast-profile suite's `passed:false` record is retained.
A fresh whole-suite pass is not claimed. Three-call successful results meet the
ordinary-run target; this small sample provides no production percentile guarantee.

Seven-day retry node timings: parse 722 ms, destination 813 ms, review 1,178 ms;
logistics, merge, schedule and budget together remained below 7 ms. Fallback events
in successful fast-profile runs describe supported shortlist completion, not a
reasoning-provider failure. No prompt or arithmetic change was justified by the
measurements. The original developer `.env` was preserved; the optional
`--main-provider-roles` flag and deployment template make the evaluated profile
explicit and repeatable. Free-provider quotas remain a release limitation.

Artifacts: `data/runtime/phase-6-live`, `phase-6-stable` and
`phase-6-stable-retry`. Each keeps actual results, events, node timings and status.
The main-provider flag creates independent clients; it does not let qualitative
review override deterministic acceptance.

## Browser and restart rehearsal

`frontend/scripts/check-hosted.mjs` passed against the real localhost Next.js proxy
and durable fake backend: two UI starts, clarification after refresh, five roles,
status/events, submission lookup, both exports, cookie attributes, keyboard/source
focus, mobile layout and cross-session denial including resume. There were no
browser errors. After stopping and restarting the Python process, the read-only
step restored both owned results, the same event hashes and original submissions.

Artifacts: `data/runtime/phase-6-hosted-rehearsal`. The script records `local:true`;
these are process-restart fixture checks, not hosted persistence or live-model UI
claims. Phase 5's separate integrated live-browser evidence remains historical.

## Hosting status and remaining checks

Railway authentication succeeded, but creating `m4-dubai-travel-planner` failed:
**“Your trial has expired. Please select a plan to continue using Railway.”**
No Railway project/service/volume was created. This was a provider billing response,
not an automatic approval-review rejection.

Vercel project **m4-dubai-travel-planner** was created, configured and linked; separate
sensitive Production/Preview secrets are set. A dry run confirms Next.js application
files are included and backend runtime data/model credentials excluded. Backend URLs
and exact frontend origins are pending. There is no promoted frontend, working
public application URL, Linux image-build evidence or hosted restart evidence yet.

The user chose to finish local acceptance and deployment setup and leave hosted
verification pending. To resume, activate Railway billing or specify another
persistent Python host. After that: build/deploy the backend with its volume, set exact Vercel URL/origin
configuration, run the hosted browser seed and restart checks, demonstrate controlled
hosted revision separately, verify in-flight recovery, then promote and record the
actual URLs/deployment IDs. P6-05 is partially configured and P6-06 remains open;
Phase 6 must not be labeled complete before those checks pass.
