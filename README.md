# MediRelay Sentinel

*Predict. Simulate. Optimise. Prevent.* — a medicine supply decision-support prototype for a **Regional Healthcare Supply Coordinator** (PromptWars × TCU: The Last-Mile Healthcare Crisis).

> **Status: Milestone 0 complete (contracts frozen). No application code yet.** Features below are planned, not implemented. This README is updated at every milestone; nothing is claimed before it is built and tested.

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

## Local setup
Added in Milestone 1 (backend, frontend and database start commands). Prerequisites: Python 3.12, Node 22, Docker Desktop.
