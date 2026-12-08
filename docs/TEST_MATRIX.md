# MediRelay requirement-to-test matrix

This matrix points to the current implementation evidence and distinguishes test existence from
test execution. PostgreSQL integration and browser E2E results are not inferred from skipped tests
or from workflow configuration.

| Requirement | Implementation / test evidence | Latest evidence | Remaining gap |
|---|---|---|---|
| P1.1 Public mutation safety | `backend/app/api/rate_limit.py`; `backend/tests/unit/test_api_foundation.py`; integration API/workflow tests | Backend unit tests pass; rate-limit regression is included | PostgreSQL transition, rollback and concurrency assertions skipped without the isolated DB |
| P1.2 Continuous integration | `.github/workflows/ci.yml` | Workflow syntax was locally parsed; workflow includes PostgreSQL, frontend, E2E, dependency and secret jobs | Hosted GitHub Actions has not run |
| P1.3 Forecast and stock calculations | `backend/tests/unit/test_demand.py`, `test_forecasting.py`, `test_projection.py`, `test_expiry.py`; `backend/tests/integration/test_api_read.py`; frontend analytics tests | Pure backend and frontend suites pass | DB-backed API parity assertions skipped |
| P1.4 Simulated transfer correctness | `backend/tests/integration/test_api_m6.py`, `test_api_m7.py`, `test_workflow_concurrency.py`; `frontend/e2e/golden-flow.spec.ts` | Unit suite passes; E2E is defined | PostgreSQL lifecycle, locking, audit and browser flow not executed |
| P1.5 Crisis Lab isolation | `backend/tests/unit/test_scenario.py`; `backend/tests/integration/test_api_simulations.py`; golden-flow E2E | Pure scenario tests and benchmark run | PostgreSQL snapshot persistence/isolation assertions and E2E not executed |
| P1.6 Synthetic seed/bootstrap | `backend/tests/unit/test_seed_builder.py`, `test_seed_cli.py`; `backend/tests/integration/test_seed_scenarios.py` | Seed builder/CLI unit tests pass | Empty/seeded database idempotency and restart preservation not verified |
| P2.1 Traceable test matrix | This document; `docs/TEST_PLAN.md` | Requirement links and blocked evidence recorded | Keep synchronized when requirements or tests change |
| P2.2 WCAG 2.2 A/AA and responsive layout | `frontend/e2e/accessibility.spec.ts`; `frontend/e2e/layout.spec.ts`; keyboard focus-trap assertions in `frontend/e2e/golden-flow.spec.ts` | Axe WCAG 2.2 AA tag is supported; 17 scans and six viewport tests are discoverable | Browser scan and manual keyboard/focus review not run |
| P2.3 Procurement and recall/quarantine E2E | `frontend/e2e/golden-flow.spec.ts`; supporting API cases in `backend/tests/integration/test_api_m6.py` and `test_api_m7.py` | New simulated procurement lifecycle and batch status flows are defined | Browser flows not run against an isolated seeded database |
| P2.4 Reproducible performance | `backend/scripts/benchmark_analytics.py`; results in `docs/TEST_PLAN.md` | Pure forecasting, procurement, redistribution, strategy, scenario and traced-memory runs completed | Read-only PostgreSQL API latency and SQL counts not measured |
| P2.5 Procurement filtering/pagination | `backend/app/api/v1/procurement.py`; `backend/app/services/procurement.py`; `backend/tests/integration/test_api_m6.py`; frontend procurement tests | Frontend tests pass; filters are implemented server-side | API sorting/totals/filter assertions and DB latency not run |
| P2.6 Combined pending-approval KPI | `backend/app/api/v1/dashboard.py`; `backend/tests/integration/test_api_read.py`; frontend shell/overview tests | Frontend regressions pass | Backend combined-count assertion skipped without PostgreSQL |
| P2.7 Filters and FEFO detail | Forecast, expiry, inventory and procurement API/service modules; integration read/M6 tests; frontend feature tests | Frontend tests pass; FEFO uses shared `usable_lots` logic | PostgreSQL filter and batch-detail assertions skipped |
| P2.8 Dependency and secret hygiene | `.github/workflows/ci.yml`; dependency lockfiles; tracked environment-file check | `pip-audit -r backend/requirements-dev.txt`: no known vulnerabilities; `npm audit --audit-level=moderate`: 0 vulnerabilities; `.env` is not tracked | Hosted Gitleaks and dependency-review jobs not run locally |
| README architecture and forecasting disclosure | `README.md`; `docs/ARCHITECTURE.md`; `docs/ASSUMPTIONS_AND_LIMITATIONS.md` | Mermaid architecture and deterministic-forecast disclosure are present | Recheck diagram against future structural changes |

## Latest local suite results

- Backend: `backend/.venv/Scripts/python.exe -m pytest -q` — **339 passed, 158 skipped**. Every
  skip reported that the isolated test database was unreachable.
- Frontend: `npm run test` — **138 passed** after the E2E-only edits; `npm run typecheck`,
  `npm run lint`, `npm run format:check`, production `npm run build`, and Playwright test discovery
  passed.
- E2E, accessibility, PostgreSQL integration, seed restart preservation, and hosted CI are not
  reported as passing. Docker Desktop is unavailable in this environment.
