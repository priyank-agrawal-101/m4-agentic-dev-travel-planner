# Dubai AI Travel Planner — Data Research and Acquisition Plan

**Research date:** 19 December 2026.  
**Scope:** Dubai trips of 1–7 days, AED budgeting, LangGraph, and a curated local-data baseline.  
**Related documents:** [problemStatement.md](problemStatement.md) and [architecture.md](architecture.md).

**Frontend decision:** Next.js on Vercel with a separate Python/FastAPI backend. All data acquisition, external-provider keys, catalog storage, and planning remain server-side. Streamlit is optional for local debugging; it is not a data-pipeline dependency.

**Phase 1 execution plan:** [phase-1-data-collection-plan.md](phase-1-data-collection-plan.md).  
**Focused source inventory:** [phase-1-source-register.csv](phase-1-source-register.csv).  
**Published Phase 1 snapshot:** [catalog guide](../data/curated/README.md), [source review](phase-reports/phase-1-source-review.md), and [verification](phase-reports/phase-1-verification.md). The findings below preserve the initial research; the report records subsequent collection and provisional limitations.

## 1. Recommended Data Strategy

Use a small, source-backed local catalog as the primary dataset. Collect attraction facts and published prices from official sources, keep accommodation and meal expenses as documented AED ranges, and prepare transport estimates from curated area connections and RTA information. Add external data only where it improves the demonstration without making it fragile.

The MVP must work without paid Google Maps APIs and without live travel-data calls. External-data-free operation does not remove the need for the configured LLM; a fixture-only demonstration is a separately labeled mode.

### 1.1 Acquisition Methods

| Method | What it provides | Use in this project |
| --- | --- | --- |
| Manual curation from primary sources | Verified-at-review attraction facts, opening-hour references, published fares/prices | Primary MVP method |
| Public downloadable datasets | Coordinates, transport infrastructure, geography, and other licensed records | Import only specific datasets with confirmed coverage and reuse terms |
| Bounded open-data API queries | OSM places and supported weather forecasts | Optional enrichment with caching and fallback |
| Offline OSM regional extracts | Larger, reproducible geographic datasets | Later alternative to relying on public query servers |
| Permission-compatible web extraction | Structured facts from pages that allow the intended access | Maintenance-time option; not unrestricted runtime scraping |
| User-supplied facts | Existing hotel, paid activities, arrival times, known costs | Accept with clear `user_provided` origin and validation |
| Documented estimates | Meal allowances, hotel ranges, uncertain transfer times | Necessary MVP inputs; explicitly labeled estimates |
| Partner or commercial APIs | Live hotel offers, routing capacity, richer place information | Deferred; not required or enabled in the MVP |

The LLM interprets and organizes supplied evidence. It is not a source of factual ticket prices, coordinates, hotel availability, or exact transport times.

### 1.2 MVP Coverage Targets

These are proposed dataset targets, not records already collected:

- 25–40 attractions and experiences spanning culture, beaches, architecture, shopping, and free/low-cost activities.
- 15–25 meal options or local-food examples, plus a meal-allowance table for unscheduled meals.
- 6–8 accommodation areas with source-backed context and estimated nightly ranges; named properties are optional.
- Practical coverage across areas such as Al Fahidi/Bur Dubai, Deira, Downtown, Jumeirah, Dubai Marina/JBR, and Al Barsha.
- Enough short activities and free alternatives to produce a 1-day plan and revise an over-budget plan.
- A small directional area-to-area travel matrix for relevant modes, with uncertainty and component assumptions.
- RTA fare/product records, price-unit definitions, source references, and refresh metadata.

Prefer fewer reviewed records to many incomplete entries. Keep at least one supported lower-cost alternative for each major paid activity category used by the demo.

## 2. Research Evidence and Access Status

Public documentation and pages were requested during preparation of this document. A successful HTML request establishes access to that page, not the completeness of its data or permission to reuse all its content.

