# Phase 1 — Data Collection and Validation Plan

**Status:** P1 implemented and published locally with explicit provisional estimates; see [verification](phase-reports/phase-1-verification.md).  
**Date:** 20 December 2026.  
**Owners:** [implementation plan](implmentation-plan.md), [research](research.md), and [architecture](architecture.md).  
**Source inventory:** [phase-1-source-register.csv](phase-1-source-register.csv).  
**Completed-phase evidence:** [phase-reports](phase-reports/README.md).

## 1. What Phase 1 Must Deliver

Phase 1 turns the Phase 0 contracts into a reviewed local catalog and deterministic
validation rules. It supplies data that the later planning services and agents can
use without live travel-data APIs.

| Task | Deliverable |
| --- | --- |
| P1-01 | Versioned JSON files for areas, places, prices, accommodation, routes, transport fares, sources, and manifest |
| P1-02 | A useful seed covering the 4-day request, free/cheaper alternatives, and relevant neighborhoods |
| P1-03 | Reviewed primary-source facts and documented estimates, with dates and usage notes |
| P1-04 | Schema, reference, range, unit, availability, and coverage validation |
| P1-05 | JSON catalog adapter, immutable snapshots, and reusable lookups |
| P1-06 | Deterministic cost arithmetic, quantities, fees, contingency, and totals |
| P1-07 | Deterministic schedule/evidence/hard-constraint checks |
| P1-08 | Focused tests for invalid records, budgeting mistakes, and infeasible schedules |

The LLM cannot fill factual gaps with guessed prices or opening hours. A reachable
website is a source-discovery success, not a completed verified record.

## 2. Start with Coverage, Then Collect Records

### Seed Targets

- About 10–12 attractions/experiences covering culture, beaches, architecture, and free/low-cost activities.
- At least 6 meal options or branch-specific restaurant records, plus documented breakfast/lunch/dinner allowances.
- Four initial accommodation areas: Bur Dubai, Deira, Al Barsha, and a supported Downtown/nearby option.
- Day-activity clusters covering heritage/creek, Deira, Downtown/Zabeel, Jumeirah, and optional Marina/JBR.
- Roughly 20–30 useful directional route/mode records for the selected sample paths; collect those paths before an all-pairs matrix.
- Applicable RTA fare/product records and supported mandatory-fee treatment.
- At least one supported lower-cost substitute for each paid activity used in the demonstration.

These are initial targets, not records already collected. Expand toward the larger
research targets when 1–7-day acceptance cases need more meaningful choices.
Count records by actual place/branch, not repeated marketing pages or aliases.

### Candidate Queue

| Cluster | Candidates to investigate | Data emphasis |
| --- | --- | --- |
| Heritage/creek | Al Fahidi area, Al Seef, Al Shindagha Museum, abra crossing | Culture, walking sequence, source-backed admission/fare rules |
| Deira | Gold/Spice Souk areas and nearby meal options | Free activity evidence, pedestrian access, local food |
| Zabeel/Downtown | Dubai Frame and supported public promenades | Ticket tier, operating hours, cross-area transfer estimates |
| Jumeirah/coast | Public beach access and neighborhood experiences | Access rules, seasonal guidance, transport/rest allowances |
| Marina/JBR | Public promenade/beach candidates | Optional alternative cluster; avoid unnecessary cross-city travel |
| Additional culture | Etihad Museum or other Dubai Culture venues | Primary operator details and affordable substitutions |

**Museum of the Future is suspended from active seed selection for now.** Its
official page currently reports temporary closure of exhibitions. Keep it in a
discovery queue and recheck reopening/date applicability before enabling it.
Retail/program access is not evidence that the main museum exhibition is open.

## 3. Source Discovery Findings

