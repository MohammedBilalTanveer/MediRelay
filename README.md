# MediRelay Sentinel

*Predict. Simulate. Optimise. Prevent.* — a medicine-supply decision-support prototype for a
**Regional Healthcare Supply Coordinator** (PromptWars × TCU: The Last-Mile Healthcare Crisis).

[Live application](https://medi-relay-three.vercel.app/) ·
[GitHub repository](https://github.com/MohammedBilalTanveer/MediRelay)

> **The default demo uses synthetic data.** Facilities, regions, routes, suppliers, batches and
> consumption are fictional. It is not an EMR, clinical decision system or live dispatch system
> and gives no clinical advice. Operational access requires an approved account in both synthetic
> and separately configured live data modes. Demo approvals and dispatches are **simulated actions**.

## What it does

| Challenge | Capability | Source and test evidence | Visible in |
|---|---|---|---|
| Predict medicine stockouts | Forecast usable stock, dated confirmed inbound and data-quality limits. The calculation is a deterministic, recency-weighted demand baseline plus backend stock projection—not trained ML. | `backend/app/algorithms/forecasting.py`, `projection.py`; `backend/tests/unit/test_forecasting.py`, `test_projection.py` | Stockout Forecasts and forecast detail |
| Improve network visibility | Scoped facility, inventory, dashboard and consumption-trend reads. | `backend/app/api/v1/dashboard.py`, `facilities.py`, `inventory.py`, `consumption.py`; `backend/tests/integration/test_api_read.py`, `test_dashboard_window.py` | Overview, Facilities, Inventory |
| Reduce expiry waste | FEFO ordering and residual-stock projection; expired, recalled, quarantined and damaged stock is excluded from usable stock. Each at-risk batch carries a backend-chosen recommended action (find a recipient, prepare write-off, use in FEFO order, write off, keep segregated, verify expiry date, review demand data; rule E7). | `backend/app/algorithms/expiry.py`, `projection.py`; `backend/tests/unit/test_expiry.py`, `test_expiry_actions.py`, `test_projection.py` | Expiry Intelligence |
| Redistribute safely | Constrained donor ranking/allocation checks reserves, reservations, usable batches, expiry at arrival, recipient absorbability, route and cold-chain support. High on-hand stock alone does not make a donor eligible. | `backend/app/algorithms/redistribution.py` and `redistribution_*.py`; `backend/tests/unit/test_redistribution.py`, `tests/integration/test_api_m6.py::test_cold_chain_and_expiry_rescue_s3` | Redistribution and recipient options |
| Plan procurement | Deterministic recommendations account for stock, inbound, demand, lead time, pack size and minimum order quantity. | `backend/app/algorithms/procurement.py`, `backend/app/services/procurement.py`; `backend/tests/integration/test_api_m6.py`, `test_api_m7.py` | Procurement and proposals |
| Explain evidence | Optional LLM explains results from allowlisted read-only backend tools; rule-based fallback works without an AI key. It does not calculate stock or approve transactions. | `backend/app/services/assistant/`, `backend/app/api/v1/assistant.py`; `backend/tests/integration/test_assistant.py`, `tests/unit/test_assistant_fallback.py` | AI Copilot |
| Preserve accountability | Simulated transfer/procurement lifecycles, reservations, inventory ledger and append-only audit trail. Creator and reviewer identities remain distinct for separation of duties. | `backend/app/services/transfers/`, `procurement_workflow/`, `audit.py`; `backend/tests/integration/test_api_m7.py`, `test_workflow_concurrency.py`; `frontend/e2e/golden-flow.spec.ts` | Transfers, Approvals and Audit Trail |
| Plan for disruption | Scenario snapshots simulate demand surges, supplier delays, facility outages, recalls and route disruptions without mutating the live demo ledger; follow-up proposals are revalidated. | `backend/app/algorithms/scenario*.py`, `backend/app/services/simulations/`; `backend/tests/integration/test_api_simulations.py` | Crisis Lab |
| Control operational access | Opaque server-side sessions, backend permission/scope checks and pending signup approval apply in both data modes. | `backend/app/api/deps.py`, `backend/app/core/sessions.py`, `backend/tests/integration/test_auth.py`, `frontend/e2e/auth.spec.ts` | Sign in, account and Admin Users |

Every quantity is computed by the FastAPI backend; the React app only displays API data.
Units are never summed across different medicines.

### Worked example: the problem statement's scenario in the seeded data

The problem statement describes Facility A running out of Medicine X within days, while Facility B
holds enough of it and part of B's stock may expire. The pinned synthetic S3 case is that
situation (business date **2026-12-07**):

| Problem statement | Seeded S3 case | Where to see it |
|---|---|---|
| Facility A may run out of Medicine X soon | `NV-DH02` runs out of Oxytocin 10 IU injection on **2026-12-13**, six days after the business date | Stockout Forecasts → forecast detail |
| Facility B has enough X, and some of it may expire | `NV-RH01` holds Oxytocin; one batch expires in 28 days with projected residual stock, so its recommended action is **Find a recipient** | Expiry Intelligence |
| Recommend redistribution | `NV-RH01` is the feasible donor: a **240-unit** candidate transfer, of which **190** units come from the near-expiry batch and are counted as rescued from expiry | Find redistribution options (or "Who can use this batch?" from the expiry row) |
| A facility that cannot take it | `NV-CHC05` has no cold-chain storage, so every Oxytocin candidate for it is rejected (`STORAGE_REQUIREMENT_UNSUPPORTED`) | Redistribution |
| Generate a transfer proposal | **Create transfer proposal** re-checks the donor and batches and records a proposal with its evidence (rule T2) | Transfers |
| Approve and complete it | A different account approves, which revalidates and reserves the batches (T3), then simulates dispatch and receipt; the creator cannot approve their own proposal, and every step is audited | Transfer detail, Audit Trail |

The 190 and 240 figures describe different things: 190 is what the recipient can absorb from the
near-expiry batch before its expiry and receiving buffer, while 240 is the candidate total across
the selected batches. Evidence: `backend/tests/integration/test_api_m6.py::test_cold_chain_and_expiry_rescue_s3`
(forecast, donor, quantities, cold-chain rejection),
`backend/tests/integration/test_api_read.py::test_expiry_rows_carry_the_e7_recommended_action`
(the donor batch's recommended action) and `frontend/e2e/golden-flow.spec.ts` (forecast to
proposal, separate reviewer approval, simulated dispatch and receipt, audit trail). Transfers are
simulated operator actions on synthetic data; no real medicine moves.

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

Prerequisites: Python 3.12, Node 22.13 or a later 22.x (pinned in `frontend/.nvmrc`; ESLint 10 needs ≥ 22.13), Docker Desktop (running).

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
   database and the `medirelay-sentinel-api` web service. In the **Render backend** environment,
   set both origin values to the exact deployed Vercel frontend origin:
   ```text
   CORS_ORIGINS=https://medi-relay-three.vercel.app
   CSRF_TRUSTED_ORIGINS=https://medi-relay-three.vercel.app
   ```
   Include the scheme and hostname only—no trailing slash, `/api`, page path or wildcard. These
   values should match for this single-frontend deployment. If additional approved frontend
   origins are added later, list exact origins separated by commas. CORS controls browser
   cross-origin access; it is not authentication or a substitute for backend authorization.
   `CSRF_TRUSTED_ORIGINS` is used for trusted origins on cookie-authenticated unsafe requests.
   Leave the optional AI variables empty unless you want Claude answers. On every start the
   service runs `alembic upgrade head`, then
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
   `/api` and `/health` rewrite destinations in [`frontend/vercel.json`](frontend/vercel.json).
   Verify the live hostname in the Render dashboard before publishing; the browser calls `/api`
   on the Vercel origin and Vercel proxies it to Render.
4. **Refreshing hosted data.** "Reset demo data" is disabled when `APP_ENV=production`. To reload
   the seed after a seed change, open the Render service *Shell* and run
   `python -m scripts.seed_demo_data` (replaces synthetic demo tables; run only when an intentional
   full reseed is required). The CLI accepts no `--allow-production` option and refuses unless
   `APP_DATA_MODE=synthetic` and `APP_MODE=demo`.

The free Render plan sleeps when idle, so the first request after a pause can take ~1 minute.

### Deployment checklist

- [ ] Confirm the Render API and PostgreSQL service are healthy.
- [ ] Set `CORS_ORIGINS` and `CSRF_TRUSTED_ORIGINS` in Render to the exact Vercel origin shown above.
- [ ] Confirm neither origin value contains a path, trailing slash or wildcard.
- [ ] Confirm `frontend/vercel.json` points `/api` and `/health` to the intended Render service.
- [ ] Keep the demo on synthetic data; do not add real hospital or patient-system integrations.
- [ ] Keep `ALLOW_ADMIN_BOOTSTRAP=false` except for the one-time bootstrap command.
- [ ] Do not commit credentials, API keys or temporary administrator passwords.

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

## Limitations

Forecasts are deterministic consumption-based estimates, not trained ML or clinical validation.
The Copilot is optional and may explain only results returned by backend read-only tools. The
default deployment uses fictional data; workflow approvals, dispatch, receipt and procurement are
simulated, not verified real-world authorisations or actions. Signup remains pending until an
administrator approves it. The account model intentionally has no email verification, OTP, MFA,
SSO or self-service password recovery. This project is not certified for healthcare regulatory
compliance or production clinical use.

## Checks

Backend (from `backend/`): `.venv\Scripts\python -m pytest -q` ·
`.venv\Scripts\python -m ruff check .` · `.venv\Scripts\python -m ruff format --check .` ·
`.venv\Scripts\python -m mypy app`. Ruff and ESLint both enforce a complexity limit of 10, and every
module stays within 400 lines (ESLint `max-lines`; `tests/unit/test_module_size.py`); CI adds
`--cov=app --cov-branch` and uploads the coverage report. `tests/unit/test_properties.py` holds
Hypothesis property tests for stock, FEFO, transfer and rate-limit invariants.

Frontend (from `frontend/`): `npm run typecheck` · `npm run lint` · `npm run format:check` ·
`npm run test` · `npm run build` · `npm run test:e2e`. Playwright exercises the golden workflow,
axe WCAG 2.2 A/AA scans (any violation fails), the enforced Content-Security-Policy on every
top-level route, and responsive layouts. It runs against the production build served by
`npm run preview`, which applies the `vercel.json` headers, so build first. It needs the API, the
preview server and a disposable `_test` database; workflow checks use separate creator and reviewer identities
(`E2E_ADMIN_*` and `E2E_REVIEWER_*`) to preserve separation of duties. CI provisions both only in
its disposable test database. Local E2E resets synthetic demo data before and after workflow tests.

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
