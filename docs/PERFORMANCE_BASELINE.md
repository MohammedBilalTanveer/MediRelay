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

## Post-optimization verification

**Efficiency source commit:** `9579739`; integrated in `172393a`
**Measured:** 2026-12-09

Implemented optimizations:

- Dashboard loads `PairInputs` once and passes the mapping to forecast, expiry and procurement
  calculations.
- Scenario evaluation calls the stockout forecast once per pair and reuses it for procurement.
- Expiry assessment accepts the existing forecast demand baseline.
- Scenario evaluation builds per-medicine pair indexes and targeted shipment/batch/route event maps.
- `_donor_safety()` memoizes exact quantity projections only within one candidate evaluation.

The standard pure benchmark was rerun with five timed repeats after implementation:

| Pair count | Baseline median | Final median | Final p95 |
|---:|---:|---:|---:|
| 271 | 0.8017 s (baseline 3 repeats) | 0.8956 s | 0.9492 s |
| 1,000 | 8.4017 s | 6.3533 s | 6.3781 s |
| 5,000 | 76.4459 s | 64.2523 s | 69.6977 s |

The 1,000-pair scenario improved approximately 24.4% and the 5,000-pair scenario improved
approximately 16.0% relative to the original three-repeat baseline. The 271-pair result is close
and is not reported as a stable speedup because the baseline/final method and repeat counts differ.

Redistribution and strategy final five-repeat medians:

| Donors | Redistribution median/p95 | Strategy median/p95 |
|---:|---:|---:|
| 5 | 0.0065 s / 0.0082 s | 0.0185 s / 0.0215 s |
| 15 | 0.0257 s / 0.0276 s | 0.0412 s / 0.0556 s |
| 30 | 0.0381 s / 0.0446 s | 0.0697 s / 0.0719 s |

Local API final repeat run used one warm-up request and five timed samples:

| Endpoint | Median | p95 | SQL statements | Response bytes |
|---|---:|---:|---:|---:|
| Dashboard | 1.6397 s | 1.7963 s | 15 | 20,898 |
| Forecast page | 0.7103 s | 0.8228 s | 7 | 19,847 |
| Procurement page | 0.6838 s | 0.7416 s | 8 | 31,971 |
| Inventory page | 0.0163 s | 0.0168 s | 2 | 19,451 |
| Expiry page | 0.8275 s | 0.9446 s | 7 | 7,190 |

A separate final no-warm-up five-sample run measured dashboard at 1.2852 s median and 15 SQL
queries, versus 2.1387 s median and 25 SQL queries at baseline; this is the directly comparable
dashboard SQL-count evidence. The warm-up p95 run is reported separately.

Frontend production output remained unchanged: main 1,123.96 kB / 313.29 kB gzip and TwinScene
1,040.79 kB / 283.38 kB gzip. Route lazy-loading and Digital Twin isolation are already intact,
so no speculative bundle rewrite was made.

## Overview route-splitting follow-up (2026-12-10)

**Source context:** committed `main` at
[`e816709`](https://github.com/MohammedBilalTanveer/MediRelay/commit/e8167098819e47eb0c7236beffabb2cdeffb07d2).
The change is covered by [CI run 48408059147](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48408059147).
**Local command:** `npm run build` (`frontend/`); Vite 8.4.1; 3,610 transformed modules.

The Overview route was the one major page still eagerly imported by the router. It now uses the
existing route-level lazy loader, matching the other operational pages. The Overview module and
its chart dependencies are emitted separately from the initial entry. Compared with the build
captured before this change:

| Chunk | Before minified / gzip | After minified / gzip | Entry reduction |
|---|---:|---:|---:|
| Main `index` | 1,173.42 kB / 322.88 kB | 697.64 kB / 189.07 kB | 475.78 kB / 133.81 kB (40.6% / 41.4%) |
| Overview page | Eagerly included in `index` | 28.80 kB / 8.14 kB | Loaded when Overview is requested |
| `chartUtils` dependency | Eagerly included in `index` | 419.72 kB / 119.40 kB | Emitted separately from the initial entry |
| Digital Twin `TwinScene` | 1,040.79 kB / 283.39 kB | 1,040.83 kB / 283.42 kB | Still route-isolated; effectively unchanged |

The local Windows build reported the `index` gzip size as 189.07 kB; CI's build of the same commit
reported 189.09 kB. Both reported 697.64 kB minified; the hosted CI value is the current committed
build evidence. The 0.02 kB gzip difference is recorded as observed; no cause was isolated.

The production build passed. Vite still warns that both the initial `index` chunk and `TwinScene`
exceed the 500 kB warning threshold. This measures entry-bundle reduction, not all assets needed
after navigating to `/overview`: the Overview module and chart dependency are separate lazy
chunks, and the total transferred bytes for that route (including shared dependencies) were not
measured. The change does not alter the route, data, authorization or rendered behavior. Bundle
sizes are build artifacts, not browser runtime or network performance measurements.

## Final verification

- Backend unit suite: `339 passed`.
- Backend PostgreSQL integration suite: `159 passed` in 465.10 seconds before optimization.
- Complete backend suite after optimization: `502 passed` in 472.34 seconds.
- Frontend: `20 files, 166 tests passed`; typecheck, ESLint, Prettier and build passed.
- Backend Ruff lint, Ruff format and Mypy passed.
- Focused projection/redistribution/strategy suite: `97 passed` after restoring FEFO baseline.
- `git diff --check`: passed.

## Dashboard loading follow-up (2026-12-09)

**Source context:** `main` at `34c6526` with the no-login restoration and performance changes
uncommitted. **Environment:** Windows 11, Python 3.12.5, PostgreSQL 17 in Docker, local
`medirelay_test`. All measurements below use the disposable `_test` database; no hosted or
application database was used for performance benchmarking.

The dashboard profile showed redundant stockout forecasting inside procurement and expensive ORM
entity hydration in `load_pair_inputs()`. The dashboard now passes its computed forecasts into the
existing procurement helper, while the analytics input loader selects only columns consumed by
the algorithm. The SQL statement count remains unchanged.

Paired read-only comparison used one warm-up per implementation followed by five interleaved
samples against the same seeded database. The baseline uses the pre-change loader from `HEAD` and
recalculates procurement forecasts; the optimized path uses column selection and forecast reuse.

| Path | Median | SQL statements | Response bytes |
|---|---:|---:|---:|
| Before (ORM entities + duplicate procurement forecast) | 2.4582 s | 15 | 20,985 |
| After (selected columns + shared forecast) | 1.2028 s | 15 | 20,985 |

Median latency was 51.1% lower; response bodies were byte-identical across all comparisons.
Samples were noisy (optimized: 1.9072, 2.3445, 1.2028, 1.1239, 1.1489 seconds), so no p95 or
production-capacity claim is made.

A separate `benchmark_analytics --pairs 271 --donors 5 --repeats 3 --include-api` run, with its
own warm-up, measured dashboard 1.7282 s / 15 SQL statements, forecasts 0.7354 s / 7,
procurement 0.6873 s / 8, inventory 0.0350 s / 2 and expiry 0.7004 s / 7. These timings are
reported separately from the paired comparison because their sampling methods differ.

Before optimization, direct requests to the running local app database had returned dashboard
responses in 3.6–4.8 s and facilities responses in 1.5–1.8 s. After the code change, those
application endpoints were smoke-tested for HTTP 200 only; they were not retimed because
performance experiments are restricted to the isolated `_test` database.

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
These are build-artifact sizes, not network or runtime measurements. The final verification table
in `docs/REPOSITORY_REMEDIATION_REPORT.md` records the build of the final commit.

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
