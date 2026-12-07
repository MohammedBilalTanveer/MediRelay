# MediRelay Sentinel

*Predict. Simulate. Optimise. Prevent.* — a medicine supply decision-support prototype for a **Regional Healthcare Supply Coordinator** (PromptWars × TCU: The Last-Mile Healthcare Crisis).

> **Status: Milestone 2 complete — foundation, database schema and deterministic synthetic seed.** The API serves `/health` and `/api/v1/meta`; the web app shows a live system-status page. Pure algorithms for quantities, demand baseline, FEFO projection and stockout forecast exist with unit tests, but **no feature API or page uses them yet**. The supply features below are **planned, not implemented**. This README is updated at every milestone; nothing is claimed before it is built and tested.

> **All data is synthetic.** Facilities, region, routes, suppliers, batches, consumption and users are fictional. This is not an EMR, clinical decision system or live dispatch system, and it gives no clinical advice.

## Problem → planned feature

| Problem statement need | Feature | Evidence (when built) |
|---|---|---|
| Unexpected shortages | Stockout forecasting (usable stock, dated confirmed inbound, data-quality flags) | `algorithms/forecasting.py` + tests |
| Poor inventory visibility | Network dashboard, facility and batch inventory | Inventory/facility APIs + UI |
| Expiry wastage | Batch-aware FEFO expiry projection | `algorithms/expiry.py` + tests |
| Inefficient distribution | Constraint-checked redistribution (donor reserve, expiry, cold chain, transport) | `algorithms/redistribution.py` + workflow tests |
| Delayed procurement | Procurement planner with lead time, pack size and MOQ | `algorithms/procurement.py` + tests |
| Explainable decisions | Reason codes, evidence, human approval, audit trail | DOMAIN_RULES §17–18, audit tests |
| Disruptions before they happen | Isolated what-if crisis simulator (P1) | scenario engine + immutability tests |

## Architecture
React + TypeScript + Vite · FastAPI + Pydantic v2 + SQLAlchemy 2 + Alembic · PostgreSQL 17 (Docker). Modular monolith — see [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Project documents
[Implementation plan](docs/IMPLEMENTATION_PLAN.md) · [Domain rules](docs/DOMAIN_RULES.md) · [API contract](docs/API_CONTRACT.md) · [Test plan](docs/TEST_PLAN.md) · [Decisions](docs/DECISIONS.md) · [Seed data](docs/SEED_DATA_SPEC.md) · [Task board](docs/TASK_BOARD.md) · [Assumptions & limitations](docs/ASSUMPTIONS_AND_LIMITATIONS.md)

## Local setup (Windows / PowerShell)
Prerequisites: Python 3.12, Node ≥ 22.12, Docker Desktop (running).

1. Configuration — copy the template and replace every placeholder (the password in `POSTGRES_PASSWORD` must match the one inside `DATABASE_URL` and `TEST_DATABASE_URL`):
   ```powershell
   Copy-Item .env.example .env
   ```
2. Database (PostgreSQL 17 on `127.0.0.1:5433`; the `medirelay_test` database is created on first start of a fresh volume):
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
4. Frontend (from `frontend/`), then open http://localhost:5173:
   ```powershell
   npm ci
   npm run dev
   ```

No AI key is needed; the Copilot (M10) will fall back to deterministic mode.

## Checks
Backend (from `backend/`): `.venv\Scripts\python -m pytest -q` · `.venv\Scripts\python -m ruff check .` · `.venv\Scripts\python -m mypy app`
Frontend (from `frontend/`): `npm run typecheck` · `npm run lint` · `npm run test` · `npm run build`
Submission hygiene: `bash scripts/verify_submission.sh`. Details and the edge-case matrix: [`docs/TEST_PLAN.md`](docs/TEST_PLAN.md).
