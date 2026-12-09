# MediRelay Sentinel

*Predict. Simulate. Optimise. Prevent.* — a medicine-supply decision-support prototype for a
**Regional Healthcare Supply Coordinator** (PromptWars × TCU: The Last-Mile Healthcare Crisis).

> **The default demo uses synthetic data.** Facilities, regions, routes, suppliers, batches and
> consumption are fictional. It is not an EMR, clinical decision system or live dispatch system
> and gives no clinical advice. Operational access requires an approved account in both synthetic
> and separately configured live data modes. Demo approvals and dispatches are **simulated actions**.

## What it does

| Problem | Feature | Where |
|---|---|---|
| Unexpected shortages | Stockout forecasting on *usable* stock (expired, recalled, quarantined and damaged batches excluded) with dated confirmed inbound and data-quality flags | Stockout Forecasts, forecast detail |
| Poor visibility | Network overview with global region/facility/period filters, consumption trend, facility stock health, batch inventory with a detail drawer | Overview, Facilities, Inventory |
| Expiry wastage | Chronological FEFO projection of residual stock at expiry | Expiry Intelligence |
| Inefficient distribution | Constraint-checked redistribution (donor protected reserve, reservations, expiry, cold chain, route availability) and single/multi-donor/procurement strategy comparison | Redistribution |
| Delayed procurement | Lead-time, pack-size and MOQ-aware order recommendations with a per-row calculation breakdown | Procurement |
| Accountability | Simulated approval workflow (transfers + procurement), append-only audit trail, demo reset | Approvals, Audit Trail |
| Account access | Both data modes require approved server-side sessions and backend permission/scope checks; signup requests remain pending until an administrator acts | Sign in, account profile, session management, Admin Users |
| Data quality | Demand anomaly detection, forecast backtest (MAE/WAPE), resource-equity view | Intelligence group |
| Disruptions | Isolated what-if Crisis Simulation Lab (demand surge, supplier delay, facility outage, batch recall, route disruption) that never mutates live data; follow-up proposals are revalidated against live data | Crisis Lab |
| Situational awareness | Procedural 3D Digital Twin (lazy-loaded) with a 2D schematic fallback and an accessible facility table | Digital Twin |
| Q&A | Read-only AI Copilot: nine allowlisted backend tools, evidence and links for every answer, deterministic rule-based fallback when no AI key is configured | AI Copilot |

Every quantity is computed by the FastAPI backend; the React app only displays API data.
Units are never summed across different medicines.

## Demo data

A deterministic synthetic seed (`backend/app/seed/`, spec in
[`docs/SEED_DATA_SPEC.md`](docs/SEED_DATA_SPEC.md)) loads **3 fictional regions** — Northvale (7
facilities), Southmoor (4) and Tidewater (4) — with 20 medicines, 4 suppliers, 72 routes, ~500
batches and 90 days of consumption. It includes hand-checked scenarios: critical shortages with
eligible and protected donors, near-expiry stock, recalls, supplier delays, competing proposals and
demand anomalies. Same business date → identical data on every run.

## Architecture

