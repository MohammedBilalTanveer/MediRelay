# MediRelay Sentinel — Architecture (FROZEN v1.0, 2026-12-07)

Modular monolith: one React app, one FastAPI app, one PostgreSQL database. No microservices, queues, Redis, vector DBs or agent frameworks (plan §2.3, §4.1).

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
│   ├── core/                 # config.py (pydantic-settings), clock.py, policy.py, security.py,
│   │                         # permissions.py, errors.py, logging.py
│   ├── db/                   # base.py (DeclarativeBase), session.py (engine, get_db)
│   ├── models/               # SQLAlchemy 2.x ORM models
│   ├── schemas/              # Pydantic v2 API schemas = the contract in code
│   ├── repositories/         # query functions; no business rules
│   ├── algorithms/           # PURE domain calculations (no DB, no IO, no clock)
│   │   ├── enums.py          # DOMAIN_RULES §1 enums, ReasonCode registry, AlgorithmVersion
│   │   ├── types.py          # frozen dataclasses: Policy, BatchState, InboundEvent, Lot… (D-031)
│   │   ├── demand.py         # F1–F8
│   │   ├── projection.py     # §6 single FEFO projection engine
│   │   ├── forecasting.py    # S1–S6
│   │   ├── expiry.py         # E1–E6
│   │   ├── redistribution.py # R1–R8
│   │   ├── strategies.py     # ST1–ST3 (P1)
│   │   ├── procurement.py    # PR1–PR10
│   │   ├── anomalies.py      # P1
│   │   └── scenario.py       # SC1–SC6 snapshot overrides (P1)
│   ├── services/             # orchestration: repos → algorithm inputs → algorithms → schemas;
│   │                         # transfer_workflow.py, procurement_workflow.py, audit.py (transactions live here)
│   ├── assistant/            # M10: adapter.py, tools.py (allowlist), fallback.py
│   └── api/v1/               # thin routers: validate, authorise, delegate, serialise
├── app/seed/                # catalog.py, scenarios.py, builder.py (pure plan), loader.py (write + validate)
├── scripts/seed_demo_data.py # CLI; refuses unless APP_MODE=demo and APP_ENV != production
└── tests/
    ├── unit/                 # pure algorithm tests — no DB
    ├── integration/          # API + DB tests against real PostgreSQL (medirelay_test)
    └── conftest.py
```

### Dependency direction (enforced by review; violations are defects)

```text
api/v1 ──▶ services ──▶ algorithms (pure)
   │           ├──────▶ repositories ──▶ models ──▶ db
   └──▶ schemas, core            └──▶ core (clock, policy, errors)
