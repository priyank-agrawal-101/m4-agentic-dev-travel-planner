# Curated Dubai Catalog

Canonical, offline planning inputs are published as `dubai-seed-2026-12-19.1`
with schema `1.1.0`. Source pages were reviewed on 19 December 2026 UTC;
implementation verification finished on 20 December in Asia/Kolkata.

| File | Records | Ownership |
| --- | ---: | --- |
| `areas.json` | 6 | Named planning clusters; no administrative-boundary or entrance-coordinate claim |
| `places.json` | 13 | 10 active attractions, 1 restaurant branch, 2 excluded candidates |
| `prices.json` | 44 | Single canonical record per admission, dish, meal allowance, room, fee or fare |
| `accommodation.json` | 4 | Area options referencing room and mandatory-charge allowance IDs |
| `routes.json` | 28 | Directional route/mode estimates referencing canonical transport prices |
| `transport_fares.json` | 6 | Regular Silver/Red products, acquisition references and credit/cash treatment |
| `sources.json` | 19 | Publishers, URLs, retrieval dates, reviewed fields and usage limitations |
| `manifest.json` | 1 | Version, file checksums/counts, coverage and exclusions |

`JsonCatalog.load(path)` verifies checksums, schemas, references, units, evidence
and coverage, then builds an immutable `CatalogSnapshot`. Construct it once at
the composition root and reuse it for every agent and revision in that run.
An explicit subsequent load creates a new snapshot; existing runs never change.

ID, price and `(origin, destination, mode)` lookups use read-only dictionaries.
Area lists and interest-to-place ID sets are precomputed. Price objects are
hydrated once and shared by accommodation and route records. Reads make no file
or network calls. Missing IDs/routes raise `RecordNotFoundError`; no runtime
route guessing or zero-price substitution occurs.

Suspended Museum of the Future exhibitions and discovery-only Dubai Frame are
available for inspection through `excluded_places`, never through planning lookup.
Dubai Frame's official ticket price remains unverified.

Published admissions and menu items have primary-source evidence. Outdoor access
at Al Fahidi, Kite Beach, Sunset Beach and public fountain viewing is sourced free.
Al Seef, Souk Al Bahar and Dubai Mall prices represent explicitly provisional
walking-only expenses; purchased activities and goods are excluded.

Food allowances use only the Al Fanar **Al Barsha Pond Park** menu. Six meal
compositions add AED 10–20 for a beverage; the high bound adds a 20% provisional
fee reserve and rounds up to the next AED. These adjustments are assumptions;
the menu does not verify final drinks/fees or another branch's prices.

Hotel bands are provisional **scenario envelopes**, not sampled market rates or
bookable quotes. The declared AED 200 room-night reference uses these low/high
area factors: Bur Dubai 0.90/1.60, Deira 0.85/1.50, Al Barsha 0.95/1.70 and
Downtown 1.20/2.10. Two adults per room is a planning assumption informed by
Premier Inn room descriptions. Each area's separate mandatory-charge reserve
is 20% of its room-only envelope plus AED 20 per room-night. These are planning
reserves, not published tax/tourism-fee rules. Confirm actual rates and fees.

Routes use broad editorial access/wait/travel/egress ranges. Taxi prices are
shared vehicle allowances, not verified tariffs; four passengers per vehicle is
an explicit planning assumption. A separate 15-minute transition buffer is the
default rule. Transport durations contain no live traffic or timetable guarantee.
Area-level endpoints require last-mile review during Phase 2 scheduling.

For new Silver cards, acquisition expense is AED 6 (AED 25 purchase minus AED 19
credit). `transport_product_cost_lines` budgets fares separately and reserves
unused credit when necessary to retain the AED 25 initial cash outlay. Red ticket
acquisition is AED 2; no unsupported fare caps or discounts are applied.

From the project root, validate without network access:

```sh
.venv/bin/python scripts/validate_dataset.py
```

After a deliberate source review and edits to canonical files, update their
`dataset_version` and the manifest version together, then publish:

```sh
.venv/bin/python scripts/publish_dataset.py
.venv/bin/python scripts/validate_dataset.py
```

Publication validates staged files before replacing the manifest. Corrupt or
incompatible core data fails closed. Raw review downloads are ignored under
`data/cache/`; neither runtime jobs nor private requests belong in this catalog.
Review evidence and outstanding factual gaps are in
[the Phase 1 report](../../docs/phase-reports/phase-1-verification.md).
