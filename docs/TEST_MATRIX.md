# MediRelay requirement-to-test matrix

This matrix distinguishes implementation, test existence and executed results. `Passed` refers
only to an executed check; test definitions, skipped tests and workflow configuration are not
evidence of a pass.

## Verification provenance

The audit started on 2026-12-10 from a clean `main` checkout at
[`e816709`](https://github.com/MohammedBilalTanveer/MediRelay/commit/e8167098819e47eb0c7236beffabb2cdeffb07d2),
matching `origin/main`. The hosted CI for that commit was
[run 48408059147](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48408059147),
which completed successfully for that exact commit on a push event on 2026-12-09 UTC.

- **Backend checks:** 545 passed in 284.74 seconds; OpenAPI freshness, Ruff lint/format and Mypy passed.
- **Frontend checks:** 189 passed across 25 files; ESLint, TypeScript, Prettier and production build passed.
- **Playwright workflows and accessibility:** 37 passed in 7.1 minutes; 22 axe routes reported zero
  violations in all four reported impact groups; 29 responsive routes passed at six viewports.
- **Dependency and secret scans:** Python audit found no known vulnerabilities, npm audit found
  zero vulnerabilities, the tracked environment-file check passed and Gitleaks found no leaks.

The pull-request dependency-review job was skipped because the event was a push; it was not a
failed scan. CI used disposable PostgreSQL, synthetic seed data and temporary creator/reviewer
identities; it did not use the hosted application database. The current reconciliation changes are
documentation-only and uncommitted; application source is unchanged. The project owner reports
that the live hosted smoke test and manual keyboard, screen-reader and contrast reviews are
complete. These are owner-reported results, separate from CI; detailed route/device notes were not
retained and were not independently reproduced during this pass.

## Remediation branch (2026-12-10; `quality-hardening`, pushed to `main` as `3338417`)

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

Latest full run at `2cf8d0c` (2026-12-10): backend **609 passed**, 0 failed, 0 skipped in 671 s with 94% branch-inclusive coverage (test database on host port 5434); frontend **312 passed** in 39 files with the D-082 coverage gate met (statements 85.97%, branches 78.95%, functions 81.52%, lines 87.1%); Ruff, Ruff format, Mypy, the OpenAPI snapshot check, ESLint (complexity 15), TypeScript and Prettier clean; Playwright **66 passed** against a fresh disposable database and the production build. Earlier: backend 599 / frontend 298 / Playwright 66 at `43ad7eb`; backend 596 and Playwright 62 at `1d4b372`. Rows below that cite run 48408059147 describe `e816709`; the hosted result for the pushed
remediation is the run above. Decisions and measured numbers: `docs/DECISIONS.md` (D-075 to D-087).

Local run at `86933cf` (2026-12-10, Windows 11; test database on host port 5434): backend **804 passed**, 0 failed, 0 skipped in 734 s with 94% branch-inclusive coverage; frontend **325 passed** in 44 files (statements 86.53%, branches 79.67%, functions 82.48%, lines 87.81%; thresholds met); Ruff (McCabe 10), Ruff format, Mypy, the OpenAPI snapshot check, ESLint (complexity 10), TypeScript and Prettier clean; Playwright **66 passed** in 8.2 min against a fresh disposable database and the production build, with 526 axe-incomplete contrast nodes measured (lowest 5.17:1), 0 unresolved and 0 violations. Pushed to `main` as `a3c3e9f`; hosted [CI run 48530791374](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48530791374) on `a3c3e9f` (push to `main`, 2026-12-10 UTC) passed every applicable job: backend checks (OpenAPI freshness, Ruff, Mypy, tests with coverage) in 5 min 46 s, frontend checks in 1 min 17 s, Playwright workflows and accessibility in 10 min 42 s, and dependency and secret scans including Gitleaks in 42 s; the pull-request dependency review was skipped on a push. Per-test counts are in the job logs and were not copied here.

| Requirement | Branch evidence (local, 2026-12-10) |
|---|---|
| D-084 Complexity 10, 400-line module cap | Ruff C901 and ESLint `complexity` 10 clean; `tests/unit/test_module_size.py`; differential runs with 0 differences (D-084); backend 804, frontend 325, Playwright 66 at `86933cf` |
| D-085 Node 22.13 alignment | `src/test/node-version.test.ts`; `npm ci` on 22.13.0 succeeds, an unsatisfiable engine fails with `EBADENGINE` |
| D-086 axe incomplete items resolved | `e2e/contrast.ts`; both accessibility specs: 526 nodes measured, lowest 5.17:1, 0 unresolved, 0 violations at `86933cf` |
| D-087 / E7 Expiry recommended action | `tests/unit/test_expiry_actions.py` (incl. recipient-search cross-check); `test_api_read.py::test_expiry_rows_carry_the_e7_recommended_action`; `analytics.test.tsx` Expiry page test; backend 804 and frontend 325 passed |
| D-075 Org admins cannot manage administrators | `tests/integration/test_account_lifecycle.py` (6 tests: session revocation, CSRF/Origin, org scope); full backend run passed |
| D-076 Proxy-aware client identity | `tests/unit/test_client_identity.py` and property test; full backend run passed |
| D-077 Enforced CSP, eval-free validation | `src/lib/api/json-schema.test.ts`, `src/test/security-headers.test.ts`; Playwright `csp.spec.ts` 0 violations on 23 routes (66/66 passed at `2cf8d0c`) |
| D-078 API `no-store` and CSP headers | `tests/unit/test_api_foundation.py`; full backend run passed |
| D-079 Gates and property tests | Ruff C901 and ESLint complexity clean; `tests/unit/test_properties.py` 7 passed; coverage in §4 of the report |
| T8 dispatch reservation match (P1) | `test_api_m7.py::test_dispatch_rejects_a_reservation_that_no_longer_matches_the_item` |
| D-082 Coverage gate and accessibility states | `vite.config.ts` thresholds; `src/styles/contrast.test.ts` (44 checks); `e2e/accessibility-states.spec.ts` (detail pages, drawer, dialog, skip link); frontend 298 and Playwright 66 passed at `43ad7eb` |
| D-083 Complexity limit 15 on both stacks | Old-versus-new differential runs (60,000 generated forecast and projection cases, 0 differences); `test_forecasting.py::test_classify_stockout_risk_applies_rules_in_order`; Ruff C901 and ESLint `complexity` 15 clean; backend 609, frontend 312 and Playwright 66 passed at `2cf8d0c` |
| Copilot inventory tool reads, never writes | `test_assistant.py::test_inventory_tool_reports_usable_stock_from_the_ledger_and_writes_nothing`; full backend run passed |

| Requirement | Implementation / test evidence | Latest evidence | Remaining gap |
|---|---|---|---|
| P1.1 Public mutation safety | `backend/app/api/rate_limit.py`; `backend/tests/unit/test_api_foundation.py`; API/workflow integration tests | CI 48408059147: backend suite passed 545 tests, including PostgreSQL integration | No separate production abuse exercise; limiter is process-local |
| D-070/D-071 Authentication and account lifecycle | `backend/app/core/sessions.py`; `backend/app/core/permissions.py`; `backend/app/api/v1/admin_users.py`; `backend/tests/integration/test_auth.py`; admin UI tests | CI 48408059147: backend 545 and frontend 189 passed; Playwright auth/accessibility checks included | Owner reports manual accessibility review complete; not independently reproduced |
| P1.2 Continuous integration | `.github/workflows/ci.yml` | CI 48408059147 succeeded on exact `e816709` push; backend, frontend, Playwright and dependency/secret jobs passed | PR dependency review skipped on push; not a failed check |
| P1.3 Forecast and stock calculations | Demand, forecast, projection and expiry tests; API integration and frontend analytics tests | CI 48408059147: backend 545, frontend 189 passed | No production workload, clinical accuracy or latency claim |
| P1.4 Simulated transfer correctness | `backend/tests/integration/test_api_m6.py`, `test_api_m7.py`, `test_workflow_concurrency.py`; `frontend/e2e/golden-flow.spec.ts` | CI 48408059147: backend 545 and all 37 Playwright tests passed; creator/reviewer identities remain separate | Actions are simulated; no physical shipment validation |
| P1.5 Crisis Lab isolation | `backend/tests/unit/test_scenario.py`; `backend/tests/integration/test_api_simulations.py`; golden-flow E2E | CI 48408059147: backend 545 and 37 Playwright tests passed | No hosted production database isolation test |
| P1.6 Synthetic seed/bootstrap | `backend/app/seed/loader.py`; `backend/scripts/seed_demo_data.py`; `backend/scripts/bootstrap_admin.py`; seed/auth tests | CI 48408059147: migrations, synthetic seed and temporary test operators succeeded; backend 545 passed | Owner reports a live smoke test complete; exact deployment assertions not retained |
| P2.1 Traceable test matrix | This document; `docs/TEST_PLAN.md`; `docs/PROJECT_STATE.md` | Reconciled on 2026-12-10 against clean starting HEAD `e816709` and CI run 48408059147 | Keep evidence synchronized after future runs |
| P2.2 WCAG 2.2 A/AA and responsive layout | `frontend/e2e/accessibility.spec.ts`; `frontend/e2e/layout.spec.ts`; `frontend/e2e/auth.spec.ts` | CI 48408059147: 22 axe routes, zero reported violations; 29 responsive routes × six viewports passed | Axe `incomplete` items are not reported by the test summary; owner reports manual keyboard/screen-reader/contrast review complete |
| P2.3 Procurement and recall/quarantine E2E | `frontend/e2e/golden-flow.spec.ts`; API cases in `backend/tests/integration/test_api_m6.py` and `test_api_m7.py` | CI 48408059147: all 37 Playwright tests passed, including golden workflows | Hosted smoke test is owner-reported separately from CI |
| P2.4 Reproducible performance | `backend/scripts/benchmark_analytics.py`; `docs/PERFORMANCE_BASELINE.md`; `docs/TEST_PLAN.md` | Historical synthetic backend benchmarks remain labelled by source/host; current build was measured locally and in CI on `e816709` | No production/load testing or browser runtime trace |
| P2.5 Procurement filtering/pagination | `backend/app/api/v1/procurement.py`; `backend/app/services/procurement.py`; integration and frontend procurement tests | CI 48408059147: backend 545 and frontend 189 passed | Production API latency was not benchmarked |
| P2.6 Combined pending-approval KPI | `backend/app/api/v1/dashboard.py`; `backend/tests/integration/test_api_read.py`; frontend shell/overview tests | CI 48408059147: backend 545 and frontend 189 passed | No production workload or latency measurements |
| P2.7 Filters and FEFO detail | Forecast, expiry, inventory and procurement API/service modules; integration and frontend feature tests | Implemented in source/contract (`fefo_position` included); CI 48408059147 backend 545 and frontend 189 passed | No remaining contract gap identified |
| P2.8 Dependency and secret hygiene | `.github/workflows/ci.yml`; dependency lockfiles; environment-file checks | CI 48408059147: Python/npm audits, tracked environment-file check and Gitleaks passed | PR dependency review requires a pull-request event |
| README architecture and forecasting disclosure | `README.md`; `docs/ARCHITECTURE.md`; `docs/ASSUMPTIONS_AND_LIMITATIONS.md` | Reconciled against source, seed and tests in this audit | No clinical or production-readiness claim |
| Modularization refactor | Seed, scenario, redistribution, procurement workflow and simulation packages | Historical local tests and CI 48408059147 (545 backend, 189 frontend, 37 Playwright) passed | No remaining split is justified solely by file size |

## Historical local authentication and accessibility evidence (2026-12-09; pre-125caa0)

Source context: `main` at `f7d584d` plus uncommitted changes, executed 2026-12-09. Full backend
suite: 544 passed, 0 skipped, in 444.32 seconds against isolated `medirelay_test` on localhost
port 5434 (configured port 5433 was occupied by a separate local PostgreSQL process). Migration
0005 downgrade-to-base and upgrade-to-head passed. Ruff check/format passed for all touched
backend test/migration files; the earlier full Ruff check/format, Mypy (159 source files) and
OpenAPI freshness checks also passed. Frontend typecheck, lint, format, 189 tests in 25 files and
production build passed. The focused feature/API-contract run passed 58 tests in 4 files.

Local browser verification scanned only `/login` and `/signup` with axe WCAG 2.2 A/AA tags at
390×844, 768×1024 and 1280×960: zero violations at every viewport and no horizontal overflow.
Axe reported `color-contrast` as incomplete for both pages at the two larger viewports, so contrast
still requires human review. Full Playwright coverage and protected-page scans were not run because
the API and active E2E administrator credentials were unavailable. See
`docs/ACCESSIBILITY_AUDIT.md`. Migration 0005 was exercised only through downgrade/upgrade against
the isolated test database; no hosted CI, production deployment, commit or push occurred for this
verification.

## Earlier local check results

The results below are from the preceding quality/modularization worktree, before the current
auth restoration. They are historical and do not verify the current worktree.

Code-quality verification was executed against the historical remediation tree based on
`aef5749`; efficiency verification was executed on commit `9579739` and committed in `172393a`.
The earlier report's references to uncommitted work describe that 2026-12-09 worktree only, not
the current `e816709` baseline or this documentation reconciliation.

- Backend code-quality `.venv\Scripts\python -m pytest -q`: 498 passed in 523.35 seconds, including PostgreSQL
  integration on the isolated `_test` database.
- Backend efficiency final `.venv\Scripts\python -m pytest -q`: 502 passed in 472.34 seconds,
  including PostgreSQL integration on commit `172393a`.
- Backend Ruff lint, Ruff format check (160 files), Mypy (118 source files), and generated OpenAPI
  freshness check: passed.
- Frontend typecheck, ESLint, Prettier, 166 tests in 20 files, and production build: passed. The
  first final-gate attempt flagged formatting in two files; after formatting, the check passed. An
  earlier test attempt had one timeout; the isolated test and complete rerun passed without changing
  timeout settings.
- Frontend production build warns that the main (1,123.96 kB) and Digital Twin (1,040.79 kB) chunks
  exceed the 500 kB warning threshold.
- `npm audit --audit-level=moderate`: passed with 0 vulnerabilities.
- Local Playwright: 28 passed in 12.1 minutes, including 17 axe scans and six responsive viewports.
  The run used synthetic data on the isolated `_test` database and preceded the final URL-bound
  refinements; the refinements were covered by the final frontend unit suite.
- `git diff --check` passed and the efficiency/API benchmark diff was reviewed.
-   Manual keyboard/screen-reader review, production deployment seed/restart verification, PostgreSQL
  API latency/SQL counts, local Python dependency/secret scans, and pull-request dependency review
  were not run for that earlier uncommitted remediation tree. The current worktree's status is
  recorded in the verification section above.

The hosted run on `aef5749` verifies only that committed base, not later efficiency,
modularization, or authenticated-access changes. See `docs/PROJECT_STATE.md` for current local
verification and provenance.

## Prior no-login worktree verification (2026-12-09; not current)

- Source context: a no-login worktree based on `main` at `34c6526`; its local application database
  was inspected read-only and not migrated, reset or seeded. The auth files have since been
  restored from the committed version.
- Backend `.venv\Scripts\python -m pytest -q`: 503 passed in 497.72 seconds, including PostgreSQL
  integration against `medirelay_test`.
- Backend Ruff lint, Ruff format check (189 files), Mypy (147 source files), and OpenAPI freshness
  passed after the performance changes.
- Focused procurement, seed-scenario and dashboard-window tests: 53 passed. The dashboard now
  reuses its computed stockout forecast for procurement and loads selected database columns rather
  than hydrating full ORM entities.
- Paired read-only API benchmark on the same `_test` dataset: dashboard median 2.4582 s before vs
  1.2028 s after (51.1% lower); 15 SQL statements in each path; response bodies were identical at
  20,985 bytes.
- Final `benchmark_analytics --include-api` run: dashboard 1.7282 s median / 15 SQL queries;
  forecasts 0.7354 s / 7; procurement 0.6873 s / 8; inventory 0.0350 s / 2; expiry 0.7004 s / 7.
- Frontend typecheck, ESLint, Prettier, 166 Vitest tests in 20 files, and production build: passed
  on that no-login worktree.
  The build still warns about the 1,123.96 kB main and 1,040.79 kB Digital Twin chunks.
- `npm audit --audit-level=moderate` reported 0 vulnerabilities; `pip-audit` reported no known
  vulnerabilities.
- Application DB smoke checks returned HTTP 200 for facilities and dashboard; isolated test API
  health, metadata and facility reads also returned HTTP 200.
- Isolated E2E was stopped before its final summary; the last output showed 17 axe scans passed, but
  the overall Playwright/accessibility result is unverified. Manual keyboard/screen-reader review,
  production deployment seed/restart verification, and hosted CI on this checkout remain unverified.

## Historical auth-restoration verification (2026-12-09; before D-070)

- Historical source context: `main` at `34c6526`, with live-data auth restored from the committed version and
  uncommitted dashboard/documentation updates. The local synthetic `medirelay` database was
  upgraded forward to `0004_identity_sessions`; it was not reset or reseeded.
- Its former no-login synthetic-demo policy was superseded by D-070 and is no longer current.
- Backend: `.venv\Scripts\python -m pytest tests/integration/test_auth.py tests/unit/test_passwords.py tests/unit/test_config_modes.py -q` — 19 passed on two consecutive runs.
- Frontend: `npm run typecheck` — passed; `npm run test -- --maxWorkers=2` — 166 passed in 20 files.
- The default parallel Vitest run had transient 5-second timeouts; the full run with two workers
  completed successfully. Individual reruns of the two initially timed-out tests also passed.
- `.venv\Scripts\python -m alembic upgrade head` (`backend\`) moved the local synthetic database
  from `0003_remove_auth` to `0004_identity_sessions`; `alembic current` confirmed the head revision.
- At this stage, the full backend suite, backend lint/format/typecheck, frontend lint/build,
  OpenAPI freshness and E2E had not yet been rerun after auth restoration. Subsequent local results
  and current blockers are recorded in the verification section above. No hosted CI or production
  deployment verification was run for that historical worktree.
- Follow-up auth UI and seed-reset checks on 2026-12-09, still based on `34c6526`: the focused auth
  and demo-reset integration selectors passed 6 tests, seed-reset Ruff/format checks passed, and
  `npm exec playwright test e2e/golden-flow.spec.ts` passed all five tests. That E2E reset the local
  synthetic demo before/after; the full Playwright suite remains unrerun after the fix.
