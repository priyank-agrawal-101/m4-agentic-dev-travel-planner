# Dubai AI Travel Planner — UI and UX Specification

**Status:** Implemented locally in Phase 5; the original design preview remains historical evidence.  
**Updated:** 20 December 2026.  
**Visual owner:** [DESIGN.md](DESIGN.md).  
**Preview:** [design-preview.html](design-preview.html).  
**Technical owner:** [architecture.md](architecture.md).

## 1. Frontend Decision

Use Next.js, React, TypeScript, CSS Modules, and shared tokens, hosted on Vercel. A separate Python/FastAPI backend runs LangGraph and owns datasets, budgeting, review, and persistent jobs. Streamlit remains an optional local debugging view.

The frontend must be designed, implemented, connected, and verified as a web application. A static design preview demonstrates layout and interactions; it does not count as a completed Next.js frontend or a deployment.

## 2. User Goals

1. Describe a Dubai trip without completing a large questionnaire.
2. Confirm that trip length, party budget, and preferences were understood.
3. See practical day plans, transportation, accommodation areas, and AED expenses.
4. Understand what the agents contributed and why a plan changed.
5. Distinguish sourced facts from estimates and unresolved constraints.
6. Export the plan or adjust requirements without accidentally duplicating a run.

## 3. Information Architecture

| View | Primary purpose | Main action |
| --- | --- | --- |
| Plan a trip | Natural-language request plus optional structured fields | Plan my trip |
| Confirm/clarify | Parsed requirements, assumptions, missing/conflicting fields | Submit clarification |
| Planning | Current backend stage, specialized findings, review/revisions | Inspect progress |
| Itinerary | Day navigation, ordered stops, meals, route ranges | Explore a day |
| Budget and stay | Category totals, contingency, hotel-area estimates | Inspect costs |
| Agent activity | Stage/attempt timeline and concise contributions | See what changed |
| Sources | Field-level evidence, publisher, date, estimate method | Open source detail |
| About | Dubai scope, planning method, estimates, project attribution | Return to plan |

Itinerary, budget, activity, and sources can be views within one workspace rather than separate routes. Do not add booking, account dashboards, public trip galleries, or general chat history to the MVP.

## 4. UX Flows

### UX-01 — Describe the Trip

Show a concise invitation, a natural-language text area, an example request, and optional controls for duration, budget, travelers, and dates. Interest chips update explicit preferences without sending a request. Label budget as **Total trip budget (AED)** and explain that the default includes the whole party and excludes flights.

Selecting the example fills the form without submitting. Preserve the current draft if an example would overwrite typed text. Client validation catches obvious malformed fields, but authoritative interpretation happens in Python. A missing duration or budget can be collected through clarification rather than invented.

### UX-02 — Start and Confirm

Submitting creates a unique submission ID, disables duplicate submission while its outcome is unresolved, and sends an idempotent start request. The backend returns a run ID only after durable enqueue.

Show parsed requirements as soon as they are available. Display assumptions such as one traveler, undated days, or `days - 1` nights. Explicit conflicts require answers rather than silent overrides. Do not add a mandatory confirmation click for every routine assumption; the graph pauses only when information is genuinely required.

### UX-03 — Observe Planning

Show the current stage and elapsed time. Destination and initial logistics work can appear side by side when both are actually active. Each stage card contains a short result summary, such as candidate areas or lower-cost alternatives.

Use backend events rather than frontend timers to mark stages complete. Do not show an invented progress percentage, hidden reasoning, fake browser activity, or a predetermined success animation. Draft findings remain labeled provisional until the final review outcome is known.

### UX-04 — Answer Clarification

When the backend returns `clarification_required`, keep the existing request and show the specific fields/questions. Submit validated answers for that run and version; resume the same graph thread. Duplicate clicks or a lost response must not create a second run or apply an answer twice.

Move focus to the clarification heading after the user requests navigation to it; otherwise avoid interrupting someone reading. Keep inline field errors next to their fields and announce them through an appropriate live region.

### UX-05 — Explore a Completed Itinerary

The result header includes duration, party size, budget scope, dataset version/source date in supporting detail, and the final review outcome. Show day tabs with short themes. Each day contains timings, activity durations, meals/rest, and transit legs with supported ranges.

