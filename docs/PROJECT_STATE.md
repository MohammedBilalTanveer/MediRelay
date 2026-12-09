# MediRelay Sentinel — Verified Project State

This file records executed checks, not inferred capability. Synthetic demo business date remains
fixed at 2026-12-07.

_Updated: 2026-12-09._

## Verification provenance

- Current checkout: `main` at `f7d584d` (`fix CI failure by removing old rules`) with uncommitted
  authenticated-access, account UI, tests and documentation updates. Authenticated operational
  access is required in both synthetic and live data modes under D-070. No commit, push or
  deployment was made for these updates.
- The authentication implementation was already committed in `34c6526` before its uncommitted
  removal; the current work preserves the later dashboard and other changes while restoring the
  auth feature.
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
  was rerun after these local efficiency/documentation updates. Hosted results do not verify the
  current `f7d584d` worktree.

## Current continuation verification (2026-12-09)

Source context: `main` at `f7d584d` plus uncommitted changes. Operational routes and APIs require
an active server-side session in both data modes; health, minimal metadata, signup and login remain
public. Demo mutations remain simulated and gated by `APP_MODE=demo`. The test suite reset/migrated
only the isolated `medirelay_test` database; no application or production database was touched. No
commit, push or deployment was performed.

| Area | Command / evidence | Result |
|---|---|---|
| Full backend suite | `.venv\Scripts\python -m pytest -q` (`backend\`; `TEST_DATABASE_URL` temporarily pointed to `127.0.0.1:5434/medirelay_test`) | Passed: 544 passed, 0 skipped, 444.32 s; PostgreSQL integration tests ran |
| Backend lint / format / type check | Full Ruff check/format and Mypy on the current app worktree; targeted Ruff check/format after test and migration fixes | Passed; 206 files formatted in the full check, no Mypy issues in 159 source files, and all 6 touched test/migration files pass targeted Ruff |
| OpenAPI snapshot freshness | `.venv\Scripts\python -m scripts.export_openapi --check` (`backend\`) | Passed; generated snapshot is current |
| Migration graph and PostgreSQL migration regression | `.venv\Scripts\python -m alembic heads`; `pytest tests/integration/test_database_baseline.py::test_alembic_upgrade_and_downgrade -q` (`backend\`) | Passed; `0005_access_control_hardening` is head; downgrade-to-base and upgrade-to-head passed on the isolated `_test` database |
| Frontend type check / lint / format | `npm run typecheck`; `npm run lint`; `npm run format:check -- src/features/overview/analytics.test.tsx src/features/procurement/proposals.test.tsx src/features/transfers/workflow.test.tsx` (`frontend\`) | Passed; Prettier checked the repository and the specified fixtures |
| Frontend tests | `npm exec -- vitest run --maxWorkers=2` (`frontend\`) | Passed: 189 tests in 25 files |
| Frontend production build | `npm run build` (`frontend\`) | Passed; Vite warns that the main (1,173.42 kB) and Digital Twin (1,040.79 kB) chunks exceed its 500 kB advisory threshold |
| PostgreSQL / migration verification | Full backend suite and migration baseline test | Passed against `medirelay_test` using localhost port 5434 because a separate PostgreSQL process already occupied configured port 5433; only the isolated test database was migrated |
| Focused frontend contract regression | `npm run test -- --maxWorkers=2 src/features/overview/analytics.test.tsx src/features/procurement/proposals.test.tsx src/features/transfers/workflow.test.tsx src/types/api.contract.test.ts` (`frontend\`) | Passed: 58 tests across 4 files |
| Browser axe and responsive spot-check | Local `/login` and `/signup`, axe WCAG 2.2 A/AA tags at 390×844, 768×1024 and 1280×960 | Zero axe violations on both routes at all three viewports; no horizontal overflow. Axe marked `color-contrast` incomplete at 768×1024 and 1280×960. This is not a full application E2E run. |
| Full Playwright suite | Not run | Blocked: API was not running and `E2E_ADMIN_EMAIL` / `E2E_ADMIN_PASSWORD` were not configured |
| Accessibility environment | Browser spot-check | Windows host; Code Chromium 1.149.0, Chrome 150.0.7871.250; no screen-reader test was run |

The Docker engine became available for verification. The configured host port 5433 was already
occupied by a separate local PostgreSQL process, so the isolated Compose test database was run on
127.0.0.1:5434 without changing the Compose file or touching that process. The full backend suite
and migration regression passed against `medirelay_test`; no application, hosted or production
database was migrated. The prior browser spot-check served the public auth screens, but API proxy
requests returned HTTP 502 because no backend was listening. Therefore the profile/account and
protected operational routes were not scanned. See `docs/ACCESSIBILITY_AUDIT.md` for the precise
scope and limitations of the axe results. No commit, push or deployment was made; this verification
used the uncommitted `main` worktree at `f7d584d` on 2026-12-09.

## Restored authentication and retained dashboard optimization (2026-12-09)

The login/signup implementation was already committed in `34c6526`; its later working-tree
removal was undone without discarding the dashboard/query optimization or other current edits.
This section captures the earlier restoration state before D-070; its no-login synthetic-demo
statement and test results are historical and superseded by the current authenticated-access
verification above. The local application database was previously upgraded forward from
`0003_remove_auth` to `0004_identity_sessions`; it was not reset or reseeded, and no hosted/live
database was touched.

| Area | Command / evidence | Result |
|---|---|---|
| Auth/backend regression | `.venv\Scripts\python -m pytest tests/integration/test_auth.py tests/unit/test_passwords.py tests/unit/test_config_modes.py -q` (`backend\`) | Passed: 19 tests |
| Local synthetic database | `.venv\Scripts\python -m alembic upgrade head`; `.venv\Scripts\python -m alembic current` (`backend\`) | Upgraded `0003_remove_auth` → `0004_identity_sessions`; current revision is head |
| Frontend type check | `npm run typecheck` (`frontend\`) | Passed |
| Frontend unit/component tests | `npm run test -- --maxWorkers=2` (`frontend\`) | Passed: 166 tests in 20 files |
| Initial default-worker frontend run | `npm run test` (`frontend\`) | 164 passed, 2 timed out at 5 seconds; both timed-out test files passed on focused rerun and the full two-worker run passed |
| Full backend suite, static checks and OpenAPI freshness | Not rerun after restoring auth | Not verified for this combined worktree |
| Frontend lint/build and Playwright | Not rerun after restoring auth | Not verified for this combined worktree |
| Database changes | Local synthetic `medirelay` only | Forward migration applied; no reset/seed; no hosted/live database changes |

Dashboard optimization measurements and the 503-test backend run were recorded on the preceding
no-login worktree, not after the auth restoration. They remain historical evidence in
`docs/PERFORMANCE_BASELINE.md`; they are not reported as current checks. No hosted CI or production
deployment verification has been run for this worktree.

## Auth UI and demo-reset regression verification (2026-12-09)

Source context: `main` at `34c65269b574617248447c877212df50099c2414` with uncommitted auth UI,
seed-reset, dashboard and documentation changes. The seed reset now refreshes seeded operational
tables without truncating stable facilities, preserving user facility memberships.

| Area | Command / evidence | Result |
|---|---|---|
| Auth and demo-reset integration | `.venv\Scripts\python -m pytest tests/integration/test_auth.py tests/integration/test_api_m7.py::test_demo_reset_restores_seed_and_audits -q` (`backend\`) | Passed: 6 tests, including a regression check that reseeding preserves facility membership |
| Seed reset lint / format | `.venv\Scripts\python -m ruff check app/seed/loader.py tests/integration/test_auth.py`; `.venv\Scripts\python -m ruff format --check app/seed/loader.py tests/integration/test_auth.py` (`backend\`) | Passed; both files already formatted |
| Golden-flow browser E2E | `npm exec playwright test e2e/golden-flow.spec.ts` (`frontend\`) | Passed: 5 tests; its before/after demo reset succeeded |
| Frontend typecheck, lint, build and component suite | Previously run during this UI task on 2026-12-09 | Passed; component suite: 175 tests in 21 files |
| Full Playwright suite | Earlier run during this UI task on 2026-12-09 | 30 passed, 1 failed at demo-reset setup, 4 did not run; the reset failure is covered by the successful targeted integration and golden-flow reruns above. Full suite not rerun. |

The browser E2E used the local synthetic demo database and reset it before and after the golden
flow. No hosted/live database was touched. No commit, push or deployment was made.

## Earlier local remediation verification (before the current auth restoration)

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

## Historical feature and data boundaries (before D-070)

- The then-current synthetic demo boundary did not require login; this policy was superseded by
  D-070, which requires operational authentication in both data modes.
- Live-data boundary: approved accounts and identity-based authorization are required; the local
  database still needs the forward identity/session migration before live-data use.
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
