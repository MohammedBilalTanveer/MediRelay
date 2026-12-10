# MediRelay Sentinel — Verified Architecture (2026-12-10)

Modular monolith: one React app, one FastAPI app, one PostgreSQL database. No microservices,
queues, Redis, vector DBs or agent frameworks.

```text
Browser ── React 19 + TS + Vite ── TanStack Query ── /api (Vite dev proxy) ──▶ FastAPI ──▶ PostgreSQL 17
                                                                                   └─▶ optional LLM adapter (server-side key, M10)
```

## 1. Backend (`backend/`)

```text
backend/
├── pyproject.toml            # tool config only (ruff, mypy, pytest)
├── requirements.txt          # pinned runtime deps
├── requirements-dev.txt      # -r requirements.txt + pinned test/lint deps
├── alembic.ini, alembic/     # migrations (lead-owned)
├── app/
│   ├── main.py               # app factory: middleware, error handlers, routers
│   ├── core/                 # config, clock, demo-mode guard, errors, feature registry,
│   │                         # middleware and policy
│   ├── db/                   # base.py (DeclarativeBase), session.py (engine, get_db)
│   ├── models/               # SQLAlchemy 2.x ORM models
│   ├── schemas/              # Pydantic v2 API schemas = the contract in code
│   ├── repositories/         # query functions; no business rules
│   ├── algorithms/           # pure domain calculations, no DB/IO/clock
│   │   ├── demand.py, projection.py, forecasting.py, expiry.py
│   │   ├── redistribution.py facade + redistribution_* domain-stage modules
│   │   ├── strategy.py facade + strategy_types.py (results), strategy_inbound.py (hypothetical inbound)
│   │   ├── procurement.py
│   │   └── scenario.py facade + scenario_* event/snapshot/serialization/evaluation modules
│   ├── services/             # read orchestration, simulated workflows, audit and locking
│   │   ├── dashboard.py      # dashboard aggregation coordinator
│   │   ├── proposal_codes.py # shared number-generation primitive; distinct workflow locks
│   │   ├── redistribution_mappers.py # shared algorithm input adapters
│   │   ├── transfers/        # compatibility facade + validation/proposal/transition/presentation
│   │   ├── procurement_workflow/ # create, decisions, fulfilment and read/presentation modules
│   │   ├── simulations/      # snapshot, conversion, run, query, comparison and proposal modules
│   │   ├── admin_users/      # scope, assignments, queries and lifecycle behind a facade (D-080)
│   │   └── assistant/        # read-only registry, tool modules, types and evidence support
│   └── api/                  # health, dependencies, pagination, middleware and v1 routers
│       ├── client_identity.py # proxy-aware client address for limits and session metadata (D-076)
│       ├── deps.py           # session, CSRF, permission and scope dependencies; SignedInAccess (D-080)
│       ├── rate_limit.py     # RateLimiter protocol + in-process sliding-window limiter
│       └── v1/admin_users.py # protected account lifecycle API
├── app/seed/                 # deterministic catalogue/scenarios, pure builder, transactional loader
├── scripts/seed_demo_data.py # synthetic/demo-only CLI; --if-empty is safe on startup
├── scripts/bootstrap_admin.py # one-time first-admin CLI; requires ALLOW_ADMIN_BOOTSTRAP=true
└── tests/
    ├── unit/                 # pure algorithm tests — no DB
    ├── integration/          # API + DB tests against real PostgreSQL (medirelay_test)
    └── conftest.py
```

### Dependency direction

