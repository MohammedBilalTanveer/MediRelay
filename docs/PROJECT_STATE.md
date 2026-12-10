# MediRelay Sentinel — Verified Project State

This file records executed checks, not inferred capability. `APP_BUSINESS_DATE` is optional; the
documented synthetic seed anchor is 2026-12-07 when that setting is configured.

_Last verified: 2026-12-10 · source commit `e8167098819e47eb0c7236beffabb2cdeffb07d2`._

## Hardening D-084 to D-087 (2026-12-10, pushed to `main` as `a3c3e9f`)

D-084 to D-087: complexity 10 on both stacks with a backend 400-line module cap, Node 22.13 pinned for CI, packages and Vercel, every axe `incomplete` item resolved or measured (and gated), and an E7 recommended inventory action on each expiry row, with a README walkthrough of the problem statement's example. Local run at `86933cf` (2026-12-10, Windows 11; test database on host port 5434): backend **804 passed**, 0 failed, 0 skipped in 734 s with 94% branch-inclusive coverage; frontend **325 passed** in 44 files (statements 86.53%, branches 79.67%, functions 82.48%, lines 87.81%; thresholds met); Ruff (McCabe 10), Ruff format, Mypy, the OpenAPI snapshot check, ESLint (complexity 10), TypeScript and Prettier clean; Playwright **66 passed** in 8.2 min against a fresh disposable database and the production build, with 526 axe-incomplete contrast nodes measured (lowest 5.17:1), 0 unresolved and 0 violations.

With the owner's approval these commits were fast-forwarded into `main` and pushed on 2026-12-10. Hosted [CI run 48530791374](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48530791374) on `a3c3e9f` (push to `main`, 2026-12-10 UTC) passed every applicable job: backend checks (OpenAPI freshness, Ruff, Mypy, tests with coverage) in 5 min 46 s, frontend checks in 1 min 17 s, Playwright workflows and accessibility in 10 min 42 s, and dependency and secret scans including Gitleaks in 42 s; the pull-request dependency review was skipped on a push. Per-test counts are in the job logs and were not copied here.

## Remediation branch, merged and pushed (2026-12-10)

Branch `quality-hardening` was fast-forwarded into `main` and pushed on 2026-12-10 (`3338417`,
then the CI fix `afefbdb`). It carries the
repository-wide remediation in D-075 to D-079: peer-administrator protection, proxy-aware client
identity, `no-store` API responses, an enforced frontend CSP with eval-free response validation,
algorithm and Admin-page decomposition, property tests, complexity gates and CI coverage, plus D-080 to D-083 (code-quality gates, the lazily loaded response contract, a frontend coverage gate and wider accessibility checks, and one complexity limit of 15 for both stacks). Local
results with exact commands and commit context are in `docs/REPOSITORY_REMEDIATION_REPORT.md`:
at `2cf8d0c` (2026-12-10) backend 609 passed in 671 s with 94% branch-inclusive coverage, frontend 312 passed in 39 files with coverage thresholds met, Ruff/Mypy/ESLint/TypeScript/Prettier clean, and Playwright 66 passed.

Hosted [CI run 48497256363](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48497256363) on `afefbdb` (push to `main`, 2026-12-10 UTC) passed every applicable job:
backend checks (OpenAPI freshness, Ruff, Mypy, tests with coverage) in 6 min 9 s, frontend
checks in 1 min 35 s, Playwright workflows and accessibility in 8 min 10 s, and dependency and
secret scans including Gitleaks in 32 s; the pull-request dependency review was skipped on a
push. Per-test counts are in the job logs and were not copied here. The earlier
[run 48494404475](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48494404475) on `3338417` passed backend, frontend (312 tests in 39 files) and Playwright, but the
Gitleaks step exited with an error (code 1, not a leak finding): its shallow checkout lacked the
25-commit push range. `afefbdb` fetches full history in that job. The next run
([48498623715](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48498623715), `95d04f2`)
passed backend, frontend and Playwright, but the Gitleaks action's unauthenticated owner lookup hit
the runner's API rate limit and it then demanded a licence; the job now passes `GITHUB_TOKEN` to it.

The section below is the earlier hosted evidence for `e816709`.

## Earlier repository and CI evidence (`main` at `e816709`)

