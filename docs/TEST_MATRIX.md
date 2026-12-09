# MediRelay requirement-to-test matrix

This matrix distinguishes implementation, test existence and executed results. `Passed` refers
only to an executed check; test definitions, skipped tests and workflow configuration are not
evidence of a pass.

## Verification provenance

Current checkout is `main` at `34c6526` with the committed live-data auth restored and uncommitted
auth UI, seed-reset, dashboard and documentation updates. The synthetic demo remains no-login. The
modularization work is committed at `7c0c124`, after starting at `326d24c`;
efficiency commit `172393a` and code-quality commit `9579739` are ancestors.
The earlier audit baseline was `aef57493e72e0be372e62f5b9f7fc56c5c29d806`
(documentation-only). Hosted CI [run 48141471247](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48141471247)
completed successfully on 2026-12-08 for that commit; its backend, frontend, Playwright/accessibility,
and dependency/secret-scan jobs passed. The pull-request dependency review was skipped because the
run was triggered by a push. The latest application-source revision covered by the preceding
successful hosted run is `e914d0b2d624aa761e4fd4189e69caffe5699cf1`, run
[48133586439](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48133586439).

Code-quality commit `9579739` and efficiency commit `172393a` are already committed. This
modularization work starts from `326d24c` and is reported separately below; neither hosted CI run
covers the modularization edits.

| Requirement | Implementation / test evidence | Latest evidence | Remaining gap |
|---|---|---|---|
| P1.1 Public mutation safety | `backend/app/api/rate_limit.py`; `backend/tests/unit/test_api_foundation.py`; API/workflow integration tests | Full backend suite passed locally on the uncommitted `aef5749` worktree; hosted CI `48141471247` passed on `aef5749` | No separate production abuse exercise |
| P1.2 Continuous integration | `.github/workflows/ci.yml` | Latest hosted run `48141471247` passed backend, frontend, Playwright/accessibility and dependency/secret jobs | Pull request dependency review was skipped because the run was a push |
| P1.3 Forecast and stock calculations | Demand, forecast, projection and expiry unit tests; API integration and frontend analytics tests | Modularization final backend 502 passed and frontend 166 passed locally | No production workload or latency claim |
| P1.4 Simulated transfer correctness | `backend/tests/integration/test_api_m6.py`, `test_api_m7.py`, `test_workflow_concurrency.py`; `frontend/e2e/golden-flow.spec.ts` | On 2026-12-09, the targeted demo-reset integration test passed and all five golden-flow E2E tests passed on the uncommitted `34c6526` worktree; prior full E2E run was 30 passed, 1 failed at reset, 4 not run | Full backend and full E2E reruns remain outstanding |
| P1.5 Crisis Lab isolation | `backend/tests/unit/test_scenario.py`; `backend/tests/integration/test_api_simulations.py`; golden-flow E2E | Prior no-login worktree backend suite and local Crisis Lab E2E passed | No hosted production database verification; current full backend and E2E reruns remain outstanding |
| P1.6 Synthetic seed/bootstrap | `backend/app/seed/loader.py`; `backend/tests/unit/test_seed_builder.py`, `test_seed_cli.py`; `backend/tests/integration/test_seed_scenarios.py`, `test_auth.py` | On 2026-12-09, auth plus demo-reset integration selectors passed (6 tests); regression coverage confirms reseeding retains user facility memberships on the uncommitted `34c6526` worktree | Full backend rerun, fresh production deployment and existing-data restart persistence not manually verified |
| P2.1 Traceable test matrix | This document; `docs/TEST_PLAN.md`; `docs/PROJECT_STATE.md` | Updated 2026-12-09 with explicit dates, commit context and pass/fail/not-run distinctions | Keep evidence synchronized after future runs |
| P2.2 WCAG 2.2 A/AA and responsive layout | `frontend/e2e/accessibility.spec.ts`; `frontend/e2e/layout.spec.ts`; `frontend/e2e/auth.spec.ts` | On 2026-12-09, three auth-route axe scans, six layout viewport checks and four auth E2E tests passed on the uncommitted `34c6526` worktree; prior broader runs passed 17 axe scans | Full Playwright suite not rerun after the demo-reset fix; manual keyboard-only and screen-reader review not performed |
| P2.3 Procurement and recall/quarantine E2E | `frontend/e2e/golden-flow.spec.ts`; supporting API cases in `backend/tests/integration/test_api_m6.py` and `test_api_m7.py` | Prior local and hosted Playwright runs passed 28 tests; prior no-login backend worktree passed 503 tests | Current backend/E2E reruns remain outstanding; manual production workflow review not performed |
| P2.4 Reproducible performance | `backend/scripts/benchmark_analytics.py`; `docs/PERFORMANCE_BASELINE.md`; `docs/TEST_PLAN.md` | Prior no-login worktree on `medirelay_test`, five interleaved dashboard samples: 2.4582 s before vs 1.2028 s after; 15 SQL queries and identical response bytes | Benchmark not rerun after auth restoration; production/load testing and manual browser performance tracing remain unverified |
| P2.5 Procurement filtering/pagination | `backend/app/api/v1/procurement.py`; `backend/app/services/procurement.py`; `backend/tests/integration/test_api_m6.py`; frontend procurement tests | Prior no-login worktree backend/frontend suites passed locally | Full suite not rerun on current worktree; PostgreSQL API latency was not benchmarked |
| P2.6 Combined pending-approval KPI | `backend/app/api/v1/dashboard.py`; `backend/tests/integration/test_api_read.py`; frontend shell/overview tests | Prior no-login worktree backend/frontend suites passed locally | Full suite not rerun on current worktree; no production workload or latency measurements |
| P2.7 Filters and FEFO detail | Forecast, expiry, inventory and procurement APIs/services; integration read/M6 tests; frontend feature tests | Prior no-login worktree backend/frontend suites passed locally; FEFO shares the usable-lot projection logic | Full suite not rerun on current worktree; remaining filters are documented in the prior results |
| P2.8 Dependency and secret hygiene | `.github/workflows/ci.yml`; dependency lockfiles; environment-file checks | Hosted scan on `aef5749`: Python and npm audits, tracked environment-file check, and Gitleaks passed | Local scans have not been rerun on uncommitted edits; pull-request dependency review not exercised on the push event |
| README architecture and forecasting disclosure | `README.md`; `docs/ARCHITECTURE.md`; `docs/ASSUMPTIONS_AND_LIMITATIONS.md` | Architecture diagram and deterministic-forecast disclosure updated/reviewed 2026-12-09 | Revalidate after structural or deployment changes |
| Modularization refactor | Seed, scenario, redistribution, procurement workflow and simulation packages | Starting commit `326d24c`; 502 backend tests, 166 frontend tests and 28 Playwright tests passed locally after extraction; seed digest unchanged | Remaining large frontend routes and test-module splits are assessed but not split solely for size |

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
- Manual keyboard/screen-reader review, production deployment seed/restart verification, PostgreSQL
  API latency/SQL counts, local Python dependency/secret scans, and pull-request dependency review
  were not run for that earlier uncommitted remediation tree. The current auth restoration's status is
  listed separately below.

