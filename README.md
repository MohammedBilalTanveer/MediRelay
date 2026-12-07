# MediRelay Sentinel

*Predict. Simulate. Optimise. Prevent.* — a medicine-supply decision-support prototype for a
**Regional Healthcare Supply Coordinator** (PromptWars × TCU: The Last-Mile Healthcare Crisis).

> **All data is synthetic.** Facilities, region, routes, suppliers, batches and consumption are
> fictional. This is not an EMR, clinical decision system or live dispatch system and gives no
> clinical advice. There is no login: approvals and dispatches are **simulated demo actions**.

## What it does

| Problem | Feature | Where |
|---|---|---|
| Unexpected shortages | Stockout forecasting on *usable* stock (expired, recalled, quarantined and damaged batches excluded) with dated confirmed inbound and data-quality flags | Stockout Forecasts, forecast detail |
| Poor visibility | Network overview with global region/facility/period filters, consumption trend, facility stock health, batch inventory with a detail drawer | Overview, Facilities, Inventory |
| Expiry wastage | Chronological FEFO projection of residual stock at expiry | Expiry Intelligence |
| Inefficient distribution | Constraint-checked redistribution (donor protected reserve, reservations, expiry, cold chain, route availability) and single/multi-donor/procurement strategy comparison | Redistribution |
| Delayed procurement | Lead-time, pack-size and MOQ-aware order recommendations with a per-row calculation breakdown | Procurement |
| Accountability | Simulated approval workflow (transfers + procurement), append-only audit trail, demo reset | Approvals, Audit Trail |
| Data quality | Demand anomaly detection, forecast backtest (MAE/WAPE), resource-equity view | Intelligence group |
| Disruptions | Isolated what-if Crisis Simulation Lab (demand surge, supplier delay, facility outage, batch recall, route disruption) that never mutates live data; follow-up proposals are revalidated against live data | Crisis Lab |
| Situational awareness | Procedural 3D Digital Twin (lazy-loaded) with a 2D schematic fallback and an accessible facility table | Digital Twin |
| Q&A | Read-only AI Copilot: nine allowlisted backend tools, evidence and links for every answer, deterministic rule-based fallback when no AI key is configured | AI Copilot |

Every quantity is computed by the FastAPI backend; the React app only displays API data.
Units are never summed across different medicines.

## Architecture

React 19 + TypeScript + Vite + Tailwind + TanStack Query · FastAPI + Pydantic v2 +
SQLAlchemy 2 + Alembic · PostgreSQL 17 (Docker) · three.js / react-three-fiber for the twin.
Modular monolith — see [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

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
   .venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
   ```
4. Frontend (from `frontend/`), then open http://localhost:5173 (it opens on `/overview`):
   ```powershell
   npm ci
   npm run dev
   ```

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
`npm run test` · `npm run build` · `npm run test:e2e` (Playwright golden flow + axe WCAG 2.1 AA
scan of every page; needs the API and dev server running, uses the installed Microsoft Edge, and
resets the demo data before and after because the flow approves and receives a transfer)

Submission hygiene: `bash scripts/verify_submission.sh`.

## Documents

[Final plan](docs/IMPLEMENTATION_PLAN_FINAL.md) · [Upgrade plan](docs/MediRelay_Sentinel_Existing_Website_Upgrade_Plan.md) ·
[Domain rules](docs/DOMAIN_RULES.md) · [API contract](docs/API_CONTRACT.md) ·
[Decisions](docs/DECISIONS.md) · [Test plan](docs/TEST_PLAN.md) · [Project state](docs/PROJECT_STATE.md) ·
[Upgrade baseline](docs/UPGRADE_BASELINE.md) · [Assets & licences](docs/ASSETS.md) ·
[Assumptions & limitations](docs/ASSUMPTIONS_AND_LIMITATIONS.md)