React 19 + TypeScript + Vite + Tailwind + TanStack Query · FastAPI + Pydantic v2 +
SQLAlchemy 2 + Alembic · PostgreSQL 17 (Docker) · three.js / react-three-fiber for the twin.
Modular monolith — see [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

```mermaid
flowchart LR
  Browser["Browser<br/>React + TypeScript<br/>TanStack Query"]
  Proxy["/api proxy<br/>Vite in development<br/>Vercel rewrite in deployment"]
  API["FastAPI<br/>CORS, body-size and security headers<br/>public-operation rate limit"]
  Routes["Versioned API routes<br/>Pydantic contracts"]
  Services["Backend services<br/>read models and simulated workflows"]
  Algorithms["Pure Python domain algorithms<br/>forecast, FEFO, redistribution,<br/>procurement, scenarios"]
  DB[("PostgreSQL 17<br/>synthetic demo ledger")]
  Deploy["Render startup<br/>Alembic migrations<br/>seed only when empty"]
  Seed["Deterministic synthetic seed<br/>explicit CLI for manual reload"]
  Assistant["Backend Assistant service<br/>read-only tool allowlist<br/>deterministic fallback"]
  Provider["Optional AI provider<br/>server-side key"]

  Browser --> Proxy --> API --> Routes
  Routes --> Services
  Services --> Algorithms
  Services --> DB
  Algorithms --> Services
  Deploy --> DB
  Seed --> DB
  Routes --> Assistant
  Assistant -. read-only calls .-> Services
  Assistant -. optional request .-> Provider
  Provider -. response .-> Assistant
```

The code follows these boundaries: `backend/app/api/v1/` handles HTTP contracts, while
`services/dashboard.py` coordinates dashboard aggregation. The transfer workflow is grouped in
`services/transfers/` (validation, proposal creation, state transitions and response presentation)
behind a compatibility facade. Assistant tools are grouped under `services/assistant/tools/` with
an explicit read-only registry and shared evidence formatting. Redistribution remains a pure
algorithm using the shared FEFO projection engine; its domain input/result types are in
`algorithms/redistribution_types.py`. Transfer and procurement share proposal-code generation,
but retain separate lock identifiers and transaction boundaries. Seed, scenario, redistribution
and workflow responsibilities now use focused compatibility packages/modules; procurement and
simulation public imports remain stable through package facades.

In development, Vite forwards `/api` and `/health` to FastAPI. In deployment, Vercel forwards
`/api` to the Render API. Render applies migrations and runs the seed CLI with `--if-empty` on
startup; an existing database is not reseeded or reset on restart. The seed contains fictional
facilities, medicines, routes, suppliers, batches and consumption only. The persistent UI badge
reads **DEMO MODE · SYNTHETIC DATA**. Approvals, transfers, receipts and orders are simulated;
operational pages and APIs require an approved account in both synthetic and live data modes. The
synthetic demo does not connect to real hospital systems. Live-data mode is a separate, explicitly
configured deployment with the same server-side session and permission checks.

Forecasting is a deterministic, recency-weighted 30/7-day consumption baseline followed by the
backend's shared stock projection. The Forecast Accuracy page compares rolling-origin synthetic
backtests; this is not trained machine learning and does not establish clinical accuracy.

## Local setup (Windows / PowerShell)

Prerequisites: Python 3.12, Node ≥ 22.12, Docker Desktop (running).

1. Configuration — copy the template and replace every placeholder (the password in
   `POSTGRES_PASSWORD` must match the one inside `DATABASE_URL` and `TEST_DATABASE_URL`):
   ```powershell
   Copy-Item .env.example .env
   ```
2. Database (PostgreSQL 17 on `127.0.0.1:5433`; `medirelay_test` is created on first start):
   ```powershell
   docker compose up -d db
   ```
3. Backend (from `backend/`):
   ```powershell
   python -m venv .venv
   .venv\Scripts\python -m pip install -r requirements-dev.txt
   .venv\Scripts\python -m alembic upgrade head
   .venv\Scripts\python -m scripts.seed_demo_data
   $env:ALLOW_ADMIN_BOOTSTRAP = "true"
   try { .venv\Scripts\python -m scripts.bootstrap_admin }
   finally { Remove-Item Env:\ALLOW_ADMIN_BOOTSTRAP }
   .venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
   ```
   The one-time administrator setup prompts for an email and temporary password and forces a
   password change at first sign-in. `ALLOW_ADMIN_BOOTSTRAP` defaults to false and should be
   enabled only for this command, not left in `.env`. Unauthenticated users are redirected from
   `/overview` to `/login`.
4. Frontend (from `frontend/`), then open http://localhost:5173:
   ```powershell
   npm ci
   npm run dev
   ```

### Troubleshooting database schema errors

`docker compose up -d db` starts PostgreSQL; it does not migrate the schema. From `backend/`,
run `.venv\Scripts\python -m alembic upgrade head` before starting Uvicorn. If the error says
`facilities.organization_id does not exist`, the database schema is behind the current source;
apply the forward migration against the intended local/test database, then restart Uvicorn. Review
and back up any deployed database before migration. Do not downgrade or reset a database to remove
authentication tables; keep live and synthetic databases separate.

## Deploying (Render API + Vercel frontend)

1. **Backend + database on Render.** Push the repository, then in Render choose
   *New → Blueprint* and select it. [`render.yaml`](render.yaml) creates a free PostgreSQL 17
   database and the `medirelay-sentinel-api` web service. When prompted, set `CORS_ORIGINS` to
   your frontend URL (e.g. `https://your-app.vercel.app`); leave the AI variables empty unless you
   want Claude answers. On every start the service runs `alembic upgrade head`, then
   `python -m scripts.seed_demo_data --if-empty` (loads the synthetic data
   **only into an empty database**, never overwriting), then starts uvicorn. Health check:
   `/health`.
2. **Provision the first account.** Run `ALLOW_ADMIN_BOOTSTRAP=true python -m scripts.bootstrap_admin`
   once from the Render service shell after the initial migration and
   seed. The opt-in applies only to this command; keep the deployed setting false. It refuses to
   replace an active administrator and requires a password change at first sign-in. Signup
   requests remain pending until an authorized administrator reviews them in **Admin Users**.
3. **Frontend on Vercel.** Set the project root to `frontend/` (framework: Vite). If your Render
   service URL differs from the currently configured `https://medirelay.onrender.com`, edit the
   two rewrite destinations in [`frontend/vercel.json`](frontend/vercel.json). Verify the live
   hostname in the Render dashboard before publishing; the browser then calls `/api` on the same
   origin and Vercel proxies it to Render.
4. **Refreshing hosted data.** "Reset demo data" is disabled when `APP_ENV=production`. To reload
   the seed after a seed change, open the Render service *Shell* and run
   `python -m scripts.seed_demo_data` (replaces synthetic demo tables; run only when an intentional
   full reseed is required). The CLI accepts no `--allow-production` option and refuses unless
   `APP_DATA_MODE=synthetic` and `APP_MODE=demo`.

The free Render plan sleeps when idle, so the first request after a pause can take ~1 minute.

### Optional AI provider

The Copilot works without any key (rule-based mode, clearly labelled). To use Claude, set in
`.env` (server-side only; the key never reaches the browser):
```
LLM_PROVIDER=anthropic
LLM_API_KEY=<your key>
LLM_MODEL=            # empty = claude-opus-5-5
```
The model can only call read-only tools; numbers in its answers are checked against tool
outputs and flagged when unverified (D-056/D-057).

## Checks

Backend (from `backend/`): `.venv\Scripts\python -m pytest -q` ·
`.venv\Scripts\python -m ruff check .` · `.venv\Scripts\python -m ruff format --check .` ·
`.venv\Scripts\python -m mypy app`

Frontend (from `frontend/`): `npm run typecheck` · `npm run lint` · `npm run format:check` ·
`npm run test` · `npm run build` · `npm run test:e2e` (Playwright golden flow + axe WCAG 2.2 A/AA
scan of every page; needs the API and dev server running, uses the installed Microsoft Edge, and
requires an active system-admin account in `E2E_ADMIN_EMAIL` / `E2E_ADMIN_PASSWORD` and resets
the synthetic demo data before and after because workflow tests mutate it)

Submission hygiene: `bash scripts/verify_submission.sh`.

Efficiency evidence and reproducible benchmark commands are recorded in
[Performance baseline](docs/PERFORMANCE_BASELINE.md). The benchmark uses fixed synthetic inputs
and an isolated PostgreSQL database ending in `_test`; it is not a production capacity test.

## Documents

[Authoritative implementation plan](docs/IMPLEMENTATION_PLAN.md) ·
[Architecture](docs/ARCHITECTURE.md) · [Domain rules](docs/DOMAIN_RULES.md) ·
[API contract](docs/API_CONTRACT.md) · [Seed data](docs/SEED_DATA_SPEC.md) ·
[Decisions](docs/DECISIONS.md) · [Test plan](docs/TEST_PLAN.md) ·
[Test matrix](docs/TEST_MATRIX.md) · [Verified project state](docs/PROJECT_STATE.md) ·
[Accessibility audit](docs/ACCESSIBILITY_AUDIT.md) ·
[Security threat model](docs/SECURITY_THREAT_MODEL.md) ·
[Performance baseline](docs/PERFORMANCE_BASELINE.md) ·
[Assets & licences](docs/ASSETS.md) · [Assumptions & limitations](docs/ASSUMPTIONS_AND_LIMITATIONS.md)