The hosted run on `aef5749` verifies only that committed base, not efficiency, modularization, or
the current auth-restoration worktree. See `docs/PROJECT_STATE.md` for provenance and current runs.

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

## Current auth-restoration verification (2026-12-09)

- Source context: `main` at `34c6526`, with live-data auth restored from the committed version and
  uncommitted dashboard/documentation updates. The local synthetic `medirelay` database was
  upgraded forward to `0004_identity_sessions`; it was not reset or reseeded.
- Backend: `.venv\Scripts\python -m pytest tests/integration/test_auth.py tests/unit/test_passwords.py tests/unit/test_config_modes.py -q` — 19 passed on two consecutive runs.
- Frontend: `npm run typecheck` — passed; `npm run test -- --maxWorkers=2` — 166 passed in 20 files.
- The default parallel Vitest run had transient 5-second timeouts; the full run with two workers
  completed successfully. Individual reruns of the two initially timed-out tests also passed.
- `.venv\Scripts\python -m alembic upgrade head` (`backend\`) moved the local synthetic database
  from `0003_remove_auth` to `0004_identity_sessions`; `alembic current` confirmed the head revision.
- Full backend suite, backend lint/format/typecheck, frontend lint/build, OpenAPI freshness and E2E
  have not been rerun after auth restoration. No hosted CI or production deployment verification
  has been run for this worktree; no hosted/live database was changed.
- Follow-up auth UI and seed-reset checks on 2026-12-09, still based on `34c6526`: the focused auth
  and demo-reset integration selectors passed 6 tests, seed-reset Ruff/format checks passed, and
  `npm exec playwright test e2e/golden-flow.spec.ts` passed all five tests. That E2E reset the local
  synthetic demo before/after; the full Playwright suite remains unrerun after the fix.
