# MediRelay Sentinel — Verified Project State

This file records executed checks, not inferred capability. Synthetic demo business date remains
fixed at 2026-12-07.

_Updated: 2026-12-09._

## Verification provenance

- Final modularization commit: `7c0c12430a8e42dd2a1941b150aa00bae34cde85` (`update code quality`);
- Modularization starting `main` head: `326d24cb27bd92b981e202b1430c409f90b45875` (`update Docs`);
  efficiency commit `172393a` and code-quality commit `9579739` are already committed ancestors.
- Efficiency source commit: `9579739589d5ebbe5e62617ba6d96f99ecbad502`.
- Earlier audit baseline: `aef57493e72e0be372e62f5b9f7fc56c5c29d806`
  (documentation-only).
- Latest hosted CI: [run 48141471247](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48141471247)
  completed successfully for `aef5749` on 2026-12-08. Backend, frontend, Playwright/accessibility,
  and dependency/secret-scan jobs passed; pull-request dependency review was skipped for the push.
- The latest application-source revision covered by the preceding successful hosted run is
  `e914d0b2d624aa761e4fd4189e69caffe5699cf1`, [run 48133586439](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48133586439).
- Code-quality remediation was verified on the local worktree based on `aef5749` during 2026-12-09.
  Efficiency work was verified on `9579739` and integrated in commit `172393a`. Neither hosted run
  was rerun after these local efficiency/documentation updates.

## Latest local remediation verification

