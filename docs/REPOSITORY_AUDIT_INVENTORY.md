# Repository Audit Inventory

_Prepared 2026-12-10 for the repository-wide quality pass. This inventory records what was
inspected and how deeply. It does not claim that every line of every file was reviewed._

## 1. Baseline

| Item | Value |
|---|---|
| Branch at start | `main`, clean working tree, tracking `origin/main` |
| HEAD at start | `0070933e12c6c46c95cf5197c04a603cb7fbe850` (`0070933`; a docs-only commit on top of `e816709`) |
| Remote | `origin` → `https://github.com/MohammedBilalTanveer/MediRelay.git` |
| Worktrees | One (the main checkout); no other worktrees existed |
| Working branch for this pass | Local branch `quality-hardening`, created from `0070933`; not pushed during this audit (later fast-forwarded into `main` with the owner's approval) |
| Tracked files | 405 (`git ls-files`) |
| Toolchain observed | Python 3.12 venv at `backend/.venv`; Node with `frontend/node_modules`; Docker PostgreSQL 17 on `127.0.0.1:5433` |

The historical context supplied with the task (CI run `48417051895` on `0070933`) was not
re-queried from GitHub during this pass. The local results recorded in
[REPOSITORY_REMEDIATION_REPORT.md](./REPOSITORY_REMEDIATION_REPORT.md) are the evidence for this pass.

## 2. Directory structure (tracked paths)

```text
.
├── .github/workflows/ci.yml   CI: backend, frontend, Playwright + axe, dependency/secret scans, PR dependency review
├── backend/
│   ├── alembic/ (env.py, versions/0001–0005)   migrations (history; not a refactor target)
│   ├── app/
│   │   ├── algorithms/    pure domain calculations (demand, projection, forecasting, expiry,
│   │   │                  redistribution_*, strategy, procurement, scenario_*, anomaly, backtest, equity)
│   │   ├── api/           FastAPI dependencies, pagination, rate limiting, client identity, health, v1 routers
│   │   ├── core/          config, clock, sessions, CSRF, passwords, permissions, policy, errors, middleware
│   │   ├── db/            SQLAlchemy base and session factory
│   │   ├── models/        ORM models (reference, inventory, workflow, identity)
│   │   ├── repositories/  bulk analytics input loader
│   │   ├── schemas/       Pydantic API contract models
│   │   ├── seed/          deterministic synthetic dataset builder and loader
│   │   └── services/      read orchestration; workflows (transfers/, procurement_workflow/, simulations/);
│   │                      assistant/; admin users; auth; audit; locking
│   ├── scripts/           bootstrap_admin, seed_demo_data, export_openapi, provision_e2e_admin, benchmark_analytics
│   └── tests/             unit/ (no database) and integration/ (PostgreSQL)
├── docker-compose.yml, docker/postgres/init/   local PostgreSQL 17 and test database initialisation
├── docs/                  contracts, decisions, state, test/accessibility/performance/security evidence
├── frontend/
│   ├── e2e/               Playwright workflow, authentication, layout, CSP and axe specs
│   ├── src/app/           router, auth provider and gates, query client, route permissions
│   ├── src/components/    shared layout, tables, dialogs, charts, badges
│   ├── src/features/      one folder per product area (overview … digital-twin, admin)
│   ├── src/generated/     openapi.json snapshot exported by the backend (generated)
│   ├── src/lib/           API client, response validation, formatting, URL parameters
│   ├── src/types/         TypeScript API types mirrored from the contract
│   └── vercel.json        static hosting headers and API rewrites
├── render.yaml, render-production.yaml   Render blueprints (synthetic demo and live profile)
└── scripts/verify_submission.sh          submission size and hygiene checks
```

## 3. File classification

The table below was produced by a scratch script that classifies every `git ls-files` entry at
`0070933` and counts its lines.

| Classification | Files | Lines |
|---|---:|---:|
| Backend API | 25 | 3,011 |
| Backend API schemas (contract) | 16 | 1,304 |
| Backend algorithms (pure domain) | 27 | 4,067 |
| Backend application source | 2 | 116 |
| Backend business services | 54 | 8,002 |
| Backend core (config, security, errors) | 13 | 910 |
| Backend database models / session | 9 | 845 |
| Backend integration tests / fixtures | 19 | 4,817 |
| Backend migration config | 3 | 113 |
| Backend migrations | 5 | 1,919 |
| Backend repositories | 2 | 291 |
| Backend scripts | 6 | 850 |
| Backend synthetic seed | 11 | 1,479 |
| Backend tool configuration | 1 | 38 |
| Backend unit tests | 22 | 4,702 |
| CI/CD configuration | 1 | 224 |
| Database configuration | 2 | 28 |
| Dependency manifests and lockfiles | 4 | 5,582 |
| Deployment configuration | 3 | 141 |
| Documentation | 18 | 6,069 |
| Frontend API client and types | 13 | 2,169 |
| Frontend Playwright E2E tests | 6 | 480 |
| Frontend application code | 16 | 774 |
| Frontend components | 22 | 1,957 |
| Frontend features/pages | 64 | 14,785 |
| Frontend tool configuration | 9 | 154 |
| Frontend unit/component tests | 27 | 5,373 |
| Generated artifacts | 1 | 10,728 |
| Repository configuration | 3 | 100 |
| Submission scripts | 1 | 49 |
| **Total tracked** | **405** | **81,077** |


<details><summary>Backend API (25)</summary>

- `backend/app/api/__init__.py` (0)
- `backend/app/api/deps.py` (176)
- `backend/app/api/health.py` (26)
- `backend/app/api/pagination.py` (37)
- `backend/app/api/rate_limit.py` (104)
- `backend/app/api/v1/__init__.py` (43)
- `backend/app/api/v1/admin_users.py` (247)
- `backend/app/api/v1/anomalies.py` (60)
- `backend/app/api/v1/assistant.py` (71)
- `backend/app/api/v1/audit.py` (84)
- `backend/app/api/v1/auth.py` (290)
- `backend/app/api/v1/consumption.py` (55)
- `backend/app/api/v1/dashboard.py` (54)
- `backend/app/api/v1/demo.py` (58)
- `backend/app/api/v1/expiry.py` (94)
- `backend/app/api/v1/facilities.py` (216)
- `backend/app/api/v1/forecasts.py` (198)
- `backend/app/api/v1/inventory.py` (261)
- `backend/app/api/v1/medicines.py` (72)
- `backend/app/api/v1/meta.py` (34)
- `backend/app/api/v1/network.py` (64)
- `backend/app/api/v1/procurement.py` (298)
- `backend/app/api/v1/redistribution.py` (100)
- `backend/app/api/v1/simulations.py` (125)
- `backend/app/api/v1/transfers.py` (244)

</details>

<details><summary>Backend API schemas (contract) (16)</summary>

- `backend/app/schemas/__init__.py` (0)
- `backend/app/schemas/admin_users.py` (64)
- `backend/app/schemas/assistant.py` (74)
- `backend/app/schemas/auth.py` (71)
- `backend/app/schemas/common.py` (44)
- `backend/app/schemas/consumption.py` (41)
- `backend/app/schemas/dashboard.py` (91)
- `backend/app/schemas/forecast.py` (119)
- `backend/app/schemas/insights.py` (80)
- `backend/app/schemas/inventory.py` (104)
- `backend/app/schemas/network.py` (56)
- `backend/app/schemas/procurement.py` (53)
- `backend/app/schemas/redistribution.py` (132)
- `backend/app/schemas/refs.py` (66)
- `backend/app/schemas/simulations.py` (149)
- `backend/app/schemas/workflow.py` (160)

</details>

<details><summary>Backend algorithms (pure domain) (27)</summary>

- `backend/app/algorithms/__init__.py` (0)
- `backend/app/algorithms/anomaly.py` (128)
- `backend/app/algorithms/backtest.py` (101)
- `backend/app/algorithms/demand.py` (147)
- `backend/app/algorithms/enums.py` (269)
- `backend/app/algorithms/equity.py` (74)
- `backend/app/algorithms/expiry.py` (229)
- `backend/app/algorithms/forecasting.py` (204)
- `backend/app/algorithms/inventory.py` (146)
- `backend/app/algorithms/procurement.py` (225)
- `backend/app/algorithms/projection.py` (146)
- `backend/app/algorithms/redistribution.py` (50)
- `backend/app/algorithms/redistribution_allocation.py` (84)
- `backend/app/algorithms/redistribution_candidate.py` (248)
- `backend/app/algorithms/redistribution_donor_safety.py` (94)
- `backend/app/algorithms/redistribution_options.py` (148)
- `backend/app/algorithms/redistribution_recipient.py` (121)
- `backend/app/algorithms/redistribution_types.py` (145)
- `backend/app/algorithms/redistribution_units.py` (18)
- `backend/app/algorithms/scenario.py` (100)
- `backend/app/algorithms/scenario_evaluation.py` (229)
- `backend/app/algorithms/scenario_events.py` (105)
- `backend/app/algorithms/scenario_serialization.py` (109)
- `backend/app/algorithms/scenario_snapshot.py` (68)
- `backend/app/algorithms/scenario_transformations.py` (144)
- `backend/app/algorithms/strategy.py` (358)
- `backend/app/algorithms/types.py` (377)

</details>

<details><summary>Backend application source (2)</summary>

- `backend/app/__init__.py` (3)
- `backend/app/main.py` (113)

</details>

<details><summary>Backend business services (54)</summary>

- `backend/app/services/__init__.py` (0)
- `backend/app/services/admin_users.py` (781)
- `backend/app/services/assistant/__init__.py` (0)
- `backend/app/services/assistant/fallback.py` (323)
- `backend/app/services/assistant/llm.py` (169)
- `backend/app/services/assistant/service.py` (284)
- `backend/app/services/assistant/tool_support.py` (180)
- `backend/app/services/assistant/tools/__init__.py` (49)
- `backend/app/services/assistant/tools/expiry.py` (110)
- `backend/app/services/assistant/tools/explain.py` (120)
- `backend/app/services/assistant/tools/forecasting.py` (40)
- `backend/app/services/assistant/tools/inventory.py` (126)
- `backend/app/services/assistant/tools/network.py` (86)
- `backend/app/services/assistant/tools/procurement.py` (78)
- `backend/app/services/assistant/tools/redistribution.py` (161)
- `backend/app/services/assistant/tools/registry.py` (295)
- `backend/app/services/assistant/tools/scenarios.py` (123)
- `backend/app/services/assistant/types.py` (107)
- `backend/app/services/audit.py` (99)
- `backend/app/services/auth.py` (229)
- `backend/app/services/batch_status.py` (78)
- `backend/app/services/consumption.py` (86)
- `backend/app/services/dashboard.py` (198)
- `backend/app/services/expiry.py` (108)
- `backend/app/services/forecasting.py` (103)
- `backend/app/services/insights.py` (332)
- `backend/app/services/locking.py` (69)
- `backend/app/services/network.py` (168)
- `backend/app/services/procurement.py` (192)
- `backend/app/services/procurement_workflow/__init__.py` (29)
- `backend/app/services/procurement_workflow/common.py` (74)
- `backend/app/services/procurement_workflow/create.py` (176)
- `backend/app/services/procurement_workflow/decisions.py` (132)
- `backend/app/services/procurement_workflow/fulfilment.py` (201)
- `backend/app/services/procurement_workflow/queries.py` (124)
- `backend/app/services/proposal_codes.py` (19)
- `backend/app/services/redistribution.py` (388)
- `backend/app/services/redistribution_mappers.py` (98)
- `backend/app/services/refs.py` (44)
- `backend/app/services/simulations/__init__.py` (39)
- `backend/app/services/simulations/comparison.py` (181)
- `backend/app/services/simulations/conversion.py` (98)
- `backend/app/services/simulations/presentation.py` (65)
- `backend/app/services/simulations/proposals.py` (90)
- `backend/app/services/simulations/queries.py` (93)
- `backend/app/services/simulations/runs.py` (130)
- `backend/app/services/simulations/snapshot.py` (104)
- `backend/app/services/stockout.py` (174)
- `backend/app/services/transfers/__init__.py` (33)
- `backend/app/services/transfers/constants.py` (2)
- `backend/app/services/transfers/presentation.py` (145)
- `backend/app/services/transfers/proposals.py` (123)
- `backend/app/services/transfers/transitions.py` (475)
- `backend/app/services/transfers/validation.py` (271)

</details>

<details><summary>Backend core (config, security, errors) (13)</summary>

- `backend/app/core/__init__.py` (0)
- `backend/app/core/actors.py` (45)
- `backend/app/core/clock.py` (69)
- `backend/app/core/config.py` (161)
- `backend/app/core/csrf.py` (32)
- `backend/app/core/demo.py` (33)
- `backend/app/core/errors.py` (141)
- `backend/app/core/features.py` (32)
- `backend/app/core/middleware.py` (112)
- `backend/app/core/passwords.py` (41)
- `backend/app/core/permissions.py` (134)
- `backend/app/core/policy.py` (33)
- `backend/app/core/sessions.py` (77)

</details>

<details><summary>Backend database models / session (9)</summary>

- `backend/app/db/__init__.py` (0)
- `backend/app/db/base.py` (18)
- `backend/app/db/session.py` (68)
- `backend/app/models/__init__.py` (64)
- `backend/app/models/_common.py` (32)
- `backend/app/models/identity.py` (160)
- `backend/app/models/inventory.py` (129)
- `backend/app/models/reference.py` (138)
- `backend/app/models/workflow.py` (236)

</details>

<details><summary>Backend integration tests / fixtures (19)</summary>

- `backend/tests/__init__.py` (0)
- `backend/tests/conftest.py` (30)
- `backend/tests/integration/__init__.py` (0)
- `backend/tests/integration/conftest.py` (180)
- `backend/tests/integration/test_api_insights.py` (128)
- `backend/tests/integration/test_api_m6.py` (582)
- `backend/tests/integration/test_api_m7.py` (799)
- `backend/tests/integration/test_api_network.py` (89)
- `backend/tests/integration/test_api_optimise.py` (167)
- `backend/tests/integration/test_api_read.py` (319)
- `backend/tests/integration/test_api_simulations.py` (351)
- `backend/tests/integration/test_assistant.py` (457)
- `backend/tests/integration/test_auth.py` (621)
- `backend/tests/integration/test_consumption_trend.py` (156)
- `backend/tests/integration/test_dashboard_window.py` (194)
- `backend/tests/integration/test_database_baseline.py` (70)
- `backend/tests/integration/test_seed_scenarios.py` (358)
- `backend/tests/integration/test_workflow_concurrency.py` (147)
- `backend/tests/integration/workflow_support.py` (169)

</details>

<details><summary>Backend migration config (3)</summary>

- `backend/alembic.ini` (42)
- `backend/alembic/env.py` (46)
- `backend/alembic/script.py.mako` (25)

</details>

<details><summary>Backend migrations (5)</summary>

- `backend/alembic/versions/0001_baseline.py` (21)
- `backend/alembic/versions/0002_domain_schema.py` (838)
- `backend/alembic/versions/0003_remove_auth.py` (151)
- `backend/alembic/versions/0004_identity_sessions.py` (545)
- `backend/alembic/versions/0005_access_control_hardening.py` (364)

</details>

<details><summary>Backend repositories (2)</summary>

- `backend/app/repositories/__init__.py` (0)
- `backend/app/repositories/analytics_inputs.py` (291)

</details>

<details><summary>Backend scripts (6)</summary>

- `backend/scripts/__init__.py` (1)
- `backend/scripts/benchmark_analytics.py` (522)
- `backend/scripts/bootstrap_admin.py` (109)
- `backend/scripts/export_openapi.py` (42)
- `backend/scripts/provision_e2e_admin.py` (111)
- `backend/scripts/seed_demo_data.py` (65)

</details>

<details><summary>Backend synthetic seed (11)</summary>

- `backend/app/seed/__init__.py` (1)
- `backend/app/seed/builder.py` (46)
- `backend/app/seed/catalog.py` (230)
- `backend/app/seed/consumption.py` (92)
- `backend/app/seed/history.py` (326)
- `backend/app/seed/inventory.py` (161)
- `backend/app/seed/loader.py` (168)
- `backend/app/seed/pairs.py` (48)
- `backend/app/seed/plan.py` (68)
- `backend/app/seed/reference.py` (86)
- `backend/app/seed/scenarios.py` (253)

</details>

<details><summary>Backend tool configuration (1)</summary>

- `backend/pyproject.toml` (38)

</details>

<details><summary>Backend unit tests (22)</summary>

- `backend/tests/unit/__init__.py` (0)
- `backend/tests/unit/test_algorithm_types.py` (102)
- `backend/tests/unit/test_anomaly_backtest_equity.py` (211)
- `backend/tests/unit/test_api_foundation.py` (397)
- `backend/tests/unit/test_assistant_fallback.py` (262)
- `backend/tests/unit/test_config_modes.py` (109)
- `backend/tests/unit/test_contract_enums.py` (53)
- `backend/tests/unit/test_core_config.py` (84)
- `backend/tests/unit/test_db_session.py` (53)
- `backend/tests/unit/test_demand.py` (242)
- `backend/tests/unit/test_expiry.py` (388)
- `backend/tests/unit/test_forecasting.py` (577)
- `backend/tests/unit/test_inventory.py` (280)
- `backend/tests/unit/test_passwords.py` (25)
- `backend/tests/unit/test_procurement.py` (293)
- `backend/tests/unit/test_projection.py` (308)
- `backend/tests/unit/test_redistribution.py` (551)
- `backend/tests/unit/test_scenario.py` (210)
- `backend/tests/unit/test_security_policy.py` (160)
- `backend/tests/unit/test_seed_builder.py` (143)
- `backend/tests/unit/test_seed_cli.py` (63)
- `backend/tests/unit/test_strategy.py` (191)

</details>

<details><summary>CI/CD configuration (1)</summary>

- `.github/workflows/ci.yml` (224)

</details>

<details><summary>Database configuration (2)</summary>

- `docker-compose.yml` (25)
- `docker/postgres/init/01-create-test-database.sql` (3)

</details>

<details><summary>Dependency manifests and lockfiles (4)</summary>

- `backend/requirements-dev.txt` (6)
- `backend/requirements.txt` (10)
- `frontend/package-lock.json` (5507)
- `frontend/package.json` (59)

</details>

<details><summary>Deployment configuration (3)</summary>

- `frontend/vercel.json` (30)
- `render-production.yaml` (47)
- `render.yaml` (64)

</details>

<details><summary>Documentation (18)</summary>

- `CLAUDE.md` (56)
- `README.md` (250)
- `docs/ACCESSIBILITY_AUDIT.md` (52)
- `docs/API_CONTRACT.md` (528)
- `docs/ARCHITECTURE.md` (156)
- `docs/ASSETS.md` (32)
- `docs/ASSUMPTIONS_AND_LIMITATIONS.md` (36)
- `docs/DECISIONS.md` (114)
- `docs/DOMAIN_RULES.md` (305)
- `docs/IMPLEMENTATION_PLAN.md` (1426)
- `docs/PERFORMANCE_BASELINE.md` (234)
- `docs/PRODUCTION_READINESS_PHASE0.md` (112)
- `docs/PRODUCTION_SECURITY_IMPLEMENTATION_PLAN.md` (1963)
- `docs/PROJECT_STATE.md` (263)
- `docs/SECURITY_THREAT_MODEL.md` (63)
- `docs/SEED_DATA_SPEC.md` (102)
- `docs/TEST_MATRIX.md` (152)
- `docs/TEST_PLAN.md` (225)

</details>

<details><summary>Frontend API client and types (13)</summary>

- `frontend/src/lib/api/adminUsers.ts` (105)
- `frontend/src/lib/api/analytics.ts` (135)
- `frontend/src/lib/api/assistant.ts` (25)
- `frontend/src/lib/api/auth.ts` (52)
- `frontend/src/lib/api/client.ts` (116)
- `frontend/src/lib/api/decisions.ts` (82)
- `frontend/src/lib/api/insights.ts` (86)
- `frontend/src/lib/api/inventory.ts` (130)
- `frontend/src/lib/api/response-validation.ts` (127)
- `frontend/src/lib/api/simulations.ts` (86)
- `frontend/src/lib/api/system.ts` (26)
- `frontend/src/lib/api/workflow.ts` (193)
- `frontend/src/types/api.ts` (1006)

</details>

<details><summary>Frontend Playwright E2E tests (6)</summary>

- `frontend/e2e/accessibility.spec.ts` (71)
- `frontend/e2e/auth.spec.ts` (77)
- `frontend/e2e/global-setup.ts` (33)
- `frontend/e2e/golden-flow.spec.ts` (178)
- `frontend/e2e/helpers.ts` (23)
- `frontend/e2e/layout.spec.ts` (98)

</details>

<details><summary>Frontend application code (16)</summary>

- `frontend/src/app/AuthContext.ts` (14)
- `frontend/src/app/AuthProvider.tsx` (98)
- `frontend/src/app/LiveAuthGate.tsx` (41)
- `frontend/src/app/NotFoundPage.tsx` (13)
- `frontend/src/app/RouteErrorPage.tsx` (45)
- `frontend/src/app/queryClient.ts` (18)
- `frontend/src/app/routePermissions.ts` (25)
- `frontend/src/app/router.tsx` (160)
- `frontend/src/app/useAuth.ts` (9)
- `frontend/src/lib/format.ts` (31)
- `frontend/src/lib/transitions.ts` (27)
- `frontend/src/lib/url-params.ts` (50)
- `frontend/src/lib/useUpdateParams.ts` (19)
- `frontend/src/lib/workflow.ts` (29)
- `frontend/src/main.tsx` (25)
- `frontend/src/styles/index.css` (170)

</details>

<details><summary>Frontend components (22)</summary>

- `frontend/src/components/charts/ChartPanel.tsx` (68)
- `frontend/src/components/charts/chartUtils.ts` (19)
- `frontend/src/components/common/ActionPanel.tsx` (109)
- `frontend/src/components/common/Callout.tsx` (80)
- `frontend/src/components/common/ConfirmDialog.tsx` (271)
- `frontend/src/components/common/DataTable.tsx` (43)
- `frontend/src/components/common/FacilityMedicineFilters.tsx` (51)
- `frontend/src/components/common/PageHeader.tsx` (23)
- `frontend/src/components/common/Pagination.tsx` (46)
- `frontend/src/components/common/QueryState.tsx` (62)
- `frontend/src/components/common/RiskBadge.tsx` (61)
- `frontend/src/components/common/Skeleton.tsx` (43)
- `frontend/src/components/common/SlideOverDrawer.tsx` (117)
- `frontend/src/components/common/StatusBadge.tsx` (36)
- `frontend/src/components/common/StockHealthBar.tsx` (67)
- `frontend/src/components/common/WidgetPanel.tsx` (84)
- `frontend/src/components/common/labels.ts` (24)
- `frontend/src/components/common/reasonCodes.ts` (49)
- `frontend/src/components/common/workflowUi.tsx` (131)
- `frontend/src/components/layout/AppShell.tsx` (416)
- `frontend/src/components/layout/ResetDemoControl.tsx` (60)
- `frontend/src/components/layout/navItems.ts` (97)

</details>

<details><summary>Frontend features/pages (64)</summary>

- `frontend/src/features/activity/ActivityPage.tsx` (278)
- `frontend/src/features/admin/AdminUsersPage.tsx` (788)
- `frontend/src/features/anomalies/AnomaliesPage.tsx` (188)
- `frontend/src/features/assistant/CopilotPage.tsx` (256)
- `frontend/src/features/assistant/components/Conversation.tsx` (258)
- `frontend/src/features/auth/AccountPage.tsx` (200)
- `frontend/src/features/auth/AuthLayout.tsx` (444)
- `frontend/src/features/auth/AuthPages.tsx` (325)
- `frontend/src/features/backtest/BacktestPage.tsx` (217)
- `frontend/src/features/digital-twin/DigitalTwinPage.tsx` (381)
- `frontend/src/features/digital-twin/FacilityPanel.tsx` (194)
- `frontend/src/features/digital-twin/NetworkMap2D.tsx` (170)
- `frontend/src/features/digital-twin/api.ts` (17)
- `frontend/src/features/digital-twin/layout.ts` (358)
- `frontend/src/features/digital-twin/scene/TwinScene.tsx` (392)
- `frontend/src/features/digital-twin/scene/assets.tsx` (109)
- `frontend/src/features/digital-twin/scene/buildings.tsx` (392)
- `frontend/src/features/digital-twin/scene/context.ts` (61)
- `frontend/src/features/digital-twin/scene/geometry.ts` (142)
- `frontend/src/features/digital-twin/scene/landscapePlan.ts` (132)
- `frontend/src/features/digital-twin/scene/nature.tsx` (267)
- `frontend/src/features/digital-twin/scene/roads.tsx` (277)
- `frontend/src/features/digital-twin/scene/scale.ts` (48)
- `frontend/src/features/digital-twin/scene/site.tsx` (217)
- `frontend/src/features/digital-twin/scene/textures.ts` (327)
- `frontend/src/features/digital-twin/types.ts` (50)
- `frontend/src/features/digital-twin/webgl.ts` (9)
- `frontend/src/features/equity/EquityPage.tsx` (263)
- `frontend/src/features/expiry/ExpiryPage.tsx` (326)
- `frontend/src/features/facilities/FacilitiesPage.tsx` (276)
- `frontend/src/features/facilities/FacilityDetailPage.tsx` (260)
- `frontend/src/features/forecasts/ForecastCharts.tsx` (288)
- `frontend/src/features/forecasts/ForecastsTable.tsx` (119)
- `frontend/src/features/forecasts/StockoutDetailPage.tsx` (241)
- `frontend/src/features/forecasts/StockoutForecastsPage.tsx` (205)
- `frontend/src/features/forecasts/StockoutTable.tsx` (78)
- `frontend/src/features/inventory/BatchDetailPage.tsx` (323)
- `frontend/src/features/inventory/InventoryPage.tsx` (432)
- `frontend/src/features/inventory/expiry.ts` (15)
- `frontend/src/features/overview/ConsumptionTrendWidget.tsx` (211)
- `frontend/src/features/overview/HealthActivityWidgets.tsx` (155)
- `frontend/src/features/overview/KpiGrid.tsx` (184)
- `frontend/src/features/overview/OverviewCharts.tsx` (178)
- `frontend/src/features/overview/OverviewFilters.tsx` (128)
- `frontend/src/features/overview/OverviewPage.tsx` (111)
- `frontend/src/features/overview/PanelTable.tsx` (57)
- `frontend/src/features/overview/PendingApprovalsWidget.tsx` (121)
- `frontend/src/features/overview/RiskWidgets.tsx` (263)
- `frontend/src/features/overview/filters.ts` (105)
- `frontend/src/features/procurement/ProcurementPage.tsx` (562)
- `frontend/src/features/procurement/ProposalDetailPage.tsx` (250)
- `frontend/src/features/procurement/ProposalsPage.tsx` (184)
- `frontend/src/features/redistribution/RecipientOptionsPage.tsx` (129)
- `frontend/src/features/redistribution/RedistributionPage.tsx` (510)
- `frontend/src/features/redistribution/StrategyComparison.tsx` (193)
- `frontend/src/features/simulations/CrisisLabPage.tsx` (294)
- `frontend/src/features/simulations/EventEditor.tsx` (333)
- `frontend/src/features/simulations/RiskShiftChart.tsx` (111)
- `frontend/src/features/simulations/ScenarioDetailPage.tsx` (527)
- `frontend/src/features/simulations/events.ts` (122)
- `frontend/src/features/system-status/SystemStatusPage.tsx` (176)
- `frontend/src/features/transfers/ApprovalsTabs.tsx` (31)
- `frontend/src/features/transfers/TransferDetailPage.tsx` (352)
- `frontend/src/features/transfers/TransfersPage.tsx` (175)

</details>

<details><summary>Frontend tool configuration (9)</summary>

- `frontend/.prettierignore` (7)
- `frontend/.prettierrc.json` (6)
- `frontend/eslint.config.js` (27)
- `frontend/index.html` (16)
- `frontend/playwright.config.ts` (26)
- `frontend/tsconfig.app.json` (23)
- `frontend/tsconfig.json` (4)
- `frontend/tsconfig.node.json` (19)
- `frontend/vite.config.ts` (26)

</details>

<details><summary>Frontend unit/component tests (27)</summary>

- `frontend/src/app/AuthProvider.test.tsx` (71)
- `frontend/src/app/LiveAuthGate.test.tsx` (108)
- `frontend/src/app/RouteErrorPage.test.tsx` (39)
- `frontend/src/components/common/ConfirmDialog.test.tsx` (28)
- `frontend/src/components/layout/AppShell.test.tsx` (307)
- `frontend/src/features/admin/AdminUsersPage.test.tsx` (185)
- `frontend/src/features/assistant/copilot.test.tsx` (153)
- `frontend/src/features/auth/AccountPage.test.tsx` (101)
- `frontend/src/features/auth/AuthPages.test.tsx` (241)
- `frontend/src/features/digital-twin/DigitalTwinPage.test.tsx` (162)
- `frontend/src/features/digital-twin/layout.test.ts` (196)
- `frontend/src/features/facilities/facilities.test.tsx` (214)
- `frontend/src/features/insights/insights.test.tsx` (419)
- `frontend/src/features/inventory/inventory.test.tsx` (264)
- `frontend/src/features/overview/analytics.test.tsx` (690)
- `frontend/src/features/procurement/proposals.test.tsx` (364)
- `frontend/src/features/redistribution/decisions.test.tsx` (390)
- `frontend/src/features/simulations/events.test.ts` (63)
- `frontend/src/features/simulations/simulations.test.tsx` (342)
- `frontend/src/features/system-status/SystemStatusPage.test.tsx` (85)
- `frontend/src/features/transfers/approvals.test.tsx` (49)
- `frontend/src/features/transfers/workflow.test.tsx` (553)
- `frontend/src/lib/api/client.test.ts` (120)
- `frontend/src/lib/url-params.test.ts` (60)
- `frontend/src/test/render.tsx` (51)
- `frontend/src/test/setup.ts` (10)
- `frontend/src/types/api.contract.test.ts` (108)

</details>

<details><summary>Generated artifacts (1)</summary>

- `frontend/src/generated/openapi.json` (10728)

</details>

<details><summary>Repository configuration (3)</summary>

- `.env.example` (41)
- `.gitattributes` (7)
- `.gitignore` (52)

</details>

<details><summary>Submission scripts (1)</summary>

- `scripts/verify_submission.sh` (49)

</details>

## 4. Important module responsibilities

| Module | Responsibility | Key dependencies | Notes from review |
|---|---|---|---|
| `backend/app/main.py` | App factory: settings, database, clock, policy, rate limiters, middleware order, routers | `core/*`, `api/*` | Clear composition root. Before this pass, the assistant limiter was created lazily elsewhere. |
| `backend/app/api/deps.py` | Session lookup, idle/absolute expiry, account status, permissions, facility scope | `core/sessions`, `models/identity` | Session validity, account status and permissions are re-evaluated on every request. |
| `backend/app/api/rate_limit.py` | In-memory sliding-window limiter and mutation middleware | stdlib | Process-local; client identity was the raw socket peer (see audit S2/S3). |
| `backend/app/core/csrf.py` | Origin allowlist and session-bound CSRF token check | `core/sessions` | Token hash was compared with `!=`. |
| `backend/app/core/middleware.py` | Body-size limit and baseline security headers | Starlette ASGI | API responses had no `Cache-Control` before this pass. |
| `backend/app/algorithms/projection.py` | Single FEFO day-by-day inventory projection engine (P4) | `inventory`, `types` | Highest-risk pure algorithm; McCabe complexity 20; extensively unit-tested. |
| `backend/app/algorithms/forecasting.py` | Stockout forecast, risk tier, supplier selection | `demand`, `projection` | McCabe complexity 16. |
| `backend/app/algorithms/redistribution_candidate.py` | Donor feasibility, eligible batches, allocation, donor safety, candidate ranking | `redistribution_*`, `inventory` | McCabe complexity 27 in one function before this pass. |
| `backend/app/algorithms/strategy.py` | ST1–ST3 plan comparison | `redistribution`, `procurement` | Nested closures, one `type: ignore` and one `assert` before this pass. |
| `backend/app/services/transfers/validation.py` | Live T2 revalidation of transfer items | algorithms, models, repositories | McCabe complexity 25; batch-eligibility rules duplicated in `transitions.py`. |
| `backend/app/services/transfers/transitions.py` | Approve, reject, cancel, dispatch and receive transactions with locks and audit records | `locking`, `audit`, `validation` | Dispatch did not compare reservation quantity with item quantity. |
| `backend/app/services/admin_users.py` | Scoped account lifecycle (activate, reject, role, status, memberships, password reset) | identity models, `sessions`, `audit` | Used `datetime.now` instead of the injected clock; repeated membership-revocation code; organization administrators could manage peer administrators. |
| `backend/app/services/assistant/` | Read-only tool registry, provider loop, deterministic fallback, evidence | services, schemas | Allowlist, strict schemas, facility-scope filter and fail-safe errors are present. |
| `frontend/src/lib/api/client.ts` | Fetch wrapper, CSRF header, error mapping, response contract validation | `response-validation` | Validation used Ajv runtime compilation (`new Function`), which blocks an enforced CSP. |
| `frontend/src/features/admin/AdminUsersPage.tsx` | Account administration UI | `lib/api/adminUsers` | 788 lines and ESLint complexity 70 in one component; one reason field shared by unrelated actions. |
| `frontend/src/components/layout/AppShell.tsx` | Sidebar, header, account menu, logout, demo banner | auth context, nav items | ESLint complexity 36 in one component. |
| `frontend/e2e/accessibility.spec.ts` | axe scan of 22 routes | `@axe-core/playwright` | Failed only on serious or critical findings before this pass. |

## 5. Review depth

### Read in full (line by line)

`backend/app/main.py`, `api/rate_limit.py`, `api/v1/assistant.py`, `core/config.py`,
`core/middleware.py`, `algorithms/strategy.py`, `algorithms/redistribution_candidate.py`,
`services/transfers/validation.py`, `services/transfers/transitions.py`,
`services/admin_users.py`, `services/assistant/tools/registry.py` (dispatcher section),
`frontend/src/features/admin/AdminUsersPage.tsx` and its test,
`frontend/src/components/common/ConfirmDialog.tsx`, `frontend/src/lib/api/response-validation.ts`,
`frontend/e2e/accessibility.spec.ts`, `.github/workflows/ci.yml`, `frontend/vercel.json`,
`render.yaml`, `render-production.yaml`, `frontend/index.html`, `frontend/vite.config.ts`,
`frontend/playwright.config.ts`, `backend/pyproject.toml`, `frontend/package.json`,
`.env.example`, `docs/DOMAIN_RULES.md` §13–15, `docs/API_CONTRACT.md` §3.2a,
`docs/PROJECT_STATE.md`, `docs/ARCHITECTURE.md` §1–5, and the improvement plan supplied with the task.

### Reviewed structurally (outline, targeted sections, static analysis)

Every other first-party file under `backend/app`, `backend/scripts`, `frontend/src` and
`frontend/e2e` was covered by:

- Ruff McCabe, branch, return and statement analysis (`C901`, `PLR0911`, `PLR0912`, `PLR0915` at threshold 10);
- ESLint `complexity` (15) and `max-lines-per-function` (250);
- repository-wide searches for `type: ignore`, `noqa`, `assert`, `Any`, `window.confirm`,
  `request.client`, `datetime.now`, `new Function`/`eval` and external URLs;
- targeted reads of `core/sessions.py`, `core/csrf.py`, `api/deps.py` (session checks),
  `assistant/tool_support.py` (scope check), `TwinScene.tsx` imports and the `AppShell.tsx` outline.

Test modules were reviewed by test name and fixtures, including
`tests/integration/test_auth.py` and `test_assistant.py` in detail.

### Excluded from line-by-line review

| Path | Reason |
|---|---|
| `frontend/src/generated/openapi.json` | Generated by `python -m scripts.export_openapi`; freshness is checked by `--check` in CI and locally. Its JSON-schema keyword set was enumerated to design the eval-free validator. |
| `frontend/package-lock.json` | npm lockfile; managed by npm and checked with `npm audit`. |
| `backend/alembic/versions/*.py` | Migration history; reviewed only for the constraints relevant to findings (reservation and batch checks). No schema change was made in this pass. |
| `docs/PRODUCTION_SECURITY_IMPLEMENTATION_PLAN.md` and historical sections of `docs/IMPLEMENTATION_PLAN.md` | Historical planning records; current-state documents were reviewed instead. |
| `frontend/src/features/digital-twin/scene/*` (except imports) | Illustrative 3D scene code; reviewed only for CSP-relevant resource loading and lazy loading. |

### Needing deeper investigation (carried to the audit report)

- Complexity in `algorithms/projection.py` and `forecasting.py`. These are behaviour-critical, so
  refactor them only with equivalence evidence.
- The hosted proxy topology (Vercel rewrite → Render) and its real `X-Forwarded-For` chain, which
  cannot be observed without a deployment.
- Route-level browser payloads and runtime profiling on hosted infrastructure.

### Paths that could not be inspected

All tracked paths were accessible. Hosted services (Vercel, Render, GitHub Actions run logs) were
not accessed in this pass.
