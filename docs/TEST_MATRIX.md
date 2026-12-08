# MediRelay requirement-to-test matrix

This matrix distinguishes implementation, test existence and executed results. `Passed` refers
only to an executed check; test definitions, skipped tests and workflow configuration are not
evidence of a pass.

## Verification provenance

Latest `main` is `e914d0b2d624aa761e4fd4189e69caffe5699cf1`. Hosted CI
[run 48133586439](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48133586439)
completed successfully on 2026-12-08 for that commit. Local quality and benchmark runs below were
executed on 2026-12-09 against its predecessor working tree, `249bef92aaa54d011a4456835b019dd4ebfaf054`;
they are distinguished from the hosted evidence for the committed revision.

| Requirement | Implementation / test evidence | Latest evidence | Remaining gap |
|---|---|---|---|
| P1.1 Public mutation safety | `backend/app/api/rate_limit.py`; `backend/tests/unit/test_api_foundation.py`; API/workflow integration tests | Backend suite passed locally and in hosted CI on `e914d0b` | No separate production abuse exercise |
| P1.2 Continuous integration | `.github/workflows/ci.yml` | Latest hosted run `48133586439` passed backend, frontend, Playwright/accessibility and dependency/secret jobs | Pull request dependency review was skipped because the run was a push |
| P1.3 Forecast and stock calculations | Demand, forecast, projection and expiry unit tests; API integration and frontend analytics tests | Backend hosted suite: 497 passed; frontend hosted suite: 138 passed | No production workload or latency claim |
| P1.4 Simulated transfer correctness | `backend/tests/integration/test_api_m6.py`, `test_api_m7.py`, `test_workflow_concurrency.py`; `frontend/e2e/golden-flow.spec.ts` | Backend PostgreSQL suite passed; hosted golden-flow E2E passed | No manual production workflow run |
| P1.5 Crisis Lab isolation | `backend/tests/unit/test_scenario.py`; `backend/tests/integration/test_api_simulations.py`; golden-flow E2E | Backend suite passed; hosted Crisis Lab flow passed in Playwright | No hosted production database verification |
| P1.6 Synthetic seed/bootstrap | `backend/tests/unit/test_seed_builder.py`, `test_seed_cli.py`; `backend/tests/integration/test_seed_scenarios.py` | Backend PostgreSQL suite passed; CI migrations and synthetic seeding completed before E2E | Fresh production deployment and existing-data restart persistence not manually verified |
| P2.1 Traceable test matrix | This document; `docs/TEST_PLAN.md`; `docs/PROJECT_STATE.md` | Updated 2026-12-09 with explicit dates, commit context and pass/fail/not-run distinctions | Keep evidence synchronized after future runs |
| P2.2 WCAG 2.2 A/AA and responsive layout | `frontend/e2e/accessibility.spec.ts`; `frontend/e2e/layout.spec.ts`; keyboard/focus assertions in `frontend/e2e/golden-flow.spec.ts` | Hosted run on `e914d0b`: 17 axe scans and all six viewport layout checks passed | Manual keyboard-only and screen-reader review not performed |
| P2.3 Procurement and recall/quarantine E2E | `frontend/e2e/golden-flow.spec.ts`; supporting API cases in `backend/tests/integration/test_api_m6.py` and `test_api_m7.py` | Hosted Playwright run on `e914d0b`: all 28 tests passed, including simulated procurement and batch status flows | Manual production workflow review not performed |
| P2.4 Reproducible performance | `backend/scripts/benchmark_analytics.py`; results in `docs/TEST_PLAN.md` | Pure forecasting, procurement, redistribution, strategy, scenario and traced-memory benchmarks ran locally on 2026-12-09 | Read-only PostgreSQL API latency and SQL counts not measured |
| P2.5 Procurement filtering/pagination | `backend/app/api/v1/procurement.py`; `backend/app/services/procurement.py`; `backend/tests/integration/test_api_m6.py`; frontend procurement tests | Backend and frontend test suites passed locally | PostgreSQL API latency was not benchmarked; some UI filters still need contract support |
| P2.6 Combined pending-approval KPI | `backend/app/api/v1/dashboard.py`; `backend/tests/integration/test_api_read.py`; frontend shell/overview tests | Backend and frontend test suites passed locally | No production workload or latency measurements |
| P2.7 Filters and FEFO detail | Forecast, expiry, inventory and procurement APIs/services; integration read/M6 tests; frontend feature tests | Backend and frontend test suites passed locally; FEFO shares the usable-lot projection logic | Procurement search/supplier/region and Forecast/Expiry category/data-quality filters, plus Inventory FEFO position, remain limited |
| P2.8 Dependency and secret hygiene | `.github/workflows/ci.yml`; dependency lockfiles; environment-file checks | Hosted scan on `e914d0b`: Python audit passed, npm audit reported 0 vulnerabilities, tracked environment-file check passed, Gitleaks found no leaks | Pull-request dependency review not exercised on the push event |
| README architecture and forecasting disclosure | `README.md`; `docs/ARCHITECTURE.md`; `docs/ASSUMPTIONS_AND_LIMITATIONS.md` | Architecture diagram and deterministic-forecast disclosure updated/reviewed 2026-12-09 | Revalidate after structural or deployment changes |

## Latest local check results

All local commands ran on 2026-12-09 on the predecessor working tree based on commit
`249bef92aaa54d011a4456835b019dd4ebfaf054`; hosted evidence for current commit
`e914d0b2d624aa761e4fd4189e69caffe5699cf1` is listed separately below and in
`docs/PROJECT_STATE.md`.

- Backend unit tests: 338 passed.
- Backend full suite: 497 passed, including PostgreSQL integration.
- Backend Ruff lint, Ruff format check and Mypy: passed.
- Frontend typecheck, lint, format check, 138 tests and production build: passed.
- Latest hosted CI `48133586439` on `e914d0b`: all four applicable jobs passed. Backend 497 tests;
  frontend 138 tests; Playwright 28 tests, including 17 axe page scans and six responsive viewports;
  Python audit, npm audit (0 vulnerabilities), environment-file check and Gitleaks passed.
- Manual keyboard/screen-reader review, production deployment seed/restart verification, PostgreSQL
  API latency/SQL counts, and pull-request dependency review: not run.