| Area | Command (working directory) | Result |
|---|---|---|
| Backend code-quality suite | `.venv\Scripts\python -m pytest -q` (`backend\`) | Passed: 498 tests, including isolated PostgreSQL integration; 523.35 seconds |
| Backend efficiency final suite | `.venv\Scripts\python -m pytest -q` (`backend\`) | Passed: 502 tests, including isolated PostgreSQL integration; 472.34 seconds |
| Backend lint | `.venv\Scripts\python -m ruff check .` (`backend\`) | Passed |
| Backend format | `.venv\Scripts\python -m ruff format --check .` (`backend\`) | Passed: 160 files already formatted |
| Backend type check | `.venv\Scripts\python -m mypy app` (`backend\`) | Passed: no issues in 118 source files |
| OpenAPI snapshot | `.venv\Scripts\python -m scripts.export_openapi --check` (`backend\`) | Passed |
| Frontend type check | `npm run typecheck` (`frontend\`) | Passed |
| Frontend lint | `npm run lint` (`frontend\`) | Passed |
| Frontend formatting | `npm run format:check` (`frontend\`) | Passed after formatting two flagged files; the final check was clean |
| Frontend tests | `npm run test` (`frontend\`) | Passed: 20 files, 166 tests. An earlier full run had one timeout; the isolated test and complete rerun passed without changing timeout settings. |
| Frontend production build | `npm run build` (`frontend\`) | Passed; main chunk 1,123.96 kB and Digital Twin chunk 1,040.79 kB; Vite warns chunks exceed 500 kB |
| Frontend dependency audit | `npm audit --audit-level=moderate` (`frontend\`) | Passed: 0 vulnerabilities |
| Playwright / accessibility | `npm run test:e2e` (`frontend\`) | Passed: 28 tests in 12.1 minutes, including 17 axe scans and six responsive viewports |

The backend and E2E checks used the configured isolated database whose name ends in `_test`.
The E2E run used synthetic data; its temporary API/Vite processes were stopped afterward. No
production database was used. No local `pip-audit`, Gitleaks, manual keyboard/screen-reader review,
or performance benchmark was run for these uncommitted edits. Historical analytics benchmark
measurements remain in `docs/TEST_PLAN.md` and are not measurements of this remediation tree.

The final frontend run included typecheck, ESLint, Prettier, 166 Vitest tests and production build.
The first final-gate attempt reported Prettier differences in two edited inventory files; those
files were formatted and the subsequent formatting check passed. `git diff --check` and final diff
review also passed.
The 28-test Playwright/accessibility run preceded the final URL-bound refinements; those refinements
were covered by the final frontend unit suite and do not alter layout or workflow rendering.

## Latest hosted CI evidence

Workflow run [48141471247](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48141471247)
completed successfully on 2026-12-08 for commit `aef57493e72e0be372e62f5b9f7fc56c5c29d806`:

| Job | Result | Recorded finding |
|---|---|---|
| Backend checks | Passed | CI backend lint, type-check and unit/PostgreSQL test steps passed |
| Frontend checks | Passed | CI lint, type-check, format, test and production-build steps passed |
| Playwright workflows and accessibility | Passed | 28/28 tests passed; 17 axe page scans and six layout viewport checks passed |
| Dependency and secret scans | Passed | Python and npm dependency audits, environment-file check and Gitleaks passed |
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

## Modularization verification (2026-12-09)

- Starting commit: `326d24cb27bd92b981e202b1430c409f90b45875`.
- Seed builder: decomposed into `plan`, `reference`, `pairs`, `inventory`, `consumption` and `history`
  modules behind `build_seed_plan`; canonical seed digest remains
  `5c186dd854c46fe2e6fe71e49dfc7a7922f3f558a2e0255ec74e620bbef4fe3f`.
- Scenario: compatibility facade retained in `algorithms/scenario.py`; event, snapshot,
  transformation, serialization and evaluation responsibilities separated.
- Redistribution: compatibility facade retained in `algorithms/redistribution.py`; recipient,
  allocation, donor-safety, candidate and public-options modules added.
- Procurement workflow: moved to a package facade with create, decision, fulfilment, common and
  query/presentation modules.
- Scenario service: moved to a package facade with snapshot, conversion, run, query, comparison
  and proposal modules.
- Copilot frontend: route orchestration now composes an extracted conversation component module
  for answer/evidence, turn and context rendering.
- OpenAPI generator: deferred after the latest `openapi-typescript` package rejected TypeScript 6
  peer constraints. Existing OpenAPI export freshness and Ajv runtime validation remain active.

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
- Read-only PostgreSQL API latency and SQL-count benchmarks were run on the disposable local
  `medirelay_test` database on 2026-12-09; hosted and unknown databases were not used.
- No separate security review was run. The latest hosted dependency and secret scans passed on
  `aef5749`; those scans do not cover the current uncommitted remediation edits.
- Pull request dependency review remains unverified because the latest workflow was triggered by a
  push; that job was skipped by design.
- Frontend build succeeds but warns that the main and Digital Twin chunks exceed the configured
  size warning threshold.
- The frontend API client validates successful JSON responses against a backend-generated OpenAPI
  snapshot; local and CI freshness checks cover the snapshot, while hosted CI has not yet run on the
  current uncommitted changes.
- Some UI filters (Procurement search/supplier/region; Forecast/Expiry category and data-quality)
  and FEFO position in the Inventory drawer still require contract changes.

## Efficiency verification (2026-12-09)

- Source: efficiency commit `172393a`, based on baseline commit `9579739`; details are in
  `docs/PERFORMANCE_BASELINE.md`.
- Dashboard: request-scoped pair inputs are loaded once; the API benchmark changed from 25 SQL
  statements/2.1387 s to 15 statements/1.2852 s median in the directly comparable run.
- Scenario: 1,000-pair median improved from 8.4017 s to 6.3533 s (five-repeat final); 5,000-pair
  median improved from 76.4459 s to 64.2523 s.
- Complete backend suite after optimization: 502 passed in 472.34 seconds.
- Frontend suite/build: 166 tests passed; typecheck, lint, format and build passed.
- FEFO sorting experiment was reverted after microbenchmarks showed no improvement.
- Frontend chunks remained unchanged; no speculative bundle rewrite was retained.

## Operational notes

- PostgreSQL integration and E2E verification require an isolated test database; Docker uses host
  port 5433. Never aim destructive test/reset operations at a production database.
- `npm run test:e2e` changes demo state and resets it via the demo-reset API.
- The working tree was dirty during this verification; no commit, push or deployment was made.
