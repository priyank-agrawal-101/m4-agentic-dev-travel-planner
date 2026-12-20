# Dubai AI Travel Planner — Design System

**Status:** Implemented locally in Phase 5, 20 December 2026; original preview retained.  
**Experience specification:** [ui-ux.md](ui-ux.md).  
**Clickable design preview:** [design-preview.html](design-preview.html).  
**Architecture:** [architecture.md](architecture.md).

## 1. Product Direction

Make travel planning feel calm, personal, and practical. The first screen invites a traveler to describe the trip; the result helps them understand where to go, how the day fits together, and what it costs. Agent collaboration is available as a useful explanation rather than the dominant visual metaphor.

Use a warm sand canvas, white reading surfaces, deep teal actions, and restrained ochre accents inspired by Dubai's coast, heritage neighborhoods, and desert light. Pair editorial serif headings with a familiar sans-serif interface. A prominent horizontal trip brief leads into the itinerary and its easily found budget summary.

Suggested product name: **Dubai, at your pace.** Keep **Dubai AI Travel Planner** as the formal project name in About and documentation.

## 2. Existing Project References

| Reference | Adopt | Adapt for this project |
| --- | --- | --- |
| [M3 design guide](../../m3-weekly-pulse-groww/DESIGN.md) and [product design](../../m3-weekly-pulse-groww/docs/product-design.md) | Shared CSS tokens, clear workspace hierarchy, tabular amounts, evidence dialogs, desktop/mobile layouts | Use travel information instead of analytics; replace navy/indigo branding with sand/teal |
| [Nutrition-assistant UX](../../ai-nutrition-asst/docs/ux-flow.md) and [shared CSS](../../ai-nutrition-asst/src/app/globals.css) | Friendly natural-language entry, distinctive illustration, quiet supporting notices, native dialogs, recovery states | Build a planner rather than a transcript; expose real itinerary sources and budget checks |
| [M3 frontend roadmap](../../m3-weekly-pulse-groww/docs/frontend-roadmap.md) | Vercel frontend and separate persistent backend responsibilities | Python/FastAPI owns LangGraph jobs; no copied Google connectors or delivery features |

There is no separate installed frontend skill in these repositories. These existing design/UX owners and implemented CSS patterns provide the reference guidance. Preserve the source projects unchanged. The historical Wise guide in the nutrition project is not its current visual direction.

## 3. Visual Tokens

```css
:root {
  --canvas: #f7f4ee;
  --surface: #ffffff;
  --surface-warm: #eee8dc;
  --ink: #183c39;
  --body: #344d49;
  --muted: #60716b;
  --primary: #18594e;
  --primary-hover: #12473e;
  --on-primary: #ffffff;
  --primary-tint: #e6f0e9;
  --accent: #9b6325;
  --accent-tint: #fbefdb;
  --line: #dedfd6;
  --danger: #a23432;
  --danger-tint: #fbeae8;
  --focus: #286c9a;
  --radius-sm: 8px;
  --radius-md: 14px;
  --radius-lg: 22px;
  --radius-pill: 999px;
  --shadow: 0 12px 32px rgb(24 60 57 / 5%);
}
```

Teal means action or the selected state. An explicit check icon and text indicate a passed review. Ochre indicates an estimate or useful uncertainty. Red is reserved for an actionable blocking issue. Color alone never carries meaning. Muted labels remain readable against their actual surfaces; verify contrast during implementation.

### 3.1 Typography

| Role | Desktop | Mobile | Style |
| --- | --- | --- | --- |
| Hero heading | 52px / 1.08 | 36px / 1.12 | Georgia or another licensed/self-hosted serif; normal weight |
| Result heading | 32px / 1.15 | 28px / 1.2 | Same serif family |
| Section heading | 20px / 1.3 | 20px / 1.3 | Sans-serif, weight 600 |
| Body | 15–16px / 1.6 | 16px / 1.6 | System sans-serif |
| Supporting text | 13px / 1.5 | 13px / 1.5 | Sans-serif; never hide critical limitations in tiny text |
| Controls | 14–16px | 16px for text inputs | Sans-serif, clear labels |
| Money and times | Match surrounding size | Match surrounding size | Tabular numerals |

The preview uses installed Georgia and system sans-serif fonts and makes no remote font requests. A later custom font must be licensed, self-hosted, and tested for layout shifts.

### 3.2 Spacing and Density

Use a 4px base with 8, 12, 16, 24, 32, and 48px steps. Controls have at least 44px touch targets. Main cards use 20–24px padding; adjacent timeline items use 20px spacing. Avoid large decorative gaps that push the first day or planning action below the initial viewport unnecessarily.