Place details show why a recommendation fits and whether its hours/prices are sourced or estimated. Budget summary shows accommodation, food, transportation, activities, fees if present, contingency, total, and remaining funds. Accommodation is an area recommendation or estimated property option, not a reservation.

Changing the selected day is local UI state and makes no model call. Export downloads the stored final result; the browser does not regenerate or re-summarize it.

### UX-06 — Inspect Review and Revision

If review requests a revision, show the actual issue and the subsequent change: for example, the first draft exceeded AED 5,000 and an expensive activity was replaced. Compare the previous and new planning totals and identify changed stops.

Only show “resolved” after the backend confirms that the relevant rule passes. Keep remaining warnings visible. Distinguish the initial draft, revision attempt, and final accepted result; do not present every research event as another itinerary version.

### UX-07 — Receive an Unresolved Plan

Show **Some constraints could not be satisfied** and the best available draft. Identify the exact problems and affected costs/stops. Offer a new request with editable requirements, while preserving the unresolved result for inspection/export.

Do not silently raise the budget, remove a must-have, or show a “validated” badge. If no defensible cost or route evidence exists, explain the missing information rather than display a zero price or precise travel duration.

### UX-08 — Recover After Refresh or Network Failure

Keep only run/submission references in same-tab storage. The signed session and backend ownership authorize recovery. On refresh, read the existing run status; do not resubmit automatically.

| Situation | Visible behavior | Action |
| --- | --- | --- |
| Start response lost | “We could not confirm whether planning started.” | Resolve the submission ID before retrying |
| Running job, browser reopened | Restore current backend stage and available events | Continue status reads |
| Polling temporarily fails | Keep visible findings; show connection status | Retry reads with backoff |
| Completed job | Fetch and render the stored result once | Explore/export |
| Confirmed failed job | Explain the failure without provider internals | Start a deliberate new attempt |
| Session/run expired | “This plan is no longer available.” | Start a new plan |
| Backend restarted | Display reconciled queued/running/failed state | Never fabricate completion |

An edited request is a new submission. A status read never starts generation. If browser storage is unavailable, keep the live in-memory reference and disclose that same-tab reload recovery may be limited.

### UX-09 — Inspect Sources

Open a native dialog from a stop, route, or budget line. Show the relevant source URL/publisher, retrieval/review date, applicable product/date conditions, evidence kind, and assumptions. Restore focus to the opening control when closed.

An estimate may have a methodology and source references rather than an exact live quote. Missing hours, stale evidence, and unknown prices receive honest labels. A provider name alone is not sufficient attribution for every output field.

### UX-10 — Adjust or Start a New Plan

Allow the traveler to return to the brief and edit it. Preserve the current result as the reference until a new run is deliberately submitted. Do not imply that client-side edits have been validated or that an existing backend run was canceled.

Cancellation is outside the initial UI contract; leaving a view does not cancel a job. A future cancellation feature needs explicit backend state transitions rather than a cosmetic Stop button.

## 5. Desktop and Mobile Wireframes

```text
DESKTOP
Brand / Dubai AI Travel Planner                         Plan a trip · How it works

Dubai, at your pace.                       Original creek/heritage illustration
One practical plan for your interests and budget.

Your trip brief — full-width horizontal section
Wide request text             Party budget       Interest controls
Days / travelers              Assumptions         Plan my trip

Itinerary (flexible)                                  Budget (290px)
Result status and duration                            Total and remaining
Day 1 · Day 2 · Day 3 · Day 4                         Category amounts
Times → places → transit legs                         Contingency
Source/estimate detail buttons                        Area and nights
Activity / revisions / export

MOBILE
Brand                                      How it works
Concise invitation/result heading
Visible trip brief with stacked inputs and full-width action
Scrollable day buttons
Single-column timeline
Budget/stay details
Agent activity and source dialogs
```

## 6. Frontend State and Component Ownership

Use a small state machine for `editing`, `submitting`, `queued`, `running`, `clarification_required`, `completed`, `constraints_unresolved`, `unsupported_request`, and `failed`. Preserve the previous visible result during read failures rather than replacing it with an empty successful state.

