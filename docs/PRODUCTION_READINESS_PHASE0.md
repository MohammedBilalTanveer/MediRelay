# Production Readiness Phase 0 — Audit Baseline

> **Historical baseline:** This audit describes `main` at `8d600fe` on 2026-12-09, before the
> identity/session implementation and later security hardening. Its findings and proposed work are
> not current configuration or verification status. See [`PROJECT_STATE.md`](./PROJECT_STATE.md),
> [`DECISIONS.md`](./DECISIONS.md) and [`SECURITY_THREAT_MODEL.md`](./SECURITY_THREAT_MODEL.md)
> for the current state and decisions.

**Audit date:** 2026-12-09
**Starting commit:** `8d600fe687550cb3b1afcfa947b003a05fe3aba6`
**Branch:** `main`
**Working tree before audit:** Clean
**Master specification:** `docs/PRODUCTION_SECURITY_IMPLEMENTATION_PLAN.md`
**Database baseline:** PostgreSQL 17 on local port 5433

## Repository and migration baseline

- Latest migration head: `0003_remove_auth`
- Migration 0003 removes the prior `users`/`roles` tables and staticises proposal/audit identity.
- The live application does not currently have authentication routes or identity middleware.
- The current settings support only `APP_ENV` and `APP_MODE=demo|readonly`.
- No `APP_DATA_MODE` setting exists.
- The current Render startup seed command is present in `render.yaml`.
- The runtime currently uses CORS with credentials disabled and only `Content-Type` allowed.
- Password hashing dependencies are not currently present.
- There is no session table or CSRF dependency in the current migration head.

## Baseline quality evidence

Executed 2026-12-09 at starting commit:

| Check | Result |
|---|---|
| Backend unit tests | 342 passed |
| Backend full suite | 502 passed in 674.19 seconds |
| Backend Ruff | Passed |
| Backend Ruff format | Passed; 189 files already formatted |
| Backend Mypy | Passed; 147 source files |
| Frontend unit tests | 166 passed across 20 files |
| Frontend typecheck | Passed |
| Frontend ESLint | Passed |
| Frontend Prettier | Passed |
| Frontend build | Passed; main 1,123.96 kB, TwinScene 1,040.79 kB |

The full suite used the existing isolated PostgreSQL test database and synthetic fixtures.
Playwright baseline evidence from earlier work exists, but the Phase 0 baseline does not
claim a production/security E2E pass.

## Protected-route inventory

All existing routes below `/api/v1` are currently public read/routes or use demo-only guards for
selected mutations. No route currently requires an authenticated account or a role/facility scope.

| API area | Existing access | Required future class |
|---|---|---|
| Health/meta | Public | Public read |
| Facilities, medicines | Public read | Authenticated read with facility scope |
| Inventory and batch status | Public read/partially demo mutation | Authenticated read/mutation |
| Forecast, expiry, anomalies, backtest, equity | Public read | Authenticated read with scope |
| Dashboard and consumption trend | Public read | Authenticated read with scope |
| Redistribution | Public read/optimise | Authenticated read/calculation |
| Procurement recommendations/proposals | Public read/write with demo guard | Authenticated procurement permissions |
| Transfers | Public read/write with demo guard | Authenticated transfer permissions/maker-checker |
| Audit logs | Public read | Authenticated audit read |
| Demo reset | Demo guard | Demo-admin only in synthetic demo data |
| Simulations | Public read/write with demo guard | Authenticated scenario permissions |
| Assistant | Public read/chat | Authenticated read, tool output scoped by permissions |

## Demo/live mode audit

The current configuration is unsafe for real live production:

- `APP_MODE` cannot express `live`.
- `APP_DATA_MODE` does not exist.
- `render.yaml` seeds on every start in production runtime using `--allow-production`.
- `seed_demo_data` can seed whenever `APP_MODE=demo`.
- Demo reset is API-exposed but guarded only by demo mode.
- Actor labels are static strings; transfer/procurement/audit records do not reference live users.
- Public routes do not evaluate organization/facility scope.

## Migration strategy

The next migration must be forward-only after `0003_remove_auth`. Add:

- organizations, users, memberships and role/permission assignments;
- opaque server-side sessions with a keyed/hashed session identifier;
- authenticated actor foreign keys for new live workflow/audit records;
- indexes for normalized email, membership, assignment, sessions and audit lookup;
- constraints that preserve legacy synthetic records while requiring authenticated actors for new live records.

Do not modify or downgrade migration 0003. Existing seed records remain synthetic and may use
historical/static provenance; no real person is invented for them.

## Phase 0 exit gates

Complete:

- Current branch/head, worktree and migration head recorded.
- Backend, frontend and build baselines captured.
- All API route modules inventoried.
- Demo/live startup and seeding risks identified.
- Static actor and no-login implementation identified.
- Missing Argon2, session, CSRF, RBAC and identity dependencies identified.

Not yet implemented:

- Permission matrix tests.
- `APP_DATA_MODE=synthetic|live`.
- Live-production startup validation.
- Identity/session migration.
- Protected route dependencies.
- Frontend auth and account-management UI.
