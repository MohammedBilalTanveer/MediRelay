# MediRelay Sentinel — Performance Baseline

**Captured:** 2026-12-09
**Source commit:** `9579739589d5ebbe5e62617ba6d96f99ecbad502`
**Working tree:** Clean before efficiency edits
**Benchmark host:** Windows 11, Intel Core i3-1215U, 16,055 MiB RAM
**Runtime:** Python 3.12.5, Node 22.13.0, npm 11.7.0
**Database:** PostgreSQL 17 in Docker at `127.0.0.1:5433`, isolated database `medirelay_test`

## Pure analytics baseline

The standard benchmark used 90 observed consumption days per pair, two batches per pair
(one recalled), one active supplier option, no inbound events, and fixed `2026-12-07` business date.
The scenario profile used 15/44/100 facilities and 210/1892/9900 routes. Timings are the median
of three timed runs.

| Pair count | Forecast median | Procurement median | Scenario baseline + event median |
|---:|---:|---:|---:|
| 271 | 0.0529 s | 0.0820 s | 0.8017 s |
| 1,000 | 0.2421 s | 0.3585 s | 8.4017 s |
| 5,000 | 1.3444 s | 2.0449 s | 76.4459 s |

Redistribution and strategy medians:

| Donors | Redistribution | Strategy comparison |
|---:|---:|---:|
| 5 | 0.0068 s | 0.0145 s |
| 15 | 0.0210 s | 0.0386 s |
| 30 | 0.0405 s | 0.0736 s |

Memory:

| Pair count | Scenario peak traced Python allocation |
|---:|---:|
| 271 | 2.97 MiB |
| 1,000 | 10.76 MiB |

Traced allocation excludes native allocations, interpreter baseline and OS process RSS.

## 5,000-pair profiling

A separate `cProfile` run of baseline plus route-disruption evaluation reported
158.175 s of cumulative profiled wall time and identified the following major cumulative hotspots:

| Function/path | Calls | Cumulative time |
|---|---:|---:|
| `evaluate_snapshot()` | 2 | 158.156 s |
| `_recommend()` | 1,008 | 135.190 s |
| `find_redistribution_options()` | 1,008 | 134.849 s |
| `_evaluate()` | 83,160 | 133.938 s |
| `project_inventory()` | 356,008 | 114.212 s |
| `_donor_safety()` | 77,280 | 59.339 s |
| `_allocate()` | 83,160 | 48.788 s |
| `compute_demand_baseline()` | 114,168 | 26.830 s |
| `forecast_stockout()` | 20,000 | 10.747 s |
| `assess_expiry()` | 10,000 | 9.169 s |
| `recommend_procurement()` | 10,000 | 8.044 s |

This baseline confirms repeated redistribution projections and repeated sorting inside
`project_inventory()` as the dominant scenario bottlenecks. The profile also confirms duplicate
stockout forecasting in scenario procurement and repeated demand-baseline computation for expiry.

## Local API baseline

The read-only API benchmark used five repeats and the disposable local database
`medirelay_test`. It sent only GET requests and was not pointed at Render or a hosted database.

| Endpoint | Median latency | Median SQL statements | Response bytes |
|---|---:|---:|---:|
| Dashboard | 2.1387 s | 25 | 21,204 |
| Forecast page | 0.5880 s | 7 | 19,847 |
| Procurement page | 0.6438 s | 8 | 31,971 |
| Inventory page | 0.0174 s | 2 | 19,451 |
| Expiry page | 0.6704 s | 7 | 7,190 |

## Frontend production baseline

The build used Vite 8.4.1 and 3,598 transformed modules.

| Chunk | Minified | Gzip |
|---|---:|---:|
| Main `index-BsJWxAIH.js` | 1,123.96 kB | 313.29 kB |
| Digital Twin `TwinScene-DFjsdNAc.js` | 1,040.79 kB | 283.38 kB |
| Digital Twin page `DigitalTwinPage-DtTOPB4H.js` | 22.11 kB | 7.07 kB |