Use 1px borders and restrained shadows. A card contains one coherent task; avoid enclosing every label in its own card. Use pills for interests, day selection, and evidence labels rather than for whole paragraphs.

## 4. Layout

### Desktop — 1200px and Above

Top navigation contains brand, Plan a trip, and How it works. The opening section pairs a short invitation with an original lightweight Dubai illustration. A full-width **Your trip brief** section follows, with a wide natural-language field, adjacent budget and interest controls, and a clear action row. Below the brief, the workspace uses a flexible itinerary column and a roughly 290px budget column within a 1440px maximum container.

The result view exposes day navigation, timeline stops, travel legs, meals, and source/estimate labels. Budget and accommodation information remains visible without competing with the itinerary. Agent activity and source details appear as secondary views or dialogs.

### Tablet — 800px to 1199px

Keep the brief full-width. Its request and budget controls share a row, with interests below. The result uses itinerary and compact budget columns. The illustration shrinks. No fixed-width rail may force page overflow.

### Mobile — Below 800px

Use a single column: brand, concise invitation, visible trip brief, itinerary, and budget details. The request form stays prominent with stacked inputs and a full-width action; it does not collapse by default. Day navigation may scroll horizontally within its own container; the page itself must not scroll horizontally. The illustration is decorative and can be hidden.

Keep primary actions reachable without covering timeline content. Avoid separate scrolling panels on mobile. Source dialogs fit the viewport and restore focus on close.

## 5. Core Components

| Component | Required behavior |
| --- | --- |
| `TripRequestForm` | Labeled natural-language input; optional structured constraints; preserved draft; inline errors |
| `InterestChip` | Toggle button with `aria-pressed`; clearly selected state; no automatic submission |
| `RequirementsSummary` | Duration, party budget, travelers, scope, preferences, and visible assumptions |
| `PlanningProgress` | Backend-reported stage and elapsed time; parallel agent cards; no invented percent complete |
| `DayTabs` | Day label and short theme; keyboard navigation; current day is explicit |
| `TimelineStop` | Time, place, duration, short reason, cost basis, source/estimate label |
| `TransitLeg` | Mode, duration range, cost/allowance, and estimate method; visually connects stops |
| `BudgetSummary` | Category totals, contingency, planning total, remaining/over-budget amount, and party scope |
| `AccommodationSummary` | Area/property, nights, room basis, estimated range, and fee assumptions |
| `ReviewSummary` | Passed checks, blocking issues, and remaining uncertainties from the stored review |
| `RevisionComparison` | Before/after costs, substituted stops, and issues actually resolved |
| `EvidenceDialog` | Relevant source links, publisher, review/retrieval date, assumptions, and freshness |
| `ExportMenu` | Download stored JSON/Markdown, including result status and evidence |
| `AboutDialog` | Dubai-only scope, estimates, multi-agent explanation, and project attribution |

Native controls and small components are sufficient. Next.js with CSS Modules is the baseline; a UI component framework is optional only if it solves an actual accessibility or implementation need.

## 6. Illustration and Motion

Use an original SVG suggesting a creek, heritage arches, skyline, and sun. It is atmosphere, not a geographic map or a claim about distances. Give decorative SVGs `aria-hidden="true"`, and do not use unlicensed photos, logos, or proprietary map tiles.

Use 120–180ms transitions for buttons, selected tabs, and dialog entry. A genuine running indicator may animate gently, but there is no simulated search or agent activity in production. Respect `prefers-reduced-motion`; pause optional motion when the page is hidden. Reading content must remain stable as events arrive.

## 7. Voice and Information Honesty

Use concrete friendly copy:

- “Tell us what your Dubai trip looks like.”
- “Plan my trip.”
- “Your trip, day by day.”
- “Estimated total · AED 4,268.”
- “The first draft exceeded your budget. Here is what changed.”
- “We need your trip length before planning.”
- “We could not confirm this run. Check its status.”

Do not call a curated estimate a live quote, claim that an unreviewed draft is validated, or imply a hotel is booked. A constraint failure belongs next to the affected schedule or cost; general limitations belong in supporting details. The preview always identifies sample data and never claims live generation.

## 8. Accessibility and Verification

Provide a skip link, semantic headings, visible focus, labeled fields, text equivalents for icons, and non-color status labels. Support keyboard day navigation, native modal focus/Escape behavior, reduced motion, and browser zoom. Announce stage changes politely without reading every internal event.

Verify 390px, 768px, 1280px, and 1440px layouts; keyboard forms/tabs/dialogs; error recovery; long place names and amounts; missing sources; and completed/unresolved states. A visual preview is not proof that the backend, Vercel deployment, screen-reader experience, or production accessibility is complete.