```
- `algorithms/` imports only the standard library and `algorithms/{types,enums}.py`. Inputs include `as_of` and `Policy`.
- Routers contain no calculations and no SQL. Repositories contain no business rules.
- Only `services/` opens transactions that mutate data. Every consequential mutation writes an audit row in the same transaction.
- The assistant calls services through the tool allowlist only; it never imports repositories or sessions.

### Cross-cutting
- **Clock:** `core/clock.py` exposes `Clock.today()`; production = UTC date, demo/test = `APP_BUSINESS_DATE`. Injected via FastAPI dependency.
- **Policy:** frozen dataclass `algorithms/types.Policy` with `DOMAIN_RULES.md` §19 defaults; `core/policy.py` provides `DEFAULT_POLICY`, the dependency and the serialiser used for every analytics `meta.policy` (D-031).
- **Feature registry:** `core/features.py` lists implemented algorithm versions and scenario types; `/meta` reports only these (D-032).
- **Errors:** domain exceptions (`NotFound`, `Forbidden`, `InvalidStateTransition`, `RevalidationFailed`, …) mapped to the contract error shape in one handler. Unexpected errors → generic 500, details logged server-side only.
- **Demo boundary (no login, D-044):** there is no authentication, user table, JWT or RBAC. Every read is public demo data; every state change depends on `require_demo_actions` (`core/demo.py`) and returns 403 `DEMO_ACTIONS_DISABLED` unless `APP_MODE=demo`. Attribution is a static label (`Demo Operator — simulated`, `Seed history — simulated`, `System`), never a verified identity. CORS allowlist from `CORS_ORIGINS`, body-size limit middleware (1 MB), in-memory per-IP assistant rate limiting.
- **Concurrency:** approval/dispatch/cancel use `SELECT … FOR UPDATE` on the transfer row then batch rows ordered by id; `SET LOCAL lock_timeout`. DB check constraints are the last line of defence.

## 2. Frontend (`frontend/`)

```text
frontend/src/
├── app/                # main.tsx, App.tsx, router.tsx (lazy routes), providers (QueryClient, Auth)
├── components/
│   ├── ui/             # shadcn/ui-style primitives (Radix) — lead-owned design system
│   ├── layout/         # AppShell, Sidebar, Header, PageHeader — lead-owned
│   └── common/         # DataTable, StatusBadge, ReasonCodeList, EmptyState, ErrorState, StaleBanner…
├── features/           # one folder per page/workflow — worker-ownable units
│   ├── auth/  overview/  facilities/  inventory/  forecasts/  expiry/
│   ├── redistribution/  procurement/  approvals/  audit/
│   ├── digital-twin/   # M8, lazy, R3F + 2D fallback
│   ├── crisis-lab/     # M9
│   └── copilot/        # M10
├── lib/                # api client (fetch wrapper, error mapping), query keys, formatters (dates, numbers)
├── types/api.ts        # TS mirror of backend schemas — lead-owned
├── styles/             # tokens.css (plan §10.2 tokens), globals
└── test/               # setup, MSW-free fixtures for component tests only
```
- Server state: TanStack Query only. UI state: React state (no Zustand unless needed).
- The frontend never computes authoritative quantities, risk, dates or routes; it formats backend values.
- Fixtures live only under `src/test/` or `*.test.tsx`; production code never imports them.
- Routes lazy-loaded; `digital-twin` loads Three.js only on that route.

## 3. Data model (PostgreSQL 17, Alembic)

UUID primary keys, `created_at`/`updated_at` timestamptz where relevant, integer quantities with `CHECK (>= 0)`, enum values via `CHECK` constraints. Columns marked ➕ are additions to plan §6 (see `DECISIONS.md` D-009, D-018). Users/roles were dropped by the forward migration `0003_remove_auth` (D-044); earlier migrations are unchanged.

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
| `transfer_proposals` | `proposal_code` UNIQUE, donor/recipient FKs, `medicine_id`, `route_id` ➕, `status`, `proposed_quantity`, `estimated_transport_days`, `proposed_arrival_date`, ➕`expected_arrival_date` NULL, `decision_summary`, ➕`evidence` JSONB, ➕`notes`, `algorithm_version`, `created_source`, `reviewed_by_label` NULL, ➕`dispatched_at`, ➕`received_at`, timestamps |
| `transfer_items` | `transfer_proposal_id`, `inventory_batch_id`, `quantity` (>0), `expiry_date_at_proposal`; UNIQUE(proposal, batch) |
| `stock_reservations` | `inventory_batch_id`, `transfer_proposal_id`, `quantity` (>0), `status`, `created_at`, `released_at`; partial UNIQUE(proposal, batch) WHERE status='active' |
| `procurement_proposals` | `proposal_code` UNIQUE, `facility_id`, `medicine_id`, ➕`requested_quantity`, `recommended_quantity` NULL, `supplier_id` NULL, `estimated_lead_time_days` NULL, `status`, `reason_summary`, ➕`evidence` JSONB, `created_source`, `reviewed_by_label` NULL, timestamps |
| `scenario_runs` | `name`, `scenario_type` (first event type) , `input_parameters` JSONB, `baseline_snapshot` JSONB (compact), ➕`snapshot_sha256`, `simulation_results` JSONB, `algorithm_version`, `created_source`, `created_at` |
| `forecasts` | Cache table, P1 backtesting only; P0 computes forecasts on request (no stale cache). |
| `audit_logs` | `actor_type` (demo_operator/system/seed), `actor_label`, `action`, `entity_type`, `entity_id`, `before_state` JSONB, `after_state` JSONB, `reason`, `created_at` — insert-only (DB trigger rejects UPDATE/DELETE, D-037) |

Indexes (plan §6.2): `inventory_batches(facility_id, medicine_id)`, `inventory_batches(expires_on)`, `consumption_records(facility_id, medicine_id, consumption_date)`, `incoming_shipments(facility_id, medicine_id, expected_arrival_date, status)`, `transfer_proposals(status, created_at)`, `audit_logs(entity_type, entity_id, created_at)`, `inventory_movements(inventory_batch_id, created_at)`.

## 4. Runtime and configuration

| Concern | Choice |
|---|---|
| Python | 3.12 (local 3.12.5; Docker `python:3.12-slim`) |
| Node | 22 LTS (local 22.13.0) |
| Database | `postgres:17-alpine` via `docker-compose.yml`, host port **5433** (5432 is taken by a local Windows PostgreSQL service) |
| Dev servers | backend `uvicorn app.main:app --reload --port 8000`; frontend Vite on 5173 proxying `/api` and `/health` to `127.0.0.1:8000` (D-028) |
| Config | `.env` (git-ignored) from `.env.example`; core app starts with no LLM key |
| Demo date | `APP_BUSINESS_DATE=2026-12-07` when `DEMO_MODE=true` |

## 5. Performance rules

Backend aggregation (no N+1: load batches/consumption per facility set in bulk, compute in memory — dataset is ~160 pairs), pagination on all list endpoints, indexes above, no optimiser/LLM on page render, debounced search, lazy routes and lazy 3D, no asset > 500 KB without approval.
