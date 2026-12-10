# MediRelay Sentinel — Measured Optimizations (2026-12-09 to 2026-12-10)

Before/after measurements for the efficiency work, split out of
[PERFORMANCE_BASELINE.md](./PERFORMANCE_BASELINE.md), which keeps the baseline method, the current
bundle sizes and the deliberate deferrals. Same host and runtime as the baseline.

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
