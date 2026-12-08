# MediRelay Sentinel — Verified Project State

This file records executed checks, not inferred capability. Synthetic demo business date remains
fixed at 2026-12-07.

_Updated: 2026-12-09._

## Verification provenance

- Latest `main` commit: `e914d0b2d624aa761e4fd4189e69caffe5699cf1`
  (`Refactor backend services and fix CI regressions`).
- Latest hosted CI: [run 48133586439](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48133586439),
  triggered 2026-12-08 18:43 UTC for that commit and completed successfully at 18:54 UTC.
- Local quality runs on 2026-12-09 were executed before that commit was created, on its working-tree
  predecessor `249bef92aaa54d011a4456835b019dd4ebfaf054`. They are recorded separately below;
  the successful hosted run is the verification evidence for `e914d0b`.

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

These are local results on the predecessor working tree. The later hosted verification of
`e914d0b` is summarized next.

## Latest hosted CI evidence

Workflow run [48133586439](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48133586439)
completed successfully on 2026-12-08 for commit `e914d0b2d624aa761e4fd4189e69caffe5699cf1`:

| Job | Result | Recorded finding |
|---|---|---|
| Backend checks | Passed | Ruff lint/format and Mypy passed; full unit + PostgreSQL integration suite: 497 passed |
| Frontend checks | Passed | ESLint, TypeScript, Prettier, 18 files / 138 tests, and production build passed |
| Playwright workflows and accessibility | Passed | 28/28 tests passed; 17 axe page scans passed; layout passed at six viewport sizes |
| Dependency and secret scans | Passed | Python dependency audit passed; `npm audit` found 0 vulnerabilities; environment-file check passed; Gitleaks reported no leaks |
| Pull request dependency review | Skipped | Run was triggered by a push, not a pull request |

The Playwright run used the disposable CI database and synthetic seed. Automated axe coverage was
for 17 pages; automated layout coverage included 1920×1080, 1600×900, 1366×768, 1024×768,
768×1024 and 390×844.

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

- Manual keyboard-only and screen-reader review were not performed; axe and responsive browser
  checks are automated coverage, not a substitute for that review.
- A production deployment smoke test and verification of existing hosted database persistence
  across application restarts were not performed. CI seeding verifies the disposable test database,
  not a hosted production database.
- Read-only PostgreSQL API latency and SQL-count benchmarks were not run.
- No separate security review was run. The latest hosted dependency and secret scans passed on
  `e914d0b`.
- Pull request dependency review remains unverified because the latest workflow was triggered by a
  push; that job was skipped by design.
- Frontend build succeeds but warns that the main and Digital Twin chunks exceed the configured
  size warning threshold.
- Some UI filters (Procurement search/supplier/region; Forecast/Expiry category and data-quality)
  and FEFO position in the Inventory drawer still require contract changes.

## Operational notes

- PostgreSQL integration and E2E verification require an isolated test database; Docker uses host
  port 5433. Never aim destructive test/reset operations at a production database.
- `npm run test:e2e` changes demo state and resets it via the demo-reset API.
- The working tree was dirty during this verification; no commit, push or deployment was made.
