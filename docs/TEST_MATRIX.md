# MediRelay requirement-to-test matrix

This matrix distinguishes implementation, test existence and executed results. `Passed` refers
only to an executed check; test definitions, skipped tests and workflow configuration are not
evidence of a pass.

## Verification provenance

Local test, lint, type, build and benchmark results below ran on 2026-12-09 against the working
tree based on `main` commit `249bef92aaa54d011a4456835b019dd4ebfaf054`. The tree contained
uncommitted changes, so these results do not represent a committed revision. Hosted CI run
`48087877629` was run on 2026-12-08 against that base commit and failed overall.

| Requirement | Implementation / test evidence | Latest evidence | Remaining gap |
|---|---|---|---|
| P1.1 Public mutation safety | `backend/app/api/rate_limit.py`; `backend/tests/unit/test_api_foundation.py`; API/workflow integration tests | Backend unit and full suites passed locally (2026-12-09); the hosted base-commit run had a limiter-reset regression failure | No later hosted run verifies the local fix |
| P1.2 Continuous integration | `.github/workflows/ci.yml` | Hosted run `48087877629` (2026-12-08, base commit) ran dependency/secret and frontend jobs successfully but failed backend and Playwright jobs | Current working-tree changes have not run in hosted CI |
| P1.3 Forecast and stock calculations | Demand, forecast, projection and expiry unit tests; API integration and frontend analytics tests | Backend full suite: 497 passed; frontend tests: 138 passed (2026-12-09) | No performance target or production latency claim |
| P1.4 Simulated transfer correctness | `backend/tests/integration/test_api_m6.py`, `test_api_m7.py`, `test_workflow_concurrency.py`; `frontend/e2e/golden-flow.spec.ts` | Backend full suite, including PostgreSQL workflow/concurrency coverage, passed locally | Local browser lifecycle was not rerun; hosted E2E previously failed in procurement flow |
| P1.5 Crisis Lab isolation | `backend/tests/unit/test_scenario.py`; `backend/tests/integration/test_api_simulations.py`; golden-flow E2E | Backend full suite and analytics benchmark passed locally | Current-tree E2E was not run locally |
| P1.6 Synthetic seed/bootstrap | `backend/tests/unit/test_seed_builder.py`, `test_seed_cli.py`; `backend/tests/integration/test_seed_scenarios.py` | Backend full suite, including PostgreSQL integration, passed locally | Fresh hosted deployment and persistent-data behavior across application restarts were not exercised |
| P2.1 Traceable test matrix | This document; `docs/TEST_PLAN.md`; `docs/PROJECT_STATE.md` | Updated 2026-12-09 with explicit dates, commit context and pass/fail/not-run distinctions | Keep evidence synchronized after future runs |
| P2.2 WCAG 2.2 A/AA and responsive layout | `frontend/e2e/accessibility.spec.ts`; `frontend/e2e/layout.spec.ts`; keyboard/focus assertions in `frontend/e2e/golden-flow.spec.ts` | Hosted base-commit run's 17 axe scans passed; its layout check failed at `/system` at 768×1024 by 6 px | Current-tree scans and manual keyboard/focus review not run |
| P2.3 Procurement and recall/quarantine E2E | `frontend/e2e/golden-flow.spec.ts`; supporting API cases in `backend/tests/integration/test_api_m6.py` and `test_api_m7.py` | Backend API tests passed; hosted base-commit procurement flow failed because expected received-state text was absent | Current-tree procurement, recall and quarantine browser flows not run; later CI unavailable |
| P2.4 Reproducible performance | `backend/scripts/benchmark_analytics.py`; results in `docs/TEST_PLAN.md` | Pure forecasting, procurement, redistribution, strategy, scenario and traced-memory benchmarks ran locally on 2026-12-09 | Read-only PostgreSQL API latency and SQL counts not measured |
| P2.5 Procurement filtering/pagination | `backend/app/api/v1/procurement.py`; `backend/app/services/procurement.py`; `backend/tests/integration/test_api_m6.py`; frontend procurement tests | Backend and frontend test suites passed locally | PostgreSQL API latency was not benchmarked; some UI filters still need contract support |
| P2.6 Combined pending-approval KPI | `backend/app/api/v1/dashboard.py`; `backend/tests/integration/test_api_read.py`; frontend shell/overview tests | Backend and frontend test suites passed locally | No production workload or latency measurements |
| P2.7 Filters and FEFO detail | Forecast, expiry, inventory and procurement APIs/services; integration read/M6 tests; frontend feature tests | Backend and frontend test suites passed locally; FEFO shares the usable-lot projection logic | Procurement search/supplier/region and Forecast/Expiry category/data-quality filters, plus Inventory FEFO position, remain limited |
| P2.8 Dependency and secret hygiene | `.github/workflows/ci.yml`; dependency lockfiles; environment-file checks | Hosted dependency and secret scan job passed on 2026-12-08 at base commit | Current uncommitted changes have not been scanned in hosted CI |
| README architecture and forecasting disclosure | `README.md`; `docs/ARCHITECTURE.md`; `docs/ASSUMPTIONS_AND_LIMITATIONS.md` | Architecture diagram and deterministic-forecast disclosure updated/reviewed 2026-12-09 | Revalidate after structural or deployment changes |

## Latest local check results

All commands ran on 2026-12-09 on the working tree based on commit
`249bef92aaa54d011a4456835b019dd4ebfaf054`; see `docs/PROJECT_STATE.md` for the dirty-tree
qualification and durations.

- Backend unit tests: 338 passed.
- Backend full suite: 497 passed, including PostgreSQL integration.
- Backend Ruff lint, Ruff format check and Mypy: passed.
- Frontend typecheck, lint, format check, 138 tests and production build: passed.
- E2E/accessibility, local security scans, deployment seed/restart verification and hosted CI on
  the changed tree: not run. The hosted base-commit outcomes are recorded above.