Nineteen bounded public-page checks were performed during this planning work:
13 returned HTTP 200 and 6 were unavailable through timeout, DNS failure, or 403.
The [CSV inventory](phase-1-source-register.csv) records every attempted page and
the next collection action. Detailed findings are in
[research section 15](research.md#15-phase-1-focused-source-research).

- RTA's nol page again exposed the regular Silver and Red Ticket zone fare table.
- The Museum of the Future page exposed a closure notice that affects catalog eligibility.
- Al Fanar's menu exposed named dishes and AED amounts, with branch context; its catering prices must not become ordinary meal allowances.
- Zaroob's page exposed branch hours and a directly linked menu PDF; PDF prices remain to be reviewed.
- Rove exposed Dubai property names and offers; a “from” promotion is not a dated room quote.
- Premier Inn exposed its Dubai directory and room descriptions; quoted prices/fees for selected dates are still missing.
- Dubai Frame's official ticket page was reachable but exposed no useful ticket amount in the fetched HTML.
- Dubai Culture, Al Shindagha's English page, and RTA taxi access timed out. DET legislation returned 403. These remain manual-review tasks.
- Arabian Tea House and an Operation Falafel candidate domain did not resolve in the checks. Their official URLs must be identified before use.

Published snippets are observations for curation, not a ready production catalog.
No general hotel-price range, taxi tariff, GTFS feed, or live crowd measure has
been established by these checks.

## 4. Collection Order

1. **Create source and area registers.** Assign stable IDs, publishers, URLs, retrieval/review dates, and usage notes. Review the source's identity and relevance.
2. **Collect high-value attraction facts.** Start with the sample's clusters and free/cheaper substitutes. Check identity, access, hours, closure notices, and ticket conditions.
3. **Collect branch-specific food inputs.** Obtain operator menus; separate dish, complete-meal, group/catering, and promotional pricing.
4. **Sample accommodation consistently.** Collect comparable dated room observations with occupancy, stay nights, inclusions, and mandatory fees.
5. **Prepare transport evidence.** Curate fare products and the directional paths actually needed by the sample; keep uncertain route times broad and labeled.
6. **Normalize, validate, and review.** Separate unknown facts from estimates and reject unsupported active records.
7. **Publish one fixed snapshot.** Generate file checksums and coverage metadata; planning/revisions use this immutable version.
8. **Implement domain checks against it.** Budget arithmetic and schedule feasibility follow the source/quantity decisions established during curation.

Do not wait for complete portal/API coverage or implement city-wide ingestion
before the first useful catalog is reviewable.

## 5. File Design and Record Ownership

| File | Canonical content |
| --- | --- |
| `areas.json` | Stable area IDs/names, reviewed context, optional coordinates, and source/estimate metadata |
| `places.json` | Place/branch IDs, area links, categories, interests, visit-duration assumptions, hours/access evidence, and price IDs |
| `prices.json` | Canonical ticket, meal, accommodation, transport, and fee amounts/ranges with units and applicability |
| `accommodation.json` | Property/area options, occupancy basis, room type, nightly-price reference, and fee/inclusion assumptions |
| `routes.json` | Directional origin/destination IDs, supported mode, duration range, estimate method, and optional price reference |
| `transport_fares.json` | Ticket/card products, zone fare rules, acquisition costs, transfer/eligibility conditions, and evidence |
| `sources.json` | Publisher/origin, URLs, retrieval/review dates, effective dates if known, and licensing/usage notes |
| `manifest.json` | Schema/dataset version, publication date, record counts, file hashes, coverage, and review exclusions |

Add `areas.json` and `prices.json` to the original six-file plan: Phase 0 place
records already reference area/price IDs, and the catalog port includes price
lookup. Those IDs need canonical records for reliable validation.

Keep each price once in `prices.json`. Storage records can reference its ID;
the JSON adapter hydrates nested `PriceEstimate` values for Phase 0's
`AccommodationOption` and `RouteEstimate`. Avoid duplicate master prices with
independent update dates.

Store inactive/discovery-only entries separately from the records available to
planning, or use an explicit ingestion eligibility flag before hydration. A
closure notice must not be hidden in free-text notes while the place stays active.

## 6. Required Evidence by Data Type

| Type | Collect | Do not infer |
| --- | --- | --- |
| Attraction | Operator, location/area, entrance reference, normal hours, date exceptions, ticket tier, age conditions, booking requirement | That a known landmark is open or free; current crowd levels |
| Restaurant | Exact branch, cuisine, hours, menu date/source, item/meal composition, drink/fee treatment | That catering/group prices equal a normal meal; that one branch's hours apply to all |
| Accommodation | Property/area, sampled travel dates, room type, adult occupancy, nights, price scope, cancellation/meal/fee inclusions | Availability for the user's dates; a promotion as a typical final price |
| Route | Origin/destination, direction, mode, access/wait/transfer/egress assumptions, duration bounds, coordinate origin | A road route as transit; a property-to-station distance as a journey time |
| Fare/fee | Product, quantity basis, zones/eligibility, included fees, effective date if published | Fare caps, free transfers, discounts, or taxes that have no applicable evidence |

For primary/API facts, record source IDs and review/retrieval dates. For curated
estimates, record the repeatable method and assumptions. `unknown` remains unknown;
zero is reserved for source-backed free access or an explicitly supported zero cost.

## 7. Sampling Methods

### Meal Allowances

Select several comparable branch/menu observations per price band. Specify the
meal composition, drinks, and published fee treatment. Use a low/high planning
range with a documented aggregation rule. Keep fixed-price dishes, “from” items,
market-price items, and group trays distinct. Unknown market prices cannot become
zero-priced activities or meals.

### Accommodation Ranges

For each initial area, aim for two relevant properties sampled on two declared
travel-date sets: roughly 16 comparable observations across four areas. Use one
room and a consistent adult occupancy basis, and record whether totals are per
night or per stay. Capture taxes/tourism fees and inclusions when published.

These observations support a **sample-derived planning band**, not a representative
market price or guaranteed inventory. If dynamic prices cannot be collected,
keep a provisional estimate with a transparent method; do not present a homepage
headline as a confirmed quote.

### Transport Durations

Prioritize same-cluster walking legs and the inter-area journeys in the sample.
Record both directions when needed. Combine supported access/wait/transit/transfer
components; label manually chosen buffers. A distance-only heuristic remains a
broad fallback, not RTA-verified routing. No paid Google routing is required.

### Mandatory Fees

Seek applicable RTA product acquisition costs and primary hotel/DET fee evidence.
Known mandatory charges are explicit budget lines. If a fee is uncertain, show
that uncertainty and use a documented supported allowance where possible; do not
silently omit it or claim that a generic contingency verifies it.

## 8. Phase 0 Contract Gaps to Resolve in P1

Review these before publishing data; implement only the fields needed by the
selected records and checks.

| Gap | P1 decision |
| --- | --- |
| No area-record model | Add a small area ingestion model so area references resolve |
| No ingestion envelopes/manifest | Add versioned file schemas, record counts, and checksums |
| Active versus closed/discovery-only places | Model planning eligibility and source-backed availability explicitly |
| Opening-hour exceptions are currently free text | Add structured date exceptions where needed for `KNOWN_CLOSURE` checks |
| Price conditions are currently free text | Add applicable date/product/occupancy fields needed to select the correct price; keep unsupported fields unknown |
| Fare products are not yet modeled | Add only the RTA product/zone/transfer fields supported by reviewed records |
| Nested price objects versus canonical price IDs | Resolve references in the adapter; keep one canonical price record |

When shared output models change, regenerate the API contract and run its drift
check. Do not add live hotel APIs, a geocoder, or a database migration merely to
solve small JSON-ingestion needs.

## 9. Publication and Completion Gates

Before a record is active:

- Its identity and area/price/source references resolve.
- Critical hours/access/price claims have usable evidence or explicit permitted estimates.
- Known closures and applicability conflicts exclude it from the relevant plan.
- Monetary ranges, currency, quantity basis, dates, and coordinates validate.
- Reused names/coordinates have been reviewed rather than automatically merged.
- Source usage terms and attribution requirements are recorded.

Before Phase 1 is complete:

- The sample can obtain supported attractions, food, stays, and travel estimates from one local snapshot.
- Lower-cost substitutions are available and source-backed.
- Budget rules reconcile cost lines and prevent per-room/per-person/shared-vehicle mistakes.
- Schedule rules identify overlap, known closures, insufficient transfers, duplicates, and unsupported evidence.
- Dataset/reference/coverage checks and focused rule tests pass.
- A Phase 1 verification report is written under `docs/phase-reports/` with actual counts, source dates, checks, and remaining gaps.

The catalog and rule gates now have recorded [implementation evidence](phase-reports/phase-1-verification.md). Hotel/fee and route inputs remain provisional where primary facts were unavailable. The counts and earlier discovery findings above describe the collection plan; the canonical files and verification report describe the published snapshot. Continue precise sampling and expand coverage as Phase 2 acceptance needs arise.