React owns selected day, opened dialog, draft fields, and active view. The backend owns run status, selected places, cost totals, review results, and revisions. Derive presentation from validated API DTOs; do not calculate a separate authoritative itinerary in TypeScript.

Keep long-running jobs out of Next.js request handlers. Vercel route handlers perform short validated proxy calls and never load LLM keys or initialize the Python graph. Backend secrets and catalog acquisition remain server-side.

## 7. Design Preview Contract

[design-preview.html](design-preview.html) is a self-contained, dependency-free visual artifact with original SVG and local JavaScript. It uses **illustrative sample data**, not live travel research or AI output.

The preview supports day switching, budget comparison against the illustrative total, interest selection, a sample-request fill action, source/about/revision dialogs, and sample JSON download. It starts with an example 4-day plan so the result layout is immediately reviewable. “Preview sample” loads the fixed example rather than interpreting arbitrary text. No provider calls, hotel bookings, background jobs, or real validation are simulated as completed work.

Illustrative budget: accommodation AED 1,800, food AED 880, transportation AED 440, activities AED 760; subtotal AED 3,880; 10% contingency AED 388; planning total AED 4,268. For an AED 5,000 budget, remaining funds are AED 732. A sample revision comparison uses AED 5,280 before and AED 4,268 after. All amounts and sample timings are design fixtures.

## 8. Implementation and Acceptance

1. Review the design preview and tokens; record any chosen visual adjustments.
2. Scaffold Next.js with typed components and fixture mode visibly labeled.
3. Implement the FastAPI/job/ownership contract and connect read/start/resume flows.
4. Replace fixtures with backend-provided outputs; preserve evidence/status semantics.
5. Verify keyboard/mobile flows, TypeScript, production build, API recovery/isolation, and exports.
6. Configure Vercel preview and a persistent Python backend, then verify the hosted journeys.

Acceptance requires a usable 390px mobile layout, no page overflow, labeled forms, keyboard-operable tabs/dialogs, preserved errors/drafts, honest completed/unresolved states, and a visible revision example backed by the real graph. The current design artifact is a step toward that outcome, not a deployment claim.

## 9. Preview Verification

Checked locally on 19 December 2026 using isolated headless Chrome and the existing M3 Playwright installation. No source-project files or existing browser sessions were changed.

- Day selection and keyboard navigation update the correct panel.
- Interest controls expose selected state.
- Budget comparison displays AED 268 over budget at AED 4,000 and rejects non-positive input.
- Native dialogs open, close with Escape, and return focus to their trigger.
- Sample JSON download preserves the illustrative-data label and AED 4,268 total.
- Layouts at 390px, 768px, 1280px, and 1440px have no horizontal page overflow.
- The full-width brief sits above the results and remains visible on mobile; JavaScript syntax and document links pass checks.
- No browser JavaScript errors were observed.

Review images: [desktop](design-preview-desktop.png) and [mobile](design-preview-mobile.png). These are viewport captures, not proof of production accessibility, a completed Next.js build, API integration, or deployment.

## 10. Connected Application Verification

Phase 5 implements the specified Next.js application and signed same-origin proxy.
The interface uses stored backend results, actual events, source dialogs, review and
revision records, and backend-owned exports. The horizontal brief remains above
results, with visible stacked mobile controls. Unknown starts use submission lookup;
refresh and day selection never generate again.

The local integrated browser-to-AI request completed four days at AED 3,244.45 with
no blocking issues or browser errors. Fake-backend browser checks cover keyboard
flows, focus return, preference clarification, recovery, errors, sessions, missing
evidence, long names and all four viewport widths. See
[Phase 5 verification](phase-reports/phase-5-verification.md) for current evidence.
Hosted and full screen-reader verification remain separate release work.

## Initial workspace visibility

On a fresh visit, hide the empty "Made around your brief" itinerary panel and
"A budget you can understand" panel until the traveler enters or selects any trip
details. Use example also reveals them. Opening optional controls alone does not
count as input. Do not reserve a blank full-height itinerary area while it is hidden.
Keep active planning, clarification and stored results visible during recovery.
