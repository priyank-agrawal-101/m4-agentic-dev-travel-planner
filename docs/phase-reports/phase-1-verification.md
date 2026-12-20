# Phase 1 — Catalog and Deterministic Rules Verification

**Date:** 20 December 2026, Asia/Kolkata.  
**Scope:** P1-01 through P1-08 in [the implementation plan](../implmentation-plan.md).  
**Result:** Implemented and verified locally, with disclosed provisional estimates.

## Delivered Work

| Task | Evidence |
| --- | --- |
| P1-01 | Eight canonical JSON files under [data/curated](../../data/curated/README.md); typed ingestion envelopes, applicability, eligibility and manifest schemas |
| P1-02 | 10 active attractions/experiences, one Al Fanar restaurant branch, six complete-meal allowances, four accommodation-area envelopes and 28 directional routes |
| P1-03 | Bounded public primary/operator source review; 19 canonical sources; dates, branch/product scope, usage notes and unresolved fields preserved in [source review](phase-1-source-review.md) |
| P1-04 | Unique IDs, references, monetary ranges/units, occupancy, coordinates, evidence lineage, date exceptions, eligibility, checksums, versions and seed coverage validated |
| P1-05 | Immutable JSON snapshots; shared hydrated price objects; read-only ID, interest, area and directional route indexes; explicit refresh only |
| P1-06 | Decimal AED lines, party/shared quantities, room-night and fee arithmetic, prepaid-card cash treatment, category reconciliation and configurable conservative contingency |
| P1-07 | Consecutive days, arrival/departure windows, overlap, route/buffer feasibility, closures, applicable prices, missing evidence, duplicates and explicit hard-constraint coverage checks |
| P1-08 | Adverse catalog, arithmetic, schedule and four-day fixed-draft tests |

The baseline runtime makes no live travel-data calls. Planning services, natural
language interpretation, the agent graph, HTTP jobs and frontend remain later
phases. The sample command checks a fixed draft and does not generate an itinerary.

## Published Snapshot

Schema: `1.1.0`. Dataset: `dubai-seed-2026-12-19.1`.
Snapshot ID: `be8797c656903764b2c5191a7e9e2f6bb9a018482b604dc0694e815298e98807`.

| File | Records |
| --- | ---: |
| Areas | 6 |
| Places | 13: 11 active, 2 excluded |
| Prices | 44 |
| Accommodation options | 4 |
| Directional routes | 28 |
| Fare products | 6 |
| Sources | 19 |

Museum of the Future exhibitions are suspended because of the operator's closure
notice. Dubai Frame is discovery-only because its admission/hours were not verified.
Both fail active lookup. Unknown amounts cannot become zero prices. Supported free
public access and provisional walking-only zero expenses remain distinguishable.

## Verification

| Command/check | Outcome |
| --- | --- |
| `python -m pytest -q` | **105 passed** |
| `ruff check src scripts tests` | Passed |
| `ruff format --check src scripts tests` | Passed |
| `mypy` | Passed in strict mode; 35 source/script files |
| `python scripts/validate_dataset.py` | Schema, hash, reference, unit, evidence and coverage checks passed |
| `python scripts/check_phase1.py` | Fixed four-day/two-adult draft: no blocking issues; AED 4,604.60 conservative total within AED 5,000; AED 395.40 remaining |
| `python scripts/export_contracts.py --check` | Regenerated schema current; applicability/date-exception/issue additions included |
| `python -m pip check` | No broken requirements |
| `python -m build --no-isolation` | Wheel and sdist built |
| Wheel catalog extraction/load | All eight canonical files included; extracted snapshot validates with the same ID |

The fixed sample includes three meals per traveler/day in its budget, three hotel
nights, explicit room fees, museum admissions, supported walking legs, Red ticket
acquisition/fare costs and shared coastal taxi allowances. It emits 42 warnings
for provisional inputs/estimated routes. It does not schedule meals or full hotel
arrival/departure legs; complete service construction is Phase 2 work.

Adverse tests verify corrupted/missing files, mixed versions, duplicate/dangling
IDs, unknown prices, unreviewed evidence, wrong taxi units and room occupancy,
immutable snapshots surviving file deletion, date/weekday closures, price expiry,
short transfers, overlapping schedules, missing paid costs, category mistakes,
prepaid-card cash floors and unresolved hard constraints.

## Data Access and Timing

The JSON adapter reads the manifest and each canonical file once per load, verifies
them, and builds immutable lookup structures. All subsequent reads reuse memory:
ID/price/route dictionary lookup, precomputed area tuples, and indexed interest
candidate IDs. No all-pairs route generation or database is required for this seed.

`python scripts/benchmark_catalog.py` measured a **0.79 ms** median cold load and
**0.90 µs** median warm batch of five reads (place, price, route, interest search,
area lookup), using 10 cold loads and five repeats of 10,000 warm batches. Warm
reads made **zero filesystem reads**. These are local microbenchmarks, not model,
API, whole-run or hosted latency promises.

## Remaining Factual Limits

Hotel prices and mandatory fees are explicit provisional scenario reserves, not
sample-derived market rates, verified levies or confirmed inventory. Taxi costs
and route durations are manual estimates. Many venue hours use visible conservative
planning windows. Other restaurant branches, live swimming safety, crowd levels,
dietary suitability and wheelchair access are not inferred.

The collection plan permits provisional estimates when dynamic quotes cannot be
obtained. Those records pass the supported-estimate gate and produce warnings;
they do not pass as verified operator prices. Continue primary hotel/fee sampling
and expand food/geographic coverage when later acceptance cases require it.