| Source | Observed access | What was established | Remaining work |
| --- | --- | --- | --- |
| [RTA nol fares](https://www.rta.ae/wps/portal/rta/ae/public-transport/Nol-Fares) | HTTP 200 | Published zone/product fare table is accessible | Recheck applicable product, eligibility, transfer conditions, and travel-date changes |
| [Overpass API documentation](https://wiki.openstreetmap.org/wiki/Overpass_API) | HTTP 200 | Read-only OSM query API and instance-specific usage policies | Select a policy-compatible instance before integration |
| [Nominatim usage policy](https://operations.osmfoundation.org/policies/nominatim/) | HTTP 200 | Rate limits, forbidden uses, and specific LLM-generated integration restrictions | Excluded from the default design; use stored coordinates |
| [OSM copyright](https://www.openstreetmap.org/copyright) and [tile policy](https://operations.osmfoundation.org/policies/tiles/) | HTTP 200 | ODbL attribution obligations; public tiles have separate service restrictions | Record attribution and review any chosen map provider |
| [Geofabrik GCC extract](https://download.geofabrik.de/asia/gcc-states/index.html) | HTTP 200 | GCC regional downloads available under ODbL | Filter Dubai and choose appropriate tooling if this option is adopted |
| [Open-Meteo docs](https://open-meteo.com/en/docs), [terms](https://open-meteo.com/en/terms), and [pricing](https://open-meteo.com/en/pricing) | HTTP 200 | Forecast parameters, free non-commercial service limits, and attribution requirements | Integrate only for supported dates and permitted use |
| [OSRM API documentation](https://project-osrm.org/docs/v5.24.0/api/) | HTTP 200 | Road-route and matrix API formats | Hosted endpoint permissions, regional coverage, and profiles are not established |
| [openrouteservice plans](https://openrouteservice.org/plans/) | Redirected to a successfully fetched JavaScript application | Account/plans page exists | Current free quotas and conditions were not readable in the fetched HTML |
| [Wikidata data access](https://www.wikidata.org/wiki/Wikidata:Data_access) | HTTP 200 | Structured data is CC0; several access methods exist | Assess Dubai record coverage and references |
| [Dubai Frame](https://www.dubaiframe.ae/) | HTTP 200 | Official site reachable | No reliable ticket-price extraction established from the fetched page |
| [Al Shindagha Museum](https://alshindagha.dubaiculture.gov.ae/) | HTTP 200 after redirect to the Arabic site | Official site reachable | Review the relevant language/ticket page manually |
| [Visit Dubai places](https://www.visitdubai.com/en/places-to-visit) | HTTP 403 | Automated access blocked in this research attempt | Read manually; do not bypass the block |
| [Burj Khalifa](https://www.burjkhalifa.ae/) | HTTP 403 | Automated access blocked in this research attempt | Review the official ticket flow manually |
| [Dubai Pulse](https://www.dubaipulse.gov.ae/) and [Digital Dubai data](https://www.digitaldubai.ae/data) | Requests timed out | No current dataset/API availability verified | Inspect the catalog manually before selecting a dataset |

Initial discovery did not establish attraction ticket prices, hotel quotes, restaurant menus, a Dubai GTFS feed, or live crowd data. The RTA sample fares below were visible in the official table. Subsequent Phase 1 checks in section 15 add operator-menu observations, hotel-directory evidence, and an important closure notice; they do not yet constitute a reviewed active catalog. Recheck service policies when implementing an integration.

## 3. Attractions, Neighborhoods, and Cultural Experiences

### 3.1 Visit Dubai and Official Operators

Use [Visit Dubai](https://www.visitdubai.com/) for discovery, neighborhood context, activity categories, and identifying the official operator. Prefer each attraction's own site for tickets, opening times, access rules, age eligibility, and closures.

Candidate primary sources include:

- [Dubai Culture](https://dubaiculture.gov.ae/) and [Al Shindagha Museum](https://alshindagha.dubaiculture.gov.ae/) for cultural experiences.
- [Dubai Frame](https://www.dubaiframe.ae/) for its published visitor/ticket information.
- [Burj Khalifa](https://www.burjkhalifa.ae/) and [Museum of the Future](https://museumofthefuture.ae/) for operator-specific visiting and ticket details.
- [Dubai Municipality](https://www.dm.gov.ae/) for relevant public parks/beaches and municipal information where published.

These are source candidates, not confirmed open APIs. A public webpage is not automatically an openly licensed dataset. Record factual summaries and citations, avoid copying substantial descriptions/images, and check intended reuse before bulk acquisition.

### 3.2 Fields to Collect

For each place, collect a stable internal ID, name, category, neighborhood, interests, typical visit duration, coordinates if supported, accessibility notes if published, opening-hour evidence, admission-price basis, booking requirements, and sources.

Separate published facts from editorial estimates. For example, an official closing time is a sourced fact; a suggested 90-minute visit or lower-crowd morning slot is usually a planning estimate. Store date-specific exceptions separately from normal weekly opening hours.

### 3.3 Public Dubai Data Portals

Investigate Dubai Pulse and Digital Dubai for tourism, public facilities, geographic boundaries, and transportation datasets. For each candidate dataset, verify publisher, license, last update, format, geographic scope, whether access is anonymous or authenticated, and whether records actually contain useful place-level fields.

Possible acquisition forms are CSV/JSON downloads, GIS files, or documented APIs. Do not guess API URLs or assume all public catalog records are free to download. The current research attempt did not verify a particular attraction or transport dataset, so portal access is an optional discovery task rather than an MVP dependency.

## 4. Restaurants, Local Food, and Place Coordinates

### 4.1 Curated Restaurant and Food Catalog

Use official restaurant menus or direct operator pages for cuisine, location, and published menu prices when available. Record a few local-food examples and neighborhood options relevant to the itinerary rather than attempting city-wide restaurant coverage.

Keep restaurant identity separate from meal cost. A menu item price does not establish the price of a complete meal, and a location record does not establish dietary suitability. Use meal ranges with assumptions about portions, drinks, and fees; explicitly unknown dietary/accessibility attributes remain unknown.

For robust fallback, maintain `budget`, `mid_range`, and other justified meal allowances by meal type. Document how ranges were formed from dated samples. Avoid treating menu snapshots as real-time prices.

### 4.2 OpenStreetMap / Overpass

[Overpass](https://wiki.openstreetmap.org/wiki/Overpass_API) queries the OSM database for features by tags and geography. Useful tags include `tourism=museum`, `tourism=attraction`, `amenity=restaurant`, `amenity=cafe`, `tourism=hotel`, and relevant beach/park tags.

Useful response fields include OSM element type/ID, name, coordinates or way/relation center, cuisine, address, website, and `opening_hours` where supplied. Coverage varies: restaurant prices, ratings, current availability, and reliable crowd levels are not guaranteed fields.

OSM geometry centers can differ from visitor entrances. Preserve the coordinate origin and avoid over-precise pedestrian access estimates from a polygon center.

#### Instance Selection Matters

The documentation lists different policies for different public Overpass instances. At the research date, the main `overpass-api.de` listing strongly discouraged applications that only consume OSM data and described commercial use as generally outside its policy. Other listed operators publish different terms. The `private.coffee` listing described use in any project and requested advance notice for large-scale use; that listing is a candidate, not an irrevocable service guarantee.

Therefore:

1. Leave `OVERPASS_ENDPOINT` unset by default.
2. Read the selected operator's current terms and coverage before using it.
3. Prefer small, cached, preparation-time queries over requests for every user plan.
4. Do not evade throttling by rotating instances or IP addresses.
5. Use an offline regional extract if repeated or larger-scale acquisition is needed.

There is no universal Overpass free quota that can safely be applied to every instance.

#### Example Bounded Discovery Query

This illustrative query covers part of central Dubai, not the entire city. It has not been executed as part of this task.

```overpass
[out:json][timeout:20];
(
  nwr["tourism"~"^(museum|attraction)$"](25.18,55.25,25.28,55.36);
  nwr["amenity"="restaurant"](25.18,55.25,25.28,55.36);
);
out tags center;
```

The bounding box order is south, west, north, east. Use fixed, validated query templates rather than arbitrary LLM-written queries. Limit response size and narrow the area when result sets are too large. Filter actual Dubai membership, normalize coordinates, deduplicate, then review records before adding them to the catalog.

### 4.3 Geocoding Options and Nominatim Restrictions

For the MVP, store coordinates in the catalog and use OSM feature coordinates for discovered places. No free-form geocoding is necessary to plan a trip from a known Dubai catalog.

The [public Nominatim policy](https://operations.osmfoundation.org/policies/nominatim/) currently requires identifying headers and attribution, imposes an absolute maximum of one request per second, forbids autocomplete and systematic downloading of all places in an area, and limits recurring/long-running bulk scripts to four requests per minute. Results must be cached as required by that policy.

Its LLM section adds restrictions on generic integrations automatically built or offered by no-code, low-code, and vibe-coding platforms, and permits use only where the application developer has made a deliberate, informed decision and is responsible for compliance. This is more specific than a blanket prohibition on all AI applications.

**Project decision:** do not automatically integrate the public Nominatim service. If free-form address lookup becomes necessary later, assess a self-hosted geocoder or a provider with explicit terms for the intended use. Do not use public Nominatim for place discovery, autocomplete, or bulk Dubai POI harvesting.

### 4.4 Offline Geographic Data

[Geofabrik's GCC extract](https://download.geofabrik.de/asia/gcc-states/index.html) provides regional OSM downloads, including PBF and other geospatial formats. The fetched page reported a PBF on the order of hundreds of megabytes, so this is larger than needed for the first curated demo.

Later, filter the extract to Dubai and relevant tags using tools such as Osmium or PyOsmium, normalize selected records, and publish a small application snapshot. This avoids dependence on a public query server but adds download, processing, update, and licensing responsibilities.

Preserve OSM provenance and keep OSM-derived data distinguishable from independently curated records. Review ODbL obligations before distributing a combined derived database; do not assume every mixed dataset can be relicensed as unrestricted project data.

### 4.5 Wikidata

[Wikidata](https://www.wikidata.org/wiki/Wikidata:Data_access) can supply stable entity IDs, names, coordinates, classifications, and official-website links. Structured Wikidata data is CC0. Use it for secondary identity enrichment and cross-checking, not current ticket prices or opening hours.

Possible methods are bounded SPARQL queries, entity JSON, or documented APIs. Cache results, respect service limits, and prefer references to primary sources. A Wikidata coordinate or label alone does not establish visit feasibility.

## 5. Routes, Transportation, and Travel Durations

### 5.1 Curated Travel-Time Matrix — MVP Choice

Maintain a compact directional matrix connecting the accommodation areas and attraction clusters actually used by the demo. For each pair and mode, record a low/high duration range, assumptions about walking/waiting/transfers, source/method, and review date.

An area-level estimate is approximate; it is not a precise door-to-door journey. Add a last-mile allowance when a supported method exists. Do not present manually estimated times as RTA-verified or traffic-aware.

If only coordinates exist, a documented heuristic may provide a broad fallback. Straight-line distance is not road distance; an adjustment factor or average speed is an editorial assumption. If uncertainty prevents a defensible schedule, choose a closer supported alternative or flag an unresolved logistics issue.

### 5.2 Official RTA Information

Use [RTA](https://www.rta.ae/) for nol products, published fares, metro/tram/bus context, operating information, and route/map references. Manually curate applicable facts with citations rather than assuming an unrestricted public routing API exists.

The retrieved [nol fare table](https://www.rta.ae/wps/portal/rta/ae/public-transport/Nol-Fares) showed these regular adult fare examples:

| Zones traveled | Silver card fare (AED) | Regular Red Ticket fare (AED) |
| --- | ---: | ---: |
| Within one zone | 3.00 | 4.00 |
| Two adjacent zones | 5.00 | 6.00 |
| More than two zones | 7.50 | 8.50 |

These are product-specific published fares, not a complete trip-cost model. Recheck the official page before publishing the dataset. Card/ticket purchase costs, transfer conditions, concessions, minimum balances, passes, special services, and changes over time need separate records.

Do not charge a new fare for every vehicle segment if valid transfers are covered by the selected product, and do not apply a fare cap or pass without evidence. Zone count must include the actual supported journey, not simply inferred proximity of origin and destination. If zone data is missing, use a disclosed conservative allowance.

For taxis, collect the applicable official tariff components if available: starting fare, distance rate, booking/service surcharges, and relevant conditions. Otherwise store a broad per-vehicle estimate. Rideshare dynamic prices are not verified by this plan.

### 5.3 RTA/Open-Data Timetables or GTFS — Conditional Option

Investigate whether an official, licensed, current GTFS or equivalent timetable dataset is accessible through RTA or Dubai's data portals. No such downloadable Dubai feed was verified in this research.

If a suitable feed is found, validate routes, stops, service calendars, exceptions, and feed dates before using it. A transit-routing engine such as OpenTripPlanner would need both the feed and suitable geographic data. This is a later extension, not an initial dependency.

### 5.4 Open Routing Alternatives

| Option | Useful capability | Constraints and decision |
| --- | --- | --- |
| Self-hosted [OSRM](https://project-osrm.org/docs/v5.24.0/api/) | Road routes, distance/duration matrices | Requires OSM data and hosting; no live traffic or public-transit timetable by default; deferred |
| Policy-permitted OSRM hosting | Lower setup effort for road estimates | Public/demo servers are not automatically suitable app dependencies; terms and Dubai coverage must be checked |
| [openrouteservice](https://openrouteservice.org/plans/) | Documented route/matrix services and transport profiles | Hosted usage typically requires an account/key; exact current free quotas and profile limits need review; optional later |
| Self-hosted GraphHopper or Valhalla | Additional routing profiles and engine choices | Operational setup and profile/data validation required; unnecessary for first MVP |
| Curated ranges plus coordinate heuristics | Practical estimated sequencing | MVP baseline; lower precision is visible in the output |

Routing APIs commonly require coordinate order **longitude, latitude**, whereas stored models may use named latitude/longitude fields. Adapters must convert explicitly. Confirm supported mode/profile rather than treating a car-route result as a walking or transit route.

Software availability, underlying data licensing, hosted service permission, and hosting cost are separate concerns. A free software engine is not a guarantee of a free hosted service.

## 6. Accommodation

### 6.1 Curated Areas and Price Ranges

Recommend accommodation areas rather than guaranteed hotel offers. For each area, record travel relevance, transport access, comfort/price segment, room occupancy basis, estimated nightly AED range, fee treatment, season assumptions, source URLs, and sampled dates.

Construct ranges from dated samples on official hotel websites or other sources whose intended use is permitted. Record check-in/out dates, room type, number of guests, cancellation/meal inclusions, and whether taxes or tourism fees are included. A low advertised headline price is not a representative final stay price.

Keep a sampled quote separate from a generalized estimate. Avoid claiming availability for the user's dates when only a historical sample exists. Named hotels can be suggested with a citation, but an area-level estimate is more robust for the initial project.

Default stay nights to `days - 1` only when there is no contrary user information, and show that assumption. Room count is distinct from traveler count. Unknown occupancy or child-related pricing requires clarification or a documented conservative assumption.

### 6.2 Deferred Hotel APIs

Potential future sources include [Amadeus hotel APIs](https://developers.amadeus.com/) and approved hotel/affiliate partner APIs. Their current Dubai coverage, account requirements, test-versus-production data, charges, redistribution rules, and availability semantics were not verified here.

These are research candidates only. Do not integrate booking-site scraping or assume a test environment contains complete current Dubai inventory. Live offers, reservations, and purchases remain outside the MVP.

## 7. Activity Prices, Meals, Fees, and Budget Rules

### 7.1 Price Record Design

Each record needs:

- Linked place/service ID and cost category.
- AED low/high amount or a supported exact published amount.
- Unit basis: per person, per room-night, per vehicle, per group, or per meal.
- Applicable product/ticket tier, traveler eligibility, dates, and included/excluded fees.
- Source reference, retrieval date, effective date if known, and estimate methodology where applicable.

Treat officially published free entry as a sourced zero. Unknown price is `null`, not zero. A free beach may still require transport, food, equipment, or parking expenses; those are separate lines when relevant.

Use official ticket pages first, source-backed curated estimates second, and supported lower-cost alternatives when evidence is missing. The LLM cannot supply an exact price simply because it recognizes the attraction name.

### 7.2 Estimation Method

For hotel and meal ranges, collect a few comparable dated samples, state what is included, and widen the range for meaningful seasonal or product uncertainty. Record the aggregation rule so future refreshes can repeat it.

Use the upper estimate plus a separately displayed contingency when checking budget feasibility. For the architecture's proposed default, contingency is 10%; it is a planning policy, not a source-derived tax. Known mandatory fees must be modeled directly rather than hidden inside contingency.

No exchange-rate integration is needed initially because requirements and calculations are in AED. If another currency is later accepted, add a separate dated conversion source and preserve the original requested currency.

## 8. Weather, Seasonality, and Crowd Preferences

### 8.1 Open-Meteo — Optional Forecast

[Open-Meteo documentation](https://open-meteo.com/en/docs) describes a no-key forecast endpoint for permitted free use. At the research date, the default forecast covered seven days and `forecast_days` supported up to sixteen days. Actual available coverage depends on the requested product/model and dates.

The [terms](https://open-meteo.com/en/terms) restricted the free service to non-commercial use and stated limits of fewer than 10,000 calls per day, 5,000 per hour, and 600 per minute. [Pricing](https://open-meteo.com/en/pricing) distinguished the free service from commercial customer access and stated no uptime guarantee for the free API. Respect current terms and provide CC BY 4.0 attribution as required.

An illustrative request, not executed during this task:

```text
https://api.open-meteo.com/v1/forecast?latitude=25.2048&longitude=55.2708&daily=temperature_2m_max,precipitation_probability_max&timezone=Asia%2FDubai&forecast_days=7
```

Fetch only when the trip has known dates within supported forecast coverage. Check returned timestamps; do not assume every date requested exists. Cache a Dubai forecast briefly and annotate the retrieval time. Forecasts are uncertain and must not be represented as guaranteed travel conditions.

For distant future dates, use cited seasonal guidance if available and label it seasonal context. Historical weather is not a prediction for the user's future trip. For undated trips or provider failures, retain weather-independent activities and show that no date-specific forecast was used.

### 8.2 Crowd Data

No verified free live crowd-level feed has been identified for this project. OSM, Wikidata, and weather APIs do not provide reliable real-time attraction occupancy.

Use transparent preference heuristics: avoid peak visitor windows where credible guidance exists, prefer alternative neighborhoods, distribute popular stops, and explain the recommendation. Tag these as estimated guidance. Do not use scraped Google popularity data or claim that a beach or attraction will be empty.

If avoiding all crowds is an absolute constraint, explain that it cannot be guaranteed with the available data.

## 9. Web Extraction, Documents, and Optional Media

### 9.1 Permission-Compatible Extraction

Where a source permits the intended access, a maintenance script may extract structured factual fields from HTML, JSON-LD, CSV, or a published PDF. Validate every field against the page and retain a citation/retrieval date.

Check source terms, robots guidance, and licensing; robots permission alone does not grant reuse rights. Use identifying headers, low request volume, response-size limits, and timeouts. Do not bypass HTTP 403 responses, login/paywall restrictions, CAPTCHAs, or technical access controls. Prefer manual review when content is dynamic or extraction is ambiguous.

Do not copy full tourism descriptions or ticket PDFs into prompts. Convert reviewed facts into normalized records. PDFs and menus may be outdated, and OCR/extracted tables can misalign amounts or eligibility categories.

### 9.2 Images and Maps

Images are optional and outside the core data requirement. If added, use licensed media from sources such as Wikimedia Commons and preserve each file's specific attribution/license; Wikidata's CC0 status does not make all linked images CC0.

An itinerary can be demonstrated without a basemap. If a map is added, use a provider compatible with the expected usage and show attribution. The [OSM tile policy](https://operations.osmfoundation.org/policies/tiles/) requires visible attribution, appropriate identifying/referrer information, and compliant caching, and forbids inappropriate heavy use. Do not bulk-download public tiles for an offline demo or assume Streamlit's map helper automatically uses a free, policy-compatible OSM service.

## 10. Normalization, Provenance, and Storage

### 10.1 Catalog Files

| File | Purpose |
| --- | --- |
| `places.json` | Attractions, meal options, place identity, interests, visit durations, hours and price references |
| `accommodation.json` | Area/property recommendations, occupancy basis, dated nightly ranges |
| `routes.json` | Directional area/place connections, mode, time ranges, component assumptions |
| `transport_fares.json` | Product/zone fares, applicable conditions, and acquisition cost references |
| `sources.json` | Publisher, source URL, access/review date, license/terms note, verification status |
| `manifest.json` | Dataset version, schema version, publication date, file checksums, coverage summary |

Separate price records can be introduced when embedding them in their owning files becomes cumbersome. Raw responses and downloaded documents belong in an ignored working/cache directory only when storage is permitted; commit reviewed normalized records and their provenance.

### 10.2 Evidence Metadata

Each source-dependent field should carry or reference:

```text
source_id
origin: official_page | open_dataset | api | manual_estimate | user_provided
evidence_kind: primary_source | api_derived | curated_estimate | assumed
retrieved_at
effective_from / effective_to, if known
last_reviewed_at
review_status: reviewed | provisional | unverified
freshness_status: current | stale | unknown
estimate_method / assumptions, when applicable
license_or_usage_note
```

Keep origin and evidence kind separate: an API response can contain incomplete community-contributed facts, and a manual record can faithfully summarize a primary source. The UI label must reflect the affected field, not simply inherit a high confidence label from the provider.

### 10.3 Import Workflow

```mermaid
flowchart LR
    S[Approved Source or Estimate Method] --> A[Acquire Small Snapshot]
    A --> N[Normalize Fields and Units]
    N --> D[Deduplicate and Link Sources]
    D --> V[Validate Schema and Coverage]
    V --> R[Manual Review of Critical Facts]
    R --> P[Publish Versioned Catalog]
    P --> G[Pin Snapshot for Each Planning Run]
```

Deduplicate primarily by stable external IDs and reviewed cross-source links. Name similarity or nearby coordinates alone are insufficient to merge two businesses. Preserve aliases, original IDs, and field-level source lineage. Prefer primary operator evidence for ticket prices; do not silently overwrite a curated price with an OSM tag or older secondary record.

Validate latitude/longitude, AED amounts, low/high ordering, unit basis, unique IDs, reference integrity, and required category coverage. Reject incomplete records from active planning or mark them discovery-only so they cannot become unsupported scheduled stops.

Use JSON initially. SQLite becomes useful if query volume, refresh history, or retained runs justify it; a vector database is unnecessary for a catalog of this size.

## 11. Refresh, Caching, and Fallback

The following are proposed project review/cache intervals, not provider guarantees or overrides of provider terms:

| Data type | Proposed review/cache interval | Behavior when stale or unavailable |
| --- | --- | --- |
| Attraction identity and neighborhood context | Review every 60–90 days and before a demo | Retain with a stale label unless evidence of closure exists |
| Opening hours and ticket prices | Review within 30 days; check high-risk stops before a demo | Warn, use supported alternatives, or block time/price-critical unsupported claims |
| Hotel sampled ranges | Review monthly and when seasonal assumptions change | Widen/relabel estimate; no availability claim |
| Restaurant/menu samples | Review monthly where practical | Use documented meal allowance instead of an exact menu claim |
| RTA fares and products | Review monthly and on announced changes | Retain only with disclosed date; use conservative allowance if product evidence is inadequate |
| OSM place-enrichment snapshot | Refresh deliberately, roughly monthly if needed | Use existing reviewed catalog; no runtime dependency |
| Curated route matrix | Review every 60–90 days or on network changes | Use broader bounds or choose closer supported stops |
| Open-Meteo forecast | Cache about 1–3 hours, subject to terms | Omit forecast and retain weather-independent plan |

Fallback order is field-specific:

| Field | Preferred source | Fallback |
| --- | --- | --- |
| Attraction identity | Reviewed official/operator record | Reviewed OSM/Wikidata-linked catalog record |
| Coordinates | Reviewed source coordinate or OSM geometry | Approximate reviewed area coordinate with a clear accuracy label |
| Ticket price | Applicable official published price | Supported dated estimate; otherwise replace/flag |
| Accommodation | Dated source-backed room/area estimate | Wider curated range with explicit occupancy/fee assumptions |
| Meal expense | Applicable restaurant/menu estimate | Curated meal allowance |
| Route duration | Supported route/matrix estimate | Curated area connection or documented broad heuristic |
| Transit fare | Applicable RTA product and journey evidence | Conservative curated transport allowance |
| Weather | Supported dated forecast | Seasonal context or no weather claim |

Do not refresh the catalog during a planning/revision loop. Freeze the snapshot and report its version. Optional provider failures produce a visible fallback event, while corrupt core data produces an actionable startup error.

## 12. Implementation Priorities

| Priority | Work | Completion criterion |
| --- | --- | --- |
| P0 | Curate attractions, areas, costs, fares, and source records | Local dataset can support the example request and at least one lower-cost revision |
| P0 | Define units, price ranges, room/meal assumptions, and route estimates | Budget and schedule inputs are explicit and auditable |
| P0 | Add schema/reference/coverage validation and dataset versioning | Invalid or unsupported records cannot enter an accepted plan |
| P1 | Optional Open-Meteo | Supported dates work; unsupported dates and outages degrade gracefully |
| P1 | Policy-reviewed, preparation-time Overpass enrichment | Small queries produce reviewed records with OSM attribution and no runtime dependency |
| P2 | Dubai portal imports or Wikidata identity enrichment | Specific dataset/service coverage and terms are documented before integration |
| P2 | Self-hosted/policy-compatible road routing | Dubai coverage and each supported mode are demonstrated |
| P3 | Licensed timetable feeds and transit engine | Actual feed availability, licensing, calendars, and journey outputs are validated |
| Deferred | Live hotel offers and commercial partner APIs | Separate scope, provider terms, and pricing decision required |

## 13. Open Research Tasks Before Implementation

- Manually review the blocked/dynamic tourism sites and capture relevant attraction facts, prices, and opening-hour references.
- Inspect Dubai Pulse/Digital Dubai for specific useful datasets and document their licenses and access methods.
- Confirm applicable RTA card/product acquisition costs, transfer rules, and zone evidence for the sample journeys.
- Build hotel/meal estimate ranges from documented comparable samples; no such dataset exists yet.
- Select an Overpass operator only if optional enrichment is implemented and its current policy fits the intended usage.
- Verify openrouteservice free-tier quotas and terms if hosted routing is considered; avoid hardcoding unverified numbers.
- Decide whether a map adds enough demonstration value to justify a separate tile-provider dependency.

## 14. Source Register

### Official Dubai and Travel Sources

- [Visit Dubai](https://www.visitdubai.com/) — tourism discovery and neighborhood context; automated places-page access returned 403.
- [Dubai Culture](https://dubaiculture.gov.ae/) — cultural institution source candidate; detailed data not verified in this task.
- [Al Shindagha Museum](https://alshindagha.dubaiculture.gov.ae/) — reachable operator site; ticket details require manual review.
- [Dubai Frame](https://www.dubaiframe.ae/) — reachable operator site; ticket extraction not established.
- [Burj Khalifa](https://www.burjkhalifa.ae/) — official operator source; automated access returned 403.
- [Museum of the Future](https://museumofthefuture.ae/en) — focused check exposed a temporary exhibition-closure notice; see section 15.
- [Dubai Municipality](https://www.dm.gov.ae/) — homepage reachable in focused checks; facility-specific records still require review.
- [RTA nol fares](https://www.rta.ae/wps/portal/rta/ae/public-transport/Nol-Fares) — fare table successfully read.
- [Dubai Pulse](https://www.dubaipulse.gov.ae/) and [Digital Dubai data](https://www.digitaldubai.ae/data) — catalog candidates; research requests timed out.

### Open Data, Mapping, and Weather

- [Overpass API](https://wiki.openstreetmap.org/wiki/Overpass_API) — query capabilities and instance-specific policies.
- [OSM copyright and licensing](https://www.openstreetmap.org/copyright) — data attribution and ODbL.
- [Nominatim usage policy](https://operations.osmfoundation.org/policies/nominatim/) — limits and prohibited/conditional integrations.
- [OSM tile usage policy](https://operations.osmfoundation.org/policies/tiles/) — map-tile service requirements.
- [Geofabrik GCC downloads](https://download.geofabrik.de/asia/gcc-states/index.html) — offline regional data.
- [Wikidata data access](https://www.wikidata.org/wiki/Wikidata:Data_access) — CC0 structured entity data.
- [OSRM API documentation](https://project-osrm.org/docs/v5.24.0/api/) — routing formats; versioned documentation, not a hosted-service permission.
- [openrouteservice plans](https://openrouteservice.org/plans/) — account/plan review required; quotas unverified.
- [Open-Meteo forecast docs](https://open-meteo.com/en/docs), [terms](https://open-meteo.com/en/terms), and [pricing](https://open-meteo.com/en/pricing) — forecast coverage, non-commercial limits, and attribution.
- [Amadeus for Developers](https://developers.amadeus.com/) — deferred hotel-API research candidate; not verified here.

### Architecture References

- [LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api) — shared state, reducers, parallel work, and graph control flow; successfully fetched.
- [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) — checkpointed clarification/resume and replay considerations; successfully fetched.

The initial data pipeline is deliberately small: curate trustworthy records, preserve their provenance, validate them, and publish a fixed snapshot. Expand acquisition methods only after the local-data planner and review loop work end to end.

## 15. Phase 1 Focused Source Research

Additional bounded public-page checks on 19 December 2026 focused on sources that
can supply actual Phase 1 fields. Nineteen pages were attempted: 13 returned HTTP
200 and 6 failed by timeout, DNS failure, or 403. Several pages belong to the same
operator; these counts are access attempts, not independent verified publishers.

The [source inventory](phase-1-source-register.csv) records each attempt, its
field usefulness, limitations, and next action. The
[collection plan](phase-1-data-collection-plan.md) defines the sequence and
publication gates. Reading an operator page does not establish unrestricted bulk
reuse or a guaranteed future price/availability.

### 15.1 Expanded Primary and Operator Sources

| Source | Observed result | Useful data | Collection decision |
| --- | --- | --- | --- |
| [Museum of the Future](https://museumofthefuture.ae/en) | HTTP 200; temporary exhibition-closure notice | Current availability notice and operator identity | Suspend from active seed; recheck applicable reopening evidence |
| [Dubai Culture](https://dubaiculture.gov.ae/) | Timeout | Candidate venue/heritage authority | Manual review; no venue facts established by this request |
| [Al Shindagha English page](https://alshindagha.dubaiculture.gov.ae/en/Pages/default.aspx) | Timeout | Candidate cultural-venue details | Manual review; earlier root-page access does not verify current hours/tickets |
| [Dubai Frame](https://www.dubaiframe.ae/) and [official ticketing](https://ticketingsales.dubaiframe.ae/) | Both HTTP 200; ticketing HTML had no useful amount | Operator identity and official ticket-flow link | Review ticket tier/date/price manually; no exact ticket amount established |
| [Dubai Municipality](https://www.dm.gov.ae/) | HTTP 200 homepage | Authority for municipal parks/beaches and applicable rules | Find facility-level pages before creating access/hour records |
| [RTA nol fares](https://www.rta.ae/wps/portal/rta/ae/public-transport/Nol-Fares) | HTTP 200; zone fares visible again | Product-specific published fares | Preserve card/zone applicability; separately collect transfers and acquisition costs |
| [RTA taxi page](https://www.rta.ae/wps/portal/rta/ae/public-transport/taxi) | Timeout | Candidate tariff/service information | Manual review; no current tariff established |
| [Al Fanar](https://www.alfanarrestaurant.com/) and [menu](https://www.alfanarrestaurant.com/menu) | Both HTTP 200; branch context and named AED dishes visible | Branches, hours, food identity, item prices | Collect by branch/product; separate ordinary meals from catering/group offers |
| [Zaroob](https://www.zaroob.com/) | HTTP 200; branches/hours and a linked menu PDF | Branch identity/hours and official menu location | Review PDF date, items, and fee treatment before deriving meal ranges |
| [Rove Hotels](https://www.rovehotels.com/en/) | HTTP 200; Dubai properties and promotional offers | Property/area candidates | Collect dated comparable room samples; “from” offers are not confirmed quotes |
| [Citymax Hotels](https://www.citymaxhotels.com/) | HTTP 200 with sparse HTML | Operator discovery only | Manual/property-page review; no rate or occupancy evidence established |
| [Premier Inn](https://mena.premierinn.com/en/), [Dubai directory](https://mena.premierinn.com/en/hotel-directory/dubai/), and [rooms](https://mena.premierinn.com/en/our-rooms/) | All HTTP 200; named properties and room descriptions visible | Property candidates and room-type occupancy | Collect actual dated price/fee samples; verify applicability to the selected property/room |
| [DET legislation](https://www.dubaidet.gov.ae/en/legislative-news) | HTTP 403 | Candidate mandatory-tourism-fee authority | Manual review; do not infer charges or bypass the block |

An Arabian Tea House candidate URL and an Operation Falafel candidate URL did not
resolve. Identify their official URLs through reliable operator/tourism references
before adding them as sources. DNS failure does not prove that the business is closed.

### 15.2 Facts That Affect the Collection Plan

**Availability needs its own gate.** The Museum of the Future page stated that
exhibitions are temporarily closed while an online retail store and selected
experiences remain available. Those other services do not establish exhibition
access. Record the notice and review date, exclude the main exhibition from the
active seed, and recheck before supporting future visits.

**Menu prices need branch/product context.** The Al Fanar menu page displayed an
Al Barsha Pond Park context and named item amounts, including Grilled Sea Bream
AED 82, Al Fanar Salad AED 38, and Legaimat AED 28. These are observed item amounts,
not complete-meal allowances or guaranteed future prices. The same operator's
homepage showed catering tiers; they must not be substituted for ordinary dining
costs. “From” and market-price items require separate handling.

**Linked PDFs are a useful collection method.** Zaroob linked its menu directly
from the operator page. The [linked PDF](https://www.zaroob.com/_files/ugd/08645d_fe90b102bc794949bf1c0a4442fab102.pdf)
was identified but not downloaded or price-validated in this research. Review its
date, branch scope, and table structure before using it; do not infer dietary
suitability from a restaurant name.

**Hotel context is not hotel pricing.** Rove exposed properties in relevant areas
such as Bur Dubai, Deira, Downtown, and Marina, plus a “from” promotion. Premier
Inn's Dubai directory exposed properties and station-proximity claims, and its
room descriptions included a maximum of two adults for an indicated room type.
These facts help select sample candidates; they do not establish date-specific
room rates, final fees, every room's capacity, or a transit journey duration.

**Transfer/fee evidence is still missing.** RTA's basic fare table was accessible,
but current taxi tariff, complete transfer conditions, hotel/tourism-fee rules,
and guaranteed future ticket availability remain open collection tasks. Keep
unsupported amounts unknown or use transparent supported estimates.

### 15.3 Storage and Model Decisions for Phase 1

Add `areas.json` and `prices.json` to the planned curated files. Phase 0 places
already carry `area_id` and `price_ids`, and price lookups need canonical records.
The adapter can resolve price references into nested domain objects without
duplicating independently maintained amounts.

Add small ingestion/manifest schemas and only the availability, date-exception,
price-applicability, and fare-product fields needed by reviewed records. Known
closures cannot remain merely descriptive text if scheduling must check them.
Separate discovery-only/suspended records from the active planning catalog.

Proceed with manual source-backed curation first. Optional weather, Overpass,
geocoding, live hotel offers, and full routing/timetable integration remain outside
the required acquisition path. Phase 1 completion requires a validated snapshot
and tested deterministic rules, not just a longer source list.