The audit began on a clean `main` at
[`e816709`](https://github.com/MohammedBilalTanveer/MediRelay/commit/e8167098819e47eb0c7236beffabb2cdeffb07d2),
matching `origin/main`. The current reconciliation edits are uncommitted documentation-only changes;
no application source, API, database or deployment behavior has changed.

The hosted workflow for that commit was [CI run 48408059147](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48408059147),
completed successfully on a `push` event for that exact commit on 2026-12-09 UTC.

| Hosted job | Exact result |
|---|---|
| Backend checks | Passed: 545 tests in 284.74 seconds; OpenAPI freshness, Ruff lint/format and Mypy passed. |
| Frontend checks | Passed: 189 tests across 25 files; ESLint, TypeScript, Prettier and production build passed. |
| Playwright workflows and accessibility | Passed: 37 tests in 7.1 minutes; 22 axe routes had zero reported violations across critical, serious, moderate and minor impacts; responsive checks passed for 29 routes at six viewports. |
| Dependency and secret scans | Python audit reported no known vulnerabilities; `npm audit` found 0 vulnerabilities; environment-file check passed; Gitleaks reported no leaks. |
| Pull request dependency review | Skipped because the event was a push; this PR-only job was not a failed check. |

CI used a disposable PostgreSQL test database, synthetic seed and temporary creator/reviewer
identities. It did not use the hosted application database. The automated accessibility and
security checks are limited to their tested scope; they are not WCAG certification or penetration
testing.

## Owner-confirmed manual checks and remaining gaps

- The project owner reports that the live hosted smoke test and manual keyboard, screen-reader and
  contrast reviews are complete. These checks were not independently repeated for this audit; the
  route-by-route smoke checklist and assistive-technology/device details were not retained.
- No independent penetration test, production database isolation/restart test, production capacity
  test, clinical validation or regulatory assessment is established by CI or this documentation
  pass.
- The PR-only dependency-review job remains unverified on a pull-request event.
- Transfer/procurement approvals and other operational mutations remain simulated actions; the
  default dataset is synthetic. No real clinical or hospital-system integration is claimed.

## Local verification context (2026-12-10)

The build and OpenAPI checks below were run at source commit `e816709` before this documentation-only
reconciliation. The final diff and relative documentation links were checked after the edits.

| Area | Command / evidence | Result |
|---|---|---|
| Frontend production build | `npm run build` (`frontend\`) | Passed on 2026-12-10 at `e816709`: 3,610 modules; main `index` 697.64 kB / 189.07 kB gzip, `OverviewPage` 28.80 kB / 8.14 kB gzip, `chartUtils` 419.72 kB / 119.40 kB gzip and `TwinScene` 1,040.83 kB / 283.42 kB gzip. Vite warns that `index` and `TwinScene` exceed 500 kB. The CI build for the same commit reported 189.09 kB gzip for `index`; see the build notes in `PERFORMANCE_BASELINE.md`. |
| OpenAPI snapshot | `.venv\Scripts\python -m scripts.export_openapi --check` (`backend\`) | Passed on 2026-12-10. |
| Documentation diff | `git diff --check` (repository root) | Passed after the edits on 2026-12-10. |
| Relative Markdown links | Python standard-library check across `docs/**/*.md` | Passed: all relative file links resolve. |
| Changed files | `git status --short` | Documentation only: 11 files under `docs/`; no application, API, migration or deployment files changed. |

The live deployment uses synthetic data and simulated workflow actions. Operational APIs require
an active server-side session, permission and scope checks in both configured data modes; public
health, metadata, signup and login remain exceptions. See [TEST_MATRIX.md](./TEST_MATRIX.md),
[TEST_PLAN.md](./TEST_PLAN.md) and [ACCESSIBILITY_AUDIT.md](./ACCESSIBILITY_AUDIT.md) for detailed
evidence and limitations.

## Historical local continuation verification (2026-12-10; pre-125caa0)

The following local run was against `df87e15` plus uncommitted changes before commit `125caa0`.
It remains useful history but is not the current hosted CI evidence. It used a disposable
`medirelay_e2e_test` database on localhost port 5434; the unrelated PostgreSQL process on port 5433
and application/production databases were left untouched.

| Area | Command / evidence | Historical result |
|---|---|---|
| Full backend suite | `.venv\Scripts\python -m pytest -q` against `medirelay_test` | 544 passed, 0 skipped on 2026-12-09; not rerun after later changes |
| Backend regression after rate-limit changes | `.venv\Scripts\python -m pytest tests\unit\test_api_foundation.py -q` (`backend\`) | 25 passed, including default 20-request and synthetic demo test budget cases |
| Backend quality | Targeted Ruff check/format and `.venv\Scripts\python -m mypy app` | Passed; Mypy reported no issues in 159 app source files |
| OpenAPI and migration checks | `scripts.export_openapi --check`; Alembic heads and downgrade/upgrade regression | Passed in the prior verification; schemas were not changed in that pass |
| Frontend type check / lint / format | `npm run typecheck`; `npm run lint`; `npm run format:check` (`frontend\`) | Passed |
| Frontend tests / build | Vitest with two workers; `npm run build` | 189 tests in 25 files passed; build passed with large main and Digital Twin chunks |
| Full local Playwright E2E | Playwright with temporary local Chromium override | 37 passed in 7.4 minutes; 22 axe routes and 29 responsive routes at six viewports |
| Local E2E environment | Disposable `medirelay_e2e_test`, two temporary test-only administrators | Cleaned up after testing; no production DB touched |

These historical automated accessibility results are not a WCAG certification. The earlier auth-only
spot-check had `color-contrast` marked incomplete at some sizes; the authenticated run reported zero
violations but did not report axe `incomplete` items. See
[ACCESSIBILITY_AUDIT.md](./ACCESSIBILITY_AUDIT.md) for details.

## Historical auth restoration and dashboard optimization (2026-12-09; before D-070)

The login/signup implementation was already committed in `34c6526`; its later working-tree
removal was undone without discarding the dashboard/query optimization or other work in that
historical worktree.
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
| Full backend suite, static checks and OpenAPI freshness | Not rerun at that historical stage after restoring auth | Later superseded by current CI run 48408059147 at `e816709` |
| Frontend lint/build and Playwright | Not rerun at that historical stage after restoring auth | Later superseded by current CI run 48408059147 at `e816709` |
| Database changes | Local synthetic `medirelay` only | Forward migration applied; no reset/seed; no hosted/live database changes |

Dashboard optimization measurements and the 503-test backend run were recorded on the preceding
no-login worktree, not after the auth restoration. They remain historical evidence in
`docs/PERFORMANCE_BASELINE.md`; they are not reported as current checks. At that stage, hosted CI
and production deployment verification had not yet run against the auth-restoration worktree; the
later current CI evidence is recorded at the top of this file.

## Historical auth UI and demo-reset regression verification (2026-12-09)

Source context: `main` at `34c65269b574617248447c877212df50099c2414` with uncommitted auth UI,
seed-reset, dashboard and documentation changes. At that snapshot, seed reset refreshed seeded
operational tables without truncating stable facilities, preserving user facility memberships.

| Area | Command / evidence | Result |
|---|---|---|
| Auth and demo-reset integration | `.venv\Scripts\python -m pytest tests/integration/test_auth.py tests/integration/test_api_m7.py::test_demo_reset_restores_seed_and_audits -q` (`backend\`) | Passed: 6 tests, including a regression check that reseeding preserves facility membership |
| Seed reset lint / format | `.venv\Scripts\python -m ruff check app/seed/loader.py tests/integration/test_auth.py`; `.venv\Scripts\python -m ruff format --check app/seed/loader.py tests/integration/test_auth.py` (`backend\`) | Passed; both files already formatted |
| Golden-flow browser E2E | `npm exec playwright test e2e/golden-flow.spec.ts` (`frontend\`) | Passed: 5 tests; its before/after demo reset succeeded |
| Frontend typecheck, lint, build and component suite | Previously run during this UI task on 2026-12-09 | Passed; component suite: 175 tests in 21 files |
| Full Playwright suite | Earlier run during this UI task on 2026-12-09 | 30 passed, 1 failed at demo-reset setup, 4 did not run; the reset failure is covered by the successful targeted integration and golden-flow reruns above. Full suite not rerun. |

The browser E2E used the local synthetic demo database and reset it before and after the golden
flow. No hosted/live database was touched. No commit, push or deployment was made at that stage.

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

## Historical hosted CI evidence (2026-12-08; commit aef5749)

Workflow run [48141471247](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48141471247)
completed successfully on 2026-12-08 for commit `aef57493e72e0be372e62f5b9f7fc56c5c29d806`.
This is retained as historical evidence; the current hosted run is 48408059147 at `e816709`, in
the current verification section above.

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
  peer constraints. Existing OpenAPI export freshness and runtime response validation remain
  active (Ajv was replaced by an eval-free validator in D-077).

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

## Current verification gaps and known product limits

- The project owner reports manual keyboard, screen-reader and contrast reviews complete. This
  report was not independently repeated; axe and responsive browser checks do not replace manual
  review or establish WCAG conformance.
- The project owner reports the hosted smoke test complete, but the route-by-route checklist was
  not retained. Production database persistence/restart behavior, production capacity, clinical
  validity and regulatory compliance remain unverified.
- Read-only PostgreSQL API latency and SQL-count benchmarks used the disposable local
  `medirelay_test` database; no hosted or unknown database was used.
- Hosted dependency and secret scans passed at `e816709`; no independent penetration test is
  established by those scans.
- Pull request dependency review remains unverified because CI 48408059147 was triggered by a
  push; that PR-only job was skipped by design.
- Frontend build succeeds but warns that the main and Digital Twin chunks exceed the configured
  size warning threshold. The total bytes requested after navigating to `/overview` were not
  measured; see `docs/PERFORMANCE_BASELINE.md`.
- The generated OpenAPI snapshot freshness check passed in CI 48408059147.
- Procurement search/supplier/region, forecast/expiry data-quality filtering and FEFO detail are
  implemented and included in the current `e816709` verification; they are not open contract gaps.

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
