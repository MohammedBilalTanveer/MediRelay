# MediRelay requirement-to-test matrix

This matrix distinguishes implementation, test existence and executed results. `Passed` refers
only to an executed check; test definitions, skipped tests and workflow configuration are not
evidence of a pass.

## Verification provenance

Latest `main` is `7c0c124` (`update code quality`) after modularization started at
`326d24c`; efficiency commit `172393a` and code-quality commit `9579739` are ancestors.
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
| P1.4 Simulated transfer correctness | `backend/tests/integration/test_api_m6.py`, `test_api_m7.py`, `test_workflow_concurrency.py`; `frontend/e2e/golden-flow.spec.ts` | Local PostgreSQL backend suite and all 28 local E2E tests passed on the uncommitted worktree | No manual production workflow run |
| P1.5 Crisis Lab isolation | `backend/tests/unit/test_scenario.py`; `backend/tests/integration/test_api_simulations.py`; golden-flow E2E | Local backend suite and Crisis Lab E2E passed on the uncommitted worktree | No hosted production database verification |
| P1.6 Synthetic seed/bootstrap | `backend/tests/unit/test_seed_builder.py`, `test_seed_cli.py`; `backend/tests/integration/test_seed_scenarios.py` | Local PostgreSQL suite passed against `_test`; hosted CI migrations and synthetic seeding passed on `aef5749` | Fresh production deployment and existing-data restart persistence not manually verified |
| P2.1 Traceable test matrix | This document; `docs/TEST_PLAN.md`; `docs/PROJECT_STATE.md` | Updated 2026-12-09 with explicit dates, commit context and pass/fail/not-run distinctions | Keep evidence synchronized after future runs |
| P2.2 WCAG 2.2 A/AA and responsive layout | `frontend/e2e/accessibility.spec.ts`; `frontend/e2e/layout.spec.ts`; keyboard/focus assertions in `frontend/e2e/golden-flow.spec.ts` | Local and hosted runs: 17 axe scans and all six viewport layout checks passed | Manual keyboard-only and screen-reader review not performed |
| P2.3 Procurement and recall/quarantine E2E | `frontend/e2e/golden-flow.spec.ts`; supporting API cases in `backend/tests/integration/test_api_m6.py` and `test_api_m7.py` | Local and hosted Playwright runs: all 28 tests passed, including simulated procurement and batch status flows | Manual production workflow review not performed |
| P2.4 Reproducible performance | `backend/scripts/benchmark_analytics.py`; `docs/PERFORMANCE_BASELINE.md`; `docs/TEST_PLAN.md` | Pure, traced-memory, local PostgreSQL API/SQL and frontend build benchmarks ran on 2026-12-09 | Production/load testing and manual browser performance tracing remain unverified |
| P2.5 Procurement filtering/pagination | `backend/app/api/v1/procurement.py`; `backend/app/services/procurement.py`; `backend/tests/integration/test_api_m6.py`; frontend procurement tests | Backend and frontend test suites passed locally | PostgreSQL API latency was not benchmarked; some UI filters still need contract support |
| P2.6 Combined pending-approval KPI | `backend/app/api/v1/dashboard.py`; `backend/tests/integration/test_api_read.py`; frontend shell/overview tests | Backend and frontend test suites passed locally | No production workload or latency measurements |
| P2.7 Filters and FEFO detail | Forecast, expiry, inventory and procurement APIs/services; integration read/M6 tests; frontend feature tests | Backend and frontend test suites passed locally; FEFO shares the usable-lot projection logic | Procurement search/supplier/region and Forecast/Expiry category/data-quality filters, plus Inventory FEFO position, remain limited |
| P2.8 Dependency and secret hygiene | `.github/workflows/ci.yml`; dependency lockfiles; environment-file checks | Hosted scan on `aef5749`: Python and npm audits, tracked environment-file check, and Gitleaks passed | Local scans have not been rerun on uncommitted edits; pull-request dependency review not exercised on the push event |
| README architecture and forecasting disclosure | `README.md`; `docs/ARCHITECTURE.md`; `docs/ASSUMPTIONS_AND_LIMITATIONS.md` | Architecture diagram and deterministic-forecast disclosure updated/reviewed 2026-12-09 | Revalidate after structural or deployment changes |
| Modularization refactor | Seed, scenario, redistribution, procurement workflow and simulation packages | Starting commit `326d24c`; 502 backend tests, 166 frontend tests and 28 Playwright tests passed locally after extraction; seed digest unchanged | Remaining large frontend routes and test-module splits are assessed but not split solely for size |

## Latest local check results

Code-quality verification was executed against the uncommitted remediation tree based on
`aef5749`; efficiency verification was executed on commit `9579739` and committed in `172393a`.
The current documentation update is the only remaining uncommitted work.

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
  API latency/SQL counts, local Python dependency/secret scans, and pull-request dependency review:
  not run for the uncommitted remediation changes.

The hosted run on `aef5749` verifies only that committed base, not efficiency or modularization edits. See
`docs/PROJECT_STATE.md` for the older local baseline and hosted-run details.
