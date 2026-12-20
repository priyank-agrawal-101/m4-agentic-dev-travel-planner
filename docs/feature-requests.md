# Future feature requests

Requested on 20 December 2026. These four features are recorded for future work and
are not implemented in the current release. PDF itinerary download is implemented
separately and remains available alongside JSON and Markdown.

## FR-01 — Currency switcher: AED, USD and INR

**Status:** Requested / deferred.

Let the user switch the displayed itinerary costs and budget between AED, USD and
INR. Keep AED as the authoritative planning and constraint currency. Currency
switching must not generate another plan or change the stored itinerary.

Start with configurable fixed exchange rates if a live exchange-rate provider is
not available. Label these as fixed/indicative rates and show their effective date.
Alternatively fetch current exchange rates from a selected provider, record the
provider and retrieval time, cache the rate snapshot and use an explicitly labeled
fixed fallback if that provider fails. Choose the provider or fixed values during
implementation; no exchange rate is assumed in the current application.

Acceptance:

- Switcher offers AED, USD and INR and updates totals, categories, stay and stop costs
  consistently from one rate snapshot.
- Budget entry clearly identifies its currency; if non-AED entry is supported, the
  backend normalizes it once to AED and preserves the original entered amount/rate.
- Show currency symbols/codes, appropriate precision and the rate/effective date.
  Rounding must not obscure the authoritative AED budget check.
- Clearly distinguish live, cached and fixed rates, including fallback behavior.
- Exports retain the base AED amounts and identify any converted values and rate used.

## FR-02 — Internet search for current events and timely information

**Status:** Requested / deferred.

Add a bounded internet-search tool to find real-time Dubai events, exhibitions,
festivals and recent venue/closure updates relevant to the trip dates and interests.
Use retrieved information as grounded planning evidence alongside the curated
catalog. Resolve event dates, venue/location, official source and admission-price
applicability before recommending an event as feasible.

Acceptance:

- Search is limited to the destination and the user's travel dates; undated requests
  do not claim an event will be available for that trip.
- Recommendations identify the source link, retrieval time, event date/time, venue
  and what remains unconfirmed. Prefer official organizers/operators when available.
- Unknown event prices are not treated as free, and unsupported travel/time
  assumptions remain visible to deterministic review.
- Bound search calls, timeouts and result sizes; provider failure preserves a working
  local-catalog plan with an explicit fallback.
- Source inspection and exports include the event evidence. Search content cannot
  override user constraints or deterministic budget/schedule checks.

## FR-03 — Weather and temperature

**Status:** Requested / deferred; related to planned optional Open-Meteo enrichment.

Show daily Dubai weather and temperature, with Celsius as the initial unit, and use
it to help assess outdoor activities and suggest supported indoor alternatives.
Include relevant conditions such as precipitation probability and heat advisories
when the chosen provider supports them.

Acceptance:

- Forecasts are tied to actual travel dates, location and the provider's supported
  forecast horizon. Undated/out-of-horizon trips show unavailable data or clearly
  labeled historical/seasonal guidance, never a fabricated forecast.
- Display temperature, conditions, provider and retrieval time with accessible text.
- Weather can inform suggestions without silently changing hard requirements.
- Timeouts/provider outages preserve the itinerary and show a clear unavailable state.
- PDF/JSON/Markdown exports identify the weather data's time and limitations.

## FR-04 — Map visualization

**Status:** Requested / deferred.

Add an interactive day-by-day map of scheduled attractions, named venues and the
accommodation area, connected to itinerary day selection and source details.
Differentiate exact reviewed venue coordinates from area-level or route estimates.

Acceptance:

- Selecting a day displays its supported stops in itinerary order; selecting a marker
  opens that stop's details without generating another plan.
- Use available curated coordinates. Do not invent coordinates for generic meals or
  imply an accommodation-area recommendation is a booked hotel address.
- Route lines, if shown without a navigation provider, are labeled schematic rather
  than live navigation. Choose the map/tiles provider and its attribution at build time.
- Map remains usable on mobile and by keyboard, with a textual itinerary alternative.
- Map/provider failure preserves the itinerary and existing exports. A printable map
  can be considered later without blocking the initial interactive-map feature.

## Delivery notes

Currency can start with fixed rates and no network dependency. Search and weather
need dated-input handling, provider limits and freshness/fallback evidence. Mapping
can start with the reviewed coordinates already in the catalog. Provider selection,
API credentials, costs and implementation order remain future decisions; these
requests do not block current local acceptance or the pending hosting verification.
