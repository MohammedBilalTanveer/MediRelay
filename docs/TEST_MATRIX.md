# MediRelay requirement-to-test matrix

This matrix distinguishes implementation, test existence and executed results. `Passed` refers
only to an executed check; test definitions, skipped tests and workflow configuration are not
evidence of a pass.

## Verification provenance

Current checkout is `main` at `f7d584d` with uncommitted authenticated-access, account UI, test and
documentation updates. D-070 requires sessions for operational access in both synthetic and live
data modes. The auth implementation was already committed in `34c6526`; this work restores and
extends it without dropping the later dashboard changes. The modularization work is committed at
`7c0c124`, after starting at `326d24c`;
efficiency commit `172393a` and code-quality commit `9579739` are ancestors.
The earlier audit baseline was `aef57493e72e0be372e62f5b9f7fc56c5c29d806`
(documentation-only). Hosted CI [run 48141471247](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48141471247)
completed successfully on 2026-12-08 for that commit; its backend, frontend, Playwright/accessibility,
and dependency/secret-scan jobs passed. The pull-request dependency review was skipped because the
run was triggered by a push. The latest application-source revision covered by the preceding
successful hosted run is `e914d0b2d624aa761e4fd4189e69caffe5699cf1`, run
[48133586439](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48133586439).
Those hosted runs predate the current `f7d584d` worktree and do not verify D-070 changes.

Code-quality commit `9579739` and efficiency commit `172393a` are already committed. This
modularization work starts from `326d24c` and is reported separately below; neither hosted CI run
covers the modularization edits.