```text
api/v1 ──▶ services ──▶ algorithms (pure)
   │           ├──────▶ repositories ──▶ models ──▶ db
   └──▶ schemas, core            └──▶ core (clock, policy, errors)
```
- `algorithms/` contains pure calculations and receives dates/policy as inputs.
- Services orchestrate database-backed inputs and those calculations. Read routers also contain simple query composition; business calculations remain in the algorithm/service layer.
- Dashboard request handling stays in `api/v1/dashboard.py`; response aggregation is coordinated by `services/dashboard.py`. Procurement remains a focused service adapter rather than being split into one-function modules.
- Simulated workflow services perform validated transactions and write audit rows with consequential mutations. The seed loader is the separate bootstrap write path.
- Transfer operations are grouped under `services/transfers/`: `proposals.py` (creation), `validation.py` (live revalidation), `review.py` (approve, reject, cancel), `fulfilment.py` (simulated dispatch and receipt), `common.py` (proposal locking, the T1 status guard and ledger helpers) and `presentation.py`; `__init__.py` keeps the public entry points (D-083). Locking order is the proposal row first, then donor batches ordered by id.
- The assistant tool registry retains the explicit read-only allowlist; tool implementations live under `services/assistant/tools/` and use shared types/evidence support. The assistant never imports repositories or sessions.
- `algorithms/redistribution.py` remains the pure orchestration and calculation module, sharing domain-specific input/result types from `algorithms/redistribution_types.py` and the existing FEFO projection engine.
- `algorithms/redistribution.py` and `algorithms/scenario.py` are compatibility facades; domain stages live in focused sibling modules and keep pure algorithm dependencies database-free.
- `services/procurement_workflow/` separates proposal creation, state decisions, fulfilment and read/presentation while preserving public exports in `__init__.py`.
- `services/simulations/` separates live snapshot loading, event conversion, run persistence, reads/comparison and scenario-to-live proposal creation.
- `app/seed/builder.py` orchestrates the pure seed plan; reference, pair, inventory, consumption and history phases live in focused `app/seed/*` modules.
- `services/proposal_codes.py` contains only the shared proposal-code primitive; transfer and procurement keep separate advisory-lock identifiers and transaction boundaries.

### Cross-cutting
- **Clock:** `core/clock.py` exposes `Clock.today()`; production = UTC date, demo/test = `APP_BUSINESS_DATE`. Injected via FastAPI dependency.
- **Policy:** frozen dataclass `algorithms/types.Policy` with `DOMAIN_RULES.md` §19 defaults; `core/policy.py` provides `DEFAULT_POLICY`, the dependency and the serialiser used for every analytics `meta.policy` (D-031).
- **Feature registry:** `core/features.py` lists implemented algorithm versions and scenario types; `/meta` reports only these (D-032).
- **Errors:** domain exceptions (`NotFound`, `Forbidden`, `InvalidStateTransition`, `RevalidationFailed`, …) mapped to the contract error shape in one handler. Unexpected errors → generic 500, details logged server-side only.
- **Data-mode access (D-068, D-070, D-071):** all operational APIs in synthetic and live data modes require an active server-side session and enforce account status, one active role, permission and facility/organization scope. The frontend gates routes and filters navigation but is not an authorization boundary. Health, minimal metadata, signup and login are public; other auth endpoints require a session. Unsafe operational requests require CSRF validation. Signup remains pending until an authorized administrator acts through the protected Admin Users API/UI. Account lifecycle actions require reasons and create audit records. Simulated state changes still require `APP_MODE=demo` and use simulated attribution (`Demo Operator — simulated`, `Seed history — simulated`, `System`). CORS allowlist, body-size limit, security headers and rate limits remain in force. Organization administrators manage only operational accounts in their organization; administrative-role holders are system-administrator managed (D-075). D-044 is retained in the decision log as historical context only.
- **Transport and browser hardening (D-076 to D-078):** every client-address read goes through `app/api/client_identity.py`, which trusts `X-Forwarded-For` only for `TRUSTED_PROXY_HOPS` proxies behind a private or loopback peer. Routes and middleware depend on a `RateLimiter` protocol so a shared store can replace the in-memory limiter. `/api/` responses carry `Cache-Control: no-store` and `default-src 'none'`; CSRF hashes are compared in constant time. The SPA's `vercel.json` CSP is enforced, which is possible because response validation no longer generates code at runtime.
- **Concurrency:** approval/dispatch/cancel use `SELECT … FOR UPDATE` on the transfer row then batch rows ordered by id; `SET LOCAL lock_timeout`. DB check constraints are the last line of defence.

## 2. Frontend (`frontend/`)

```text
frontend/src/
├── app/                # main.tsx, App.tsx, router.tsx (lazy routes), QueryClient provider
├── components/
│   ├── ui/             # shadcn/ui-style primitives (Radix) — lead-owned design system
│   ├── layout/         # AppShell, Sidebar, TopBar, AccountMenu — lead-owned
│   └── common/         # DataTable, StatusBadge, ReasonCodeList, EmptyState, ErrorState, StaleBanner…
├── features/           # overview, facilities, inventory, forecasts, backtest, expiry,
│                       # redistribution, procurement, transfers, simulations, assistant,
│                       # admin, account, anomalies, equity, digital-twin, activity
├── lib/                # API client (eval-free OpenAPI response validation, fetch/error mapping), query keys and formatters
├── types/api/          # TS mirror of backend schemas, one file per contract area — lead-owned
├── styles/             # tokens.css (plan §10.2 tokens), globals
└── test/               # setup, MSW-free fixtures for component tests only
```
- Server state: TanStack Query only. UI state: React state (no Zustand unless needed).
- The backend-generated OpenAPI snapshot in `src/generated/openapi.json` and the trimmed
  `src/generated/response-contract.json` are checked for freshness in CI; the API client validates
  successful JSON responses against the contract before returning data, loading it on first use
  rather than in the startup bundle (D-081).
  Validation uses `lib/api/json-schema.ts`, a schema interpreter for the keyword subset the backend
  emits (no `new Function`/`eval`), so the production CSP can omit `'unsafe-eval'` (D-077).
