# MediRelay Sentinel — Verified Project State

This file records executed checks, not inferred capability. Synthetic demo business date remains
fixed at 2026-12-07.

_Updated: 2026-12-09._

## Verification provenance

- Local checks below ran on 2026-12-09 against the working tree based on `main` commit
  `249bef92aaa54d011a4456835b019dd4ebfaf054`. The refactor and earlier CI fixes were uncommitted;
  results therefore describe that working tree, not a commit containing those changes.
- Hosted workflow run [48087877629](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48087877629)
  ran on 2026-12-08 at that base commit. It did not pass overall; details are recorded below.

## Latest local verification

| Area | Command (working directory) | Result |
|---|---|---|
| Backend unit tests | `.venv\Scripts\python.exe -m pytest tests\unit -q` (`backend\`) | Passed: 338 tests |
| Backend full suite | `.venv\Scripts\python.exe -m pytest -q` (`backend\`) | Passed: 497 tests, including PostgreSQL integration; 630.56 seconds |
| Backend lint | `.venv\Scripts\python.exe -m ruff check .` (`backend\`) | Passed |
| Backend format | `.venv\Scripts\python.exe -m ruff format --check .` (`backend\`) | Passed: 158 files already formatted |
| Backend type check | `.venv\Scripts\python.exe -m mypy app` (`backend\`) | Passed: no issues in 118 source files |
| Frontend type check, lint, formatting | `npm run typecheck` · `npm run lint` · `npm run format:check` (`frontend\`) | All passed |
| Frontend tests | `npm run test` (`frontend\`) | Passed: 18 files, 138 tests |
| Frontend production build | `npm run build` (`frontend\`) | Passed; emitted chunk-size warnings: main chunk 874.33 kB and Digital Twin chunk 1,040.79 kB |
| Analytics benchmark | `.venv\Scripts\python.exe -m scripts.benchmark_analytics --pairs 271 1000 5000 --donors 5 15 30 --repeats 3` (`backend\`) | Passed; latest measurements are in `docs/TEST_PLAN.md` |
| Traced-memory benchmark | `.venv\Scripts\python.exe -m scripts.benchmark_analytics --pairs 271 1000 --donors 5 --repeats 1 --memory` (`backend\`) | Passed; 2.97 MiB peak at 271 pairs and 10.76 MiB at 1,000 pairs |

These are local results. No post-change hosted CI run was available.

## Hosted CI evidence

Workflow run `48087877629` was created 2026-12-08 14:58 UTC for commit
`249bef92aaa54d011a4456835b019dd4ebfaf054`:

| Job | Result | Recorded finding |
|---|---|---|
| Dependency and secret scans | Passed | Hosted scan job succeeded |
| Frontend checks | Passed | Lint, typecheck, formatting, frontend tests and build succeeded |
| Backend checks | Failed | `test_rate_limit_21st_request_is_429` still received 429 after the test reset the limiter |
| Playwright workflows and accessibility | Failed | Procurement lifecycle expected a stale received-state message; `/system` overflowed by 6 px at 768×1024 |
| Pull request dependency review | Skipped | The workflow was a push, not a pull request |

The local changes include fixes for the backend limiter test and the two browser failures, but
Playwright was not rerun locally because ports 8000 and 5173 were already occupied by processes
whose ownership and database target were unknown. The changes have not been verified by a later
hosted workflow run.

## Refactoring status

| Area | Result |
|---|---|
| Transfer workflow | Split into validation, proposal, transition, presentation and constants modules behind a compatibility facade; proposal-first and ordered batch locking remain unchanged |
| Redistribution algorithm | Domain input/result types moved to `algorithms/redistribution_types.py`; calculation phases remain together to share the FEFO projection and recipient state |
| Assistant tools | Split into explicit tool modules, shared types/support and registry/dispatch; the read-only nine-tool allowlist remains explicit |
| Dashboard | API route delegates aggregation to `services/dashboard.py` |
| Shared proposal numbering | Transfer and procurement use `services/proposal_codes.py` while retaining distinct advisory-lock IDs |
| Procurement orchestration | Reviewed and retained as a compact load/filter → calculation → response-mapping flow; no split was justified |

## Feature and data boundaries

- No-login boundary: no auth routes or identity-based authorization; simulated mutations are gated
  by demo mode.
- Synthetic data: seed builder and PostgreSQL integration tests ran in the full backend suite.
  Production startup, hosted database persistence across restarts, and a fresh deployment were
  not exercised during this verification phase.
- Backend calculations remain authoritative; assistant tools are read-only; scenarios use
  isolated snapshots. These boundaries have unit/integration coverage in the passing backend
  suite.
- No real patient or hospital data is used.

## Remaining verification gaps and known product limits

- Playwright E2E, current-tree accessibility scans, and visual keyboard/focus review were not run
  locally. The last hosted E2E run failed as listed above; no later hosted pass is claimed.
- Read-only PostgreSQL API latency and SQL-count benchmarks were not run.
- No separate security review or post-change hosted dependency/secret scan was run. The historic
  hosted scan passed only for the base commit listed above.
- Frontend build succeeds but warns that the main and Digital Twin chunks exceed the configured
  size warning threshold.
- Some UI filters (Procurement search/supplier/region; Forecast/Expiry category and data-quality)
  and FEFO position in the Inventory drawer still require contract changes.

## Operational notes

- PostgreSQL integration and E2E verification require an isolated test database; Docker uses host
  port 5433. Never aim destructive test/reset operations at a production database.
- `npm run test:e2e` changes demo state and resets it via the demo-reset API.
- The working tree was dirty during this verification; no commit, push or deployment was made.