| Requirement | Implementation / test evidence | Latest evidence | Remaining gap |
|---|---|---|---|
| P1.1 Public mutation safety | `backend/app/api/rate_limit.py`; `backend/tests/unit/test_api_foundation.py`; API/workflow integration tests | On 2026-12-09, full current backend suite: 544 passed, including PostgreSQL mutation/workflow integration, on the uncommitted `f7d584d` worktree | No separate production abuse exercise |
| D-070/D-071 Authentication and account lifecycle | `backend/app/core/sessions.py`; `backend/app/core/permissions.py`; `backend/app/api/v1/admin_users.py`; `backend/tests/integration/test_auth.py`; `frontend/src/features/admin/AdminUsersPage.test.tsx` | On 2026-12-09, full backend suite passed 544 tests including PostgreSQL auth/admin lifecycle and migration checks; frontend suite passed 189 tests and the focused fixture/contract selection passed 58 | Full current Playwright run and manual screen-reader/keyboard review remain outstanding |
| P1.2 Continuous integration | `.github/workflows/ci.yml` | Latest hosted run `48141471247` passed backend, frontend, Playwright/accessibility and dependency/secret jobs | Pull request dependency review was skipped because the run was a push |
| P1.3 Forecast and stock calculations | Demand, forecast, projection and expiry unit tests; API integration and frontend analytics tests | On 2026-12-09, current backend suite: 544 passed including PostgreSQL API integration; frontend suite: 189 passed | No production workload or latency claim |
| P1.4 Simulated transfer correctness | `backend/tests/integration/test_api_m6.py`, `test_api_m7.py`, `test_workflow_concurrency.py`; `frontend/e2e/golden-flow.spec.ts` | On 2026-12-09, full backend run on uncommitted `f7d584d`: 544 passed including PostgreSQL transfer/concurrency tests; full frontend tests passed 189 | Current full Playwright suite remains outstanding |
| P1.5 Crisis Lab isolation | `backend/tests/unit/test_scenario.py`; `backend/tests/integration/test_api_simulations.py`; golden-flow E2E | Current backend suite passed 544 tests, including PostgreSQL simulation integration | Current E2E and hosted production database verification remain outstanding |
| P1.6 Synthetic seed/bootstrap | `backend/app/seed/loader.py`; `backend/scripts/seed_demo_data.py`; `backend/scripts/bootstrap_admin.py`; seed and auth tests | On 2026-12-09, current full backend suite passed 544 tests; migration 0005 downgrade/upgrade integration passed | Fresh deployment and existing-data restart persistence remain unverified |
| P2.1 Traceable test matrix | This document; `docs/TEST_PLAN.md`; `docs/PROJECT_STATE.md` | Updated 2026-12-09 with explicit dates, commit context and pass/fail/not-run distinctions | Keep evidence synchronized after future runs |
| P2.2 WCAG 2.2 A/AA and responsive layout | `frontend/e2e/accessibility.spec.ts`; `frontend/e2e/layout.spec.ts`; `frontend/e2e/auth.spec.ts` | Current `f7d584d` worktree: local axe spot-check of `/login` and `/signup` had zero violations at 390×844, 768×1024 and 1280×960; no horizontal overflow | Full Playwright scans were blocked by missing API/E2E admin credentials; axe marked color contrast incomplete at larger viewports; manual keyboard/screen-reader review not independently verified |
| P2.3 Procurement and recall/quarantine E2E | `frontend/e2e/golden-flow.spec.ts`; supporting API cases in `backend/tests/integration/test_api_m6.py` and `test_api_m7.py` | Current backend run: 544 passed, including PostgreSQL workflow tests, on 2026-12-09; prior Playwright results are historical | Current Playwright and manual production workflow review not performed |
| P2.4 Reproducible performance | `backend/scripts/benchmark_analytics.py`; `docs/PERFORMANCE_BASELINE.md`; `docs/TEST_PLAN.md` | Prior no-login worktree on `medirelay_test`, five interleaved dashboard samples: 2.4582 s before vs 1.2028 s after; 15 SQL queries and identical response bytes | Benchmark not rerun after auth restoration; production/load testing and manual browser performance tracing remain unverified |
| P2.5 Procurement filtering/pagination | `backend/app/api/v1/procurement.py`; `backend/app/services/procurement.py`; `backend/tests/integration/test_api_m6.py`; frontend procurement tests | Current backend run: 544 passed including PostgreSQL procurement assertions; current frontend suite: 189 passed | Production API latency was not benchmarked |
| P2.6 Combined pending-approval KPI | `backend/app/api/v1/dashboard.py`; `backend/tests/integration/test_api_read.py`; frontend shell/overview tests | Current backend run: 544 passed including PostgreSQL dashboard assertions; current frontend suite: 189 passed | No production workload or latency measurements |
| P2.7 Filters and FEFO detail | Forecast, expiry, inventory and procurement APIs/services; integration read/M6 tests; frontend feature tests | Current backend run: 544 passed including PostgreSQL filter assertions; current frontend suite: 189 passed; FEFO shares the usable-lot projection logic | Remaining filters are documented in the prior results |
| P2.8 Dependency and secret hygiene | `.github/workflows/ci.yml`; dependency lockfiles; environment-file checks | Hosted scan on `aef5749`: Python and npm audits, tracked environment-file check, and Gitleaks passed | Local scans have not been rerun on uncommitted edits; pull-request dependency review not exercised on the push event |
| README architecture and forecasting disclosure | `README.md`; `docs/ARCHITECTURE.md`; `docs/ASSUMPTIONS_AND_LIMITATIONS.md` | Architecture diagram and deterministic-forecast disclosure updated/reviewed 2026-12-09 | Revalidate after structural or deployment changes |
| Modularization refactor | Seed, scenario, redistribution, procurement workflow and simulation packages | Starting commit `326d24c`; 502 backend tests, 166 frontend tests and 28 Playwright tests passed locally after extraction; seed digest unchanged | Remaining large frontend routes and test-module splits are assessed but not split solely for size |

## Current authentication and accessibility evidence (2026-12-09)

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

Code-quality verification was executed against the uncommitted remediation tree based on
`aef5749`; efficiency verification was executed on commit `9579739` and committed in `172393a`.
At the time of those earlier checks, the documentation update was the only remaining uncommitted
work; the current source and documentation edits are listed separately below.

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