- Feature pages keep request building and permission rules in pure modules beside their components
  (for example `features/admin/adminAccess.ts` and `adminActions.ts`), and destructive actions use
  the shared accessible `ConfirmDialog` rather than `window.confirm`.
- Query-backed regions render through `components/common/QueryState.tsx#QueryContent`, so loading,
  error-with-retry and empty states are identical everywhere; modal focus wrapping lives in
  `components/common/focusTrap.ts`. A page module never imports from another page module: shared
  pieces live in small feature modules such as `redistribution/candidateParts.tsx` (D-080).
- The frontend never computes authoritative quantities, risk, dates or routes; it formats backend values.
- Fixtures live only under `src/test/` or `*.test.tsx`; production code never imports them.
- Operational page modules, including Overview, are loaded on demand through route-level imports;
  the Digital Twin scene separately lazy-loads Three.js when that route is opened.

## 3. Data model (PostgreSQL 17, Alembic)

UUID primary keys, `created_at`/`updated_at` timestamptz where relevant, integer quantities with `CHECK (>= 0)`, enum values via `CHECK` constraints. Columns marked ➕ are additions to plan §6 (see `DECISIONS.md` D-009, D-018). Migration `0003_remove_auth` remains historical; `0004_identity_sessions` adds identity, membership, role/permission, assignment and server-side session tables. `0005_access_control_hardening` enforces one active role per user and adds authenticated actor attribution to workflow and audit records (D-070–D-072).

| Table | Key columns / constraints |
|---|---|
| `facilities` | `code` UNIQUE, `name`, `facility_type`, `region`, `latitude`, `longitude`, `priority_tier` (1–3), ➕`has_cold_chain_storage` bool, `status` |
| `medicines` | `code` UNIQUE, `name`, `active_ingredient`, `strength`, `dosage_form`, `route`, `base_unit`, `units_per_pack` NULL, `storage_requirement`, `is_active` |
| `inventory_batches` | `facility_id`, `medicine_id`, `batch_number`, `manufactured_on` NULL, `expires_on` NOT NULL, `on_hand_quantity`, `reserved_quantity`, `status`, `storage_condition_status`, `source_reference`; UNIQUE(`facility_id`,`medicine_id`,`batch_number`); CHECK `reserved_quantity <= on_hand_quantity` |
| ➕`inventory_movements` | `inventory_batch_id`, `movement_type`, `quantity_delta` (≠ 0 except opening 0 allowed), `reference_type`, `reference_id`, `actor_label` NULL, `business_date`, `created_at` |
| `consumption_records` | `facility_id`, `medicine_id`, `consumption_date`, `quantity_consumed` NULL when missing, `data_status`, `source_type`; UNIQUE(`facility_id`,`medicine_id`,`consumption_date`); CHECK quantity NOT NULL unless `missing` |
| `suppliers` | `code` UNIQUE, `name`, `status` |
| `supplier_lead_times` | `supplier_id`, `facility_id`, `medicine_id`, `lead_time_days` (>0), `minimum_order_quantity` NULL, `pack_size` NULL (>0), `effective_from`, `effective_to` NULL |
| `incoming_shipments` | `supplier_id`, `facility_id`, `medicine_id`, `quantity`, `expected_arrival_date`, `status`, `reference_code` UNIQUE, ➕`procurement_proposal_id` NULL |
| ➕`transport_routes` | `from_facility_id`, `to_facility_id`, `transit_days` (≥0), `distance_km` NULL, `cold_chain_capable`, `status`, `is_synthetic` default true; UNIQUE(from,to); CHECK from ≠ to |
| `transfer_proposals` | `proposal_code` UNIQUE, donor/recipient FKs, `medicine_id`, `route_id` ➕, `status`, `proposed_quantity`, `estimated_transport_days`, `proposed_arrival_date`, ➕`expected_arrival_date` NULL, `decision_summary`, ➕`evidence` JSONB, ➕`notes`, `algorithm_version`, `created_source`, authenticated creator/reviewer/dispatch/receipt user IDs, `reviewed_by_label` NULL, ➕`dispatched_at`, ➕`received_at`, timestamps |
| `transfer_items` | `transfer_proposal_id`, `inventory_batch_id`, `quantity` (>0), `expiry_date_at_proposal`; UNIQUE(proposal, batch) |
| `stock_reservations` | `inventory_batch_id`, `transfer_proposal_id`, `quantity` (>0), `status`, `created_at`, `released_at`; partial UNIQUE(proposal, batch) WHERE status='active' |
| `procurement_proposals` | `proposal_code` UNIQUE, `facility_id`, `medicine_id`, ➕`requested_quantity`, `recommended_quantity` NULL, `supplier_id` NULL, `estimated_lead_time_days` NULL, `status`, `reason_summary`, ➕`evidence` JSONB, `created_source`, authenticated creator/reviewer/order/receipt user IDs, `reviewed_by_label` NULL, timestamps |
| `scenario_runs` | `name`, `scenario_type` (first event type) , `input_parameters` JSONB, `baseline_snapshot` JSONB (compact), ➕`snapshot_sha256`, `simulation_results` JSONB, `algorithm_version`, `created_source`, `created_at` |
| `forecasts` | Cache table, P1 backtesting only; P0 computes forecasts on request (no stale cache). |
| `audit_logs` | `actor_type` (demo_operator/system/seed), `actor_label`, nullable authenticated `actor_user_id`/`actor_role_code`, organization/facility scope snapshots, `action`, `entity_type`, `entity_id`, `before_state` JSONB, `after_state` JSONB, `reason`, `created_at` — insert-only (DB trigger rejects UPDATE/DELETE, D-037) |

