# MediRelay requirement-to-test matrix

Which tests cover each requirement. `Passed` refers only to an executed check; test definitions and
workflow configuration are not evidence of a pass.

## Latest verification

Every test named below ran in these runs (details in `docs/PROJECT_STATE.md`):

- Hosted [CI run 48530791374](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48530791374)
  on `a3c3e9f` (2026-12-10 UTC): all applicable jobs passed.
- Local at `86933cf` (2026-12-10): backend 804 passed, frontend 325 passed, Playwright 66 passed.
- Local after the D-088 split (on `cce680d`, 2026-12-10): backend 804 passed, frontend 325 passed with
  identical collected test names; Playwright not rerun (no runtime change).

## Decisions D-075 to D-087

| Requirement | Evidence |
|---|---|
| D-075 Org admins cannot manage administrators | `tests/integration/test_account_lifecycle.py` (6 tests: session revocation, CSRF/Origin, org scope) |
| D-076 Proxy-aware client identity | `tests/unit/test_client_identity.py` and property test |
| D-077 Enforced CSP, eval-free validation | `src/lib/api/json-schema.test.ts`, `src/test/security-headers.test.ts`; Playwright `csp.spec.ts` 0 violations on 23 routes |
| D-078 API `no-store` and CSP headers | `tests/unit/test_api_foundation.py` |
| D-079 Gates and property tests | Ruff C901 and ESLint complexity clean; `tests/unit/test_properties.py` 7 passed |
| D-082 Coverage gate and accessibility states | `vite.config.ts` thresholds; `src/styles/contrast.test.ts` (44 checks); `e2e/accessibility-states.spec.ts` (detail pages, drawer, dialog, skip link) |
| D-083 Complexity limit 15 (now 10, D-084) | Old-versus-new differential runs (60,000 generated forecast and projection cases, 0 differences); `test_forecasting_edges.py::test_classify_stockout_risk_applies_rules_in_order` |
| D-084 Complexity 10, 400-line module cap | Ruff C901 and ESLint `complexity` 10 clean; `tests/unit/test_module_size.py`; differential runs with 0 differences (D-084) |
| D-085 Node 22.13 alignment | `src/test/node-version.test.ts`; `npm ci` on 22.13.0 succeeds, an unsatisfiable engine fails with `EBADENGINE` |
| D-086 axe incomplete items resolved | `e2e/contrast.ts`; both accessibility specs: 526 nodes measured, lowest 5.17:1, 0 unresolved, 0 violations at `86933cf` |
| D-087 / E7 Expiry recommended action | `tests/unit/test_expiry_actions.py` (incl. recipient-search cross-check); `test_api_read.py::test_expiry_rows_carry_the_e7_recommended_action`; `src/features/expiry/expiry.test.tsx` |
| Copilot inventory tool reads, never writes | `test_assistant.py::test_inventory_tool_reports_usable_stock_from_the_ledger_and_writes_nothing` |
| T8 dispatch reservation match (P1) | `test_api_m7_guards.py::test_dispatch_rejects_a_reservation_that_no_longer_matches_the_item` |

## Product requirements

| Requirement | Implementation / test evidence | Remaining gap |
|---|---|---|
| P1.1 Public mutation safety | `backend/app/api/rate_limit.py`; `backend/tests/unit/test_api_foundation.py`; API/workflow integration tests | No separate production abuse exercise; limiter is process-local |
| D-070/D-071 Authentication and account lifecycle | `backend/app/core/sessions.py`; `backend/app/core/permissions.py`; `backend/app/api/v1/admin_users.py`; `backend/tests/integration/test_auth.py`; admin UI tests | Owner reports manual accessibility review complete; not independently reproduced |
| P1.2 Continuous integration | `.github/workflows/ci.yml` | PR dependency review skipped on push; not a failed check |
| P1.3 Forecast and stock calculations | Demand, forecast, projection and expiry tests; API integration and frontend analytics tests | No production workload, clinical accuracy or latency claim |
| P1.4 Simulated transfer correctness | `backend/tests/integration/test_api_m6*.py`, `test_api_m7*.py`, `test_workflow_concurrency.py`; `frontend/e2e/golden-flow.spec.ts` | Actions are simulated; no physical shipment validation |
| P1.5 Crisis Lab isolation | `backend/tests/unit/test_scenario.py`; `backend/tests/integration/test_api_simulations.py`; golden-flow E2E | No hosted production database isolation test |
| P1.6 Synthetic seed/bootstrap | `backend/app/seed/loader.py`; `backend/scripts/seed_demo_data.py`; `backend/scripts/bootstrap_admin.py`; seed/auth tests | Owner reports a live smoke test complete; exact deployment assertions not retained |
| P2.1 Traceable test matrix | This document; `docs/TEST_PLAN.md`; `docs/PROJECT_STATE.md` | Keep evidence synchronized after future runs |
| P2.2 WCAG 2.2 A/AA and responsive layout | `frontend/e2e/accessibility.spec.ts`; `frontend/e2e/layout.spec.ts`; `frontend/e2e/auth.spec.ts` | axe `incomplete` items are resolved and measured (D-086); owner reports manual keyboard/screen-reader review complete |
| P2.3 Procurement and recall/quarantine E2E | `frontend/e2e/golden-flow.spec.ts`; API cases in `backend/tests/integration/test_api_m6*.py` and `test_api_m7*.py` | Hosted smoke test is owner-reported separately from CI |
| P2.4 Reproducible performance | `backend/scripts/benchmark_analytics.py`; `docs/PERFORMANCE_BASELINE.md`; `docs/TEST_PLAN.md` | No production/load testing or browser runtime trace |
| P2.5 Procurement filtering/pagination | `backend/app/api/v1/procurement.py`; `backend/app/services/procurement.py`; integration and frontend procurement tests | Production API latency was not benchmarked |
| P2.6 Combined pending-approval KPI | `backend/app/api/v1/dashboard.py`; `backend/tests/integration/test_api_read.py`; frontend shell/overview tests | No production workload or latency measurements |
| P2.7 Filters and FEFO detail | Forecast, expiry, inventory and procurement API/service modules; integration and frontend feature tests | No remaining contract gap identified |
| P2.8 Dependency and secret hygiene | `.github/workflows/ci.yml`; dependency lockfiles; environment-file checks | PR dependency review requires a pull-request event |
| README architecture and forecasting disclosure | `README.md`; `docs/ARCHITECTURE.md`; `docs/ASSUMPTIONS_AND_LIMITATIONS.md` | No clinical or production-readiness claim |
| Modularization refactor | Seed, scenario, redistribution, procurement workflow and simulation packages | No remaining split is justified solely by file size |