The build succeeded but Vite reported both the main and TwinScene chunks above 500 kB.

## Baseline regression suites

- Backend unit suite: `339 passed` in 47.11 seconds.
- Backend PostgreSQL integration suite: `159 passed` in 465.10 seconds.
- Frontend Vitest: `20 files, 166 tests passed` in 65.45 seconds.
- Frontend production build: passed.

These are baseline tests, not post-optimization results.

## Optimizations

Before/after measurements for the dashboard, scenario and Overview work are in
[PERFORMANCE_OPTIMIZATIONS.md](./PERFORMANCE_OPTIMIZATIONS.md).

## Entry bundle after removing Ajv (2026-12-10)

**Source context:** branch `quality-hardening`, commit `1d4b372` (D-077). **Command:**
`npm run build` in `frontend/` on Windows 11, Vite 8.4.1. Ajv 8 compiled response schemas into
JavaScript with `new Function`, which an enforced CSP without `'unsafe-eval'` blocks. It was
replaced by a small schema interpreter (`src/lib/api/json-schema.ts`) and removed from the
dependencies.

| Chunk | Before (CI-verified `e816709` build) minified / gzip | After minified / gzip | Change |
|---|---:|---:|---:|
| Main `index` | 697.64 kB / 189.07 kB | 571.20 kB / 152.30 kB | -126.44 kB / -36.77 kB (18.1% / 19.4%) |
| `chartUtils` | 419.72 kB / 119.40 kB | 419.72 kB / 119.40 kB | unchanged |
| Digital Twin `TwinScene` | 1,040.83 kB / 283.42 kB | 1,040.83 kB / 283.42 kB | unchanged |

Validation cost moved from compile-once code to interpretation per response; no runtime latency
was measured. A differential check over 39,277 generated response bodies found no validity
difference from Ajv before removal. Vite still warns that `index` and `TwinScene` exceed 500 kB.
These are build-artifact sizes, not network or runtime measurements. The latest build is recorded
in `docs/PROJECT_STATE.md`.

## Entry bundle after the lazy response contract (D-081, 2026-12-10)

**Source context:** `npm run build` (Vite 8.4.1) of branch `quality-hardening` at `2cf8d0c`, Windows 11.
The client loads the response validator and a trimmed response contract on first use instead of at
startup; responses are still validated before data is returned.

| Chunk | After D-077 (`1d4b372`) minified / gzip | Now (`2cf8d0c`) minified / gzip |
|---|---:|---:|
| Main `index` | 571.20 kB / 152.30 kB | 429.50 kB / 134.82 kB |
| `response-validation` (loaded on first API call) | in `index` | 79.19 kB / 10.97 kB |
| `chartUtils` | 419.72 kB / 119.40 kB | 419.72 kB / 119.40 kB |
| Digital Twin `TwinScene` (lazy) | 1,040.83 kB / 283.42 kB | 1,041.13 kB / 283.52 kB |

The entry chunk is now below Vite's 500 kB warning; only the lazy 3D chunk remains above it. D-081
recorded 428.24 kB when it landed; later accessibility and refactoring commits account for the
difference. Validating a 100-row inventory page measured about 1.9 ms in Node. These are build
sizes, not network or runtime measurements.

## Deliberate deferrals

- FEFO sorting was tested and reverted because 10/50/100-lot microbenchmarks did not improve.
- No database index was changed: the local API workload showed no query-plan evidence for a
  missing-index correction.
- No materialized/cache table was added: global ranking and invalidation semantics did not justify
  it.
- No frontend bundle rewrite was made: route isolation already exists, and after D-081 only the
  lazy 3D chunk exceeds 500 kB; splitting Three.js would change the scene, so it was not attempted.
- No load-test service or distributed instrumentation was added; local loopback TestClient latency
  is not a production capacity claim.