Indexes (plan §6.2): `inventory_batches(facility_id, medicine_id)`, `inventory_batches(expires_on)`, `consumption_records(facility_id, medicine_id, consumption_date)`, `incoming_shipments(facility_id, medicine_id, expected_arrival_date, status)`, `transfer_proposals(status, created_at)`, `audit_logs(entity_type, entity_id, created_at)`, `inventory_movements(inventory_batch_id, created_at)`.

## 4. Runtime and configuration

| Concern | Choice |
|---|---|
| Python | 3.12 (local 3.12.5; Docker `python:3.12-slim`) |
| Node | 22 LTS: `frontend/.nvmrc` pins 22.13.0 for CI and local use; `engines` is `^22.13.0`, which Vercel also reads; `.npmrc` sets `engine-strict` |
| Database | `postgres:17-alpine` via `docker-compose.yml`, host port **5433** (5432 is taken by a local Windows PostgreSQL service) |
| Dev servers | backend `uvicorn app.main:app --reload --port 8000`; frontend Vite on 5173 proxying `/api` and `/health` to `127.0.0.1:8000` (D-028; override with `MEDIRELAY_API_TARGET`) |
| Production-like preview | `npm run build && npm run preview` serves the build on 5173 with the `vercel.json` headers, including the enforced CSP; Playwright runs against it (D-077) |
| Config | `.env` (git-ignored) from `.env.example`; core app starts with no LLM key |
| Business date | Optional `APP_BUSINESS_DATE`; when configured it fixes the calculation date (the synthetic seed's deterministic anchor is `2026-12-07`). Otherwise the application uses the current UTC date. |

## 5. Performance rules

Backend aggregation (no N+1: load batches/consumption per facility set in bulk, compute in memory — the seeded dataset is 271 pairs), pagination on all list endpoints, indexes above, no optimiser/LLM on page render, debounced search, lazy routes and lazy 3D, no asset > 500 KB without approval.

### 5.1 Measured efficiency implementation

- Dashboard analytics share one request-scoped `PairInputs` mapping across forecast, expiry and
  procurement calculations; standalone endpoint functions retain their own canonical bulk loader.
- Scenario evaluation reuses a computed stockout forecast and demand baseline instead of
  recalculating them, and indexes pairs by medicine plus inbound, batch and route event targets.
- Redistribution donor-safety projections are cached only for exact quantities within one candidate
  evaluation. No mutable cross-request inventory cache or stale global forecast cache is used.
- FEFO projection sorting was profiled and the separate sorting optimization was deliberately
  reverted because measured 10/50/100-lot workloads did not improve. The shared FEFO projection
  engine remains the authority for all inventory calculations.
- Route, lazy-query, API and benchmark results are recorded in
  `PERFORMANCE_BASELINE.md`; chunk and latency values are commit- and date-specific.
