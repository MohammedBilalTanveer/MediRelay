# MediRelay Sentinel — Test Plan (v1.5, updated 2026-12-10)

Testing is a release gate (plan §15). Never report a command as passing unless it ran; record exact command + exit code.

The audited starting checkout was clean `main` at
[`e816709`](https://github.com/MohammedBilalTanveer/MediRelay/commit/e8167098819e47eb0c7236beffabb2cdeffb07d2),
matching `origin/main`. The hosted CI for that commit,
[run 48408059147](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48408059147),
passed on that exact commit on a push event (2026-12-09 UTC): backend 545 passed in 284.74 seconds;
frontend 189 passed across 25 files; Playwright 37 passed in 7.1 minutes. Axe reported zero
violations on 22 routes; responsive checks passed for 29 routes at six viewports. Python/npm
dependency audits, environment-file checks and Gitleaks passed. The pull-request dependency review
was skipped because this was a push. This documentation reconciliation is uncommitted and does not
change application behavior; the hosted run does not cover these documentation edits.

Hosted [CI run 48497256363](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48497256363) on `afefbdb` (push to `main`, 2026-12-10 UTC) passed every applicable job:
backend checks (OpenAPI freshness, Ruff, Mypy, tests with coverage) in 6 min 9 s, frontend
checks in 1 min 35 s, Playwright workflows and accessibility in 8 min 10 s, and dependency and
secret scans including Gitleaks in 32 s; the pull-request dependency review was skipped on a
push. Per-test counts are in the job logs and were not copied here. The earlier
[run 48494404475](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48494404475) on `3338417` passed backend, frontend (312 tests in 39 files) and Playwright, but the
Gitleaks step exited with an error (code 1, not a leak finding): its shallow checkout lacked the
25-commit push range. `afefbdb` fetches full history in that job. The next run
([48498623715](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48498623715), `95d04f2`)
passed backend, frontend and Playwright, but the Gitleaks action's unauthenticated owner lookup hit
the runner's API rate limit and it then demanded a licence; the job now passes `GITHUB_TOKEN` to it.

The project owner reports the live hosted smoke test and manual keyboard, screen-reader and contrast
reviews complete; those reports are manual, owner-attributed and not CI evidence. The exact
route-by-route smoke checklist was not retained. No production capacity, clinical validity,
independent penetration test or WCAG certification is established by these checks. Current
verification and provenance are tracked in `docs/PROJECT_STATE.md`.

## CI automated verification

The hosted run above checks OpenAPI freshness, backend Ruff/Mypy/tests, frontend ESLint/TypeScript/
Prettier/Vitest/build, Playwright workflows/accessibility/responsive layout, dependency audits,
tracked environment files and Gitleaks. It used disposable CI PostgreSQL and synthetic data; it did
not verify production database behavior. The PR-only dependency-review job requires a pull-request
event and was skipped on this push.

## 1. Exact commands

Windows paths shown (`.venv/Scripts/python`); on macOS/Linux use `.venv/bin/python`. Run from the folder named in each heading.

### Repository root
| Purpose | Command |
|---|---|
| Start database | `docker compose up -d db` (Docker Desktop must be running; host port 5433) |
| Submission/size check | `bash scripts/verify_submission.sh` |

### `backend/`
| Purpose | Command |
|---|---|
| Create venv (once) | `python -m venv .venv` |
| Install | `.venv/Scripts/python -m pip install -r requirements-dev.txt` |
| Unit tests (no DB) | `.venv/Scripts/python -m pytest tests/unit -q` |
| Integration tests (needs `db`) | `.venv/Scripts/python -m pytest tests/integration -q` |
| All tests | `.venv/Scripts/python -m pytest -q` |
| Lint | `.venv/Scripts/python -m ruff check .` |
| Format check | `.venv/Scripts/python -m ruff format --check .` |
| Type check | `.venv/Scripts/python -m mypy app` |
| Migrate | `.venv/Scripts/python -m alembic upgrade head` |
| Seed demo data (M2) | `.venv/Scripts/python -m scripts.seed_demo_data` |
| Run API | `.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000` |

Integration tests use `TEST_DATABASE_URL` from `.env` or the environment (see `.env.example`; Compose normally publishes host `127.0.0.1:5433`, and the database name must end in `_test` or the run fails). If that host port is occupied, use a free localhost port and override `TEST_DATABASE_URL` for the test process; do not stop an unrelated database service. Migration tests downgrade/upgrade the schema with Alembic. If the DB is unreachable, integration tests are **skipped with an explicit reason**, never silently passed — and a skipped run is reported as "not run".

The API mutation limiter uses 20 requests per 300 seconds by default. Only synthetic demo test mode
(`APP_ENV=test`, `APP_DATA_MODE=synthetic`, `APP_MODE=demo`) has a 10,000-request budget so full
multi-step E2E flows can complete; live-data test mode retains the default. The dedicated backend
rate-limit tests verify this boundary.

### `frontend/`
| Purpose | Command |
|---|---|
| Install | `npm ci` |
| Type check | `npm run typecheck` |
| Lint | `npm run lint` |
| Format check | `npm run format:check` (Prettier) |
| Unit/component tests | `npm run test` (Vitest, single run) |
| Unit/component tests with coverage thresholds (CI) | `npm run test:coverage` (D-082) |
| Build | `npm run build` |
| E2E + axe + layout (needs API on :8000, Vite on :5173, isolated `_test` DB, and temporary creator/reviewer credentials via `E2E_ADMIN_EMAIL` / `E2E_ADMIN_PASSWORD` and `E2E_REVIEWER_EMAIL` / `E2E_REVIEWER_PASSWORD`; CI provisions both with `python -m scripts.provision_e2e_admin`; configured CI browser is Microsoft Edge) | `npm run test:e2e` (Playwright; persists authenticated state and resets demo data before/after the golden flow) |

## 2. Required edge-case matrix (master prompt §12 + plan §15)

| # | Case | Rule IDs | Test location (planned) |
|---|---|---|---|
| 1 | Zero usable stock | Q4, S5 | `tests/unit/test_forecasting.py` |
| 2 | Zero demand (sufficient history) | F6, S1, E4 | `test_demand.py`, `test_forecasting.py`, `test_expiry.py` |
| 3 | Missing / insufficient history (not treated as zero) | F2, F5, F6, S5 | `test_demand.py` |
| 4 | Imputed and duplicate observations | F3, F4 | `test_demand.py` |
| 5 | Inbound before vs after projected stockout; overdue inbound | Q9, Q12, S2 | `test_projection.py`, `test_forecasting.py` |
| 6 | Proposed / approved-not-dispatched inbound not counted | Q10, Q11, PR7 | `test_forecasting.py`, `test_procurement.py` |
| 7 | FEFO across ≥2 batches, no double counting | §6, P4 | `test_projection.py` |
| 8 | Expired batch (incl. expiry date = as_of) | B1, E3 | `test_projection.py`, `test_expiry.py` |
| 9 | Recalled / quarantined / damaged batch excluded everywhere | B5 | `test_expiry.py`, `test_redistribution.py`, integration recall flow |
| 10 | Donor protected-stock breach; no double-subtracted reservations | Q6, Q7, R4.6, R4.10 | `test_redistribution.py` |
| 11 | Batch expires before arrival + receiving buffer | B4, R4.7 | `test_redistribution.py` |
| 12 | Recipient cannot absorb before expiry | R4.9 | `test_redistribution.py` |
| 13 | Late transport → non-preventive / beyond horizon | R4.8, R5 | `test_redistribution.py` |
| 14 | Cold chain unsupported; route missing/unavailable; donor closed | R4.1–R4.4 | `test_redistribution.py` |
| 15 | Medicine presentation mismatch | M3 | `test_redistribution.py::test_unverified_presentation_is_excluded`; `test_api_m7.py::test_create_transfer_rejects_breach_ineligible_and_oversized` |
| 16 | Multi-donor totals never exceed availability | ST1, ST3 | `test_strategy.py::test_multi_donor_totals_never_exceed_any_donor_surplus_or_batch` |
| 17 | Lead time unknown | Q6, S3, PR1 | `test_forecasting.py`, `test_procurement.py` |
| 18 | Supplier pack size + MOQ rounding; no supplier data | PR8 | `test_procurement.py` |
| 19 | Procurement does not double-count stock/inbound; expiry loss added | PR4–PR6 | `test_procurement.py` |
| 20 | Invalid state transitions; repeated transition | T1, PW1 | `tests/integration/test_api_m7.py` (`test_full_lifecycle_quantities_reconcile`, `test_reject_and_cancel_release_everything`, `test_procurement_lifecycle`) |
| 21 | Approval creates reservations exactly once; reject/cancel releases | T3–T5, T8 | `test_api_m7.py` (`test_full_lifecycle_quantities_reconcile`, `test_reject_and_cancel_release_everything`, `test_competing_proposals_second_approval_fails_revalidation`) |
| 22 | Operational access requires an active session and backend permission/scope checks in both data modes; mutations remain simulated and demo-mode-only | D-068, D-070, T3 | `test_auth.py`, `test_api_foundation.py`, `test_workflow_concurrency.py`, frontend workflow E2E |
| 23 | Concurrent approvals cannot over-allocate (real PostgreSQL, two sessions) | T3, T8 | `tests/integration/test_workflow_concurrency.py` |
| 24 | Dispatch/receipt update ledger exactly once; batch identity preserved | T6, T7, I1, I2 | `test_api_m7.py` (`test_full_lifecycle_quantities_reconcile`, `test_receive_increases_existing_batch_and_detects_identity_conflict`, `test_dispatch_rejects_a_reservation_that_no_longer_matches_the_item`) |
| 25 | Scenario deterministic + live inventory unchanged | SC6 | `test_scenario.py`, `tests/integration/test_api_simulations.py` |
| 26 | Missing LLM key → fallback mode, app works | Plan §12.4 | `tests/integration/test_assistant.py` |
| 27 | Assistant cannot call a non-allowlisted/mutating tool; prompt injection | Plan §12 | `test_assistant.py` |
| 28 | Seed reconciles: on_hand = Σ movements, reserved = Σ active reservations | I2, T8 | `tests/integration/test_seed_scenarios.py`, `tests/unit/test_seed_builder.py` |
| 29 | Expiry recommended action per status; transfer boundary `dispatch_handling_days + receiving_buffer_days` agrees with the recipient search | E7, B4, R8 | `tests/unit/test_expiry_actions.py`; `test_api_read.py::test_expiry_rows_carry_the_e7_recommended_action`; `analytics.test.tsx` (Expiry page) |
| 30 | Every module within the size cap | D-084 | `tests/unit/test_module_size.py`; ESLint `max-lines` |

## 3. API integration tests (M3+)
Status codes and schemas for every mounted route; all operational reads and writes in both data
modes require an active session and applicable permission/scope; health and minimal metadata remain
public; signup stays pending until approved; login/session/CSRF/password flows are covered by
`tests/integration/test_auth.py`; session revocation on suspend, deactivate and password reset,
CSRF/Origin rejection and organization-administrator scope (including the D-075 peer-administrator
rule) are covered by `tests/integration/test_account_lifecycle.py`; 403 `DEMO_ACTIONS_DISABLED` for state changes when
`APP_MODE=readonly`; 404 unknown IDs; 422 invalid filters/bodies; error shape conformance;
pagination bounds.

## 4. Frontend tests (M3+)
Loading/empty/error/stale/success states per data page; filters change query params and fetched results; tables render backend values verbatim; forms show associated validation errors; consequential actions require confirmation; assistant shows evidence and provider-unavailable fallback; scenario page shows "simulation only" label; 3D fallback without WebGL; keyboard navigation and accessible names.

## 5. E2E (Playwright, M11) — implemented in `frontend/e2e/`
Planned scenarios and where they are covered:
1. Both data modes: unauthenticated operational requests redirect to login; active administrators
   can sign in and continue to the requested page. Signup requests remain pending until approved.
   The workflow E2E uses separate temporary creator/reviewer identities and synthetic demo data;
   the deployed live-data mode is not exercised by this CI job.
2. Redistribution options from the forecast → create transfer proposal — `golden-flow.spec.ts`.
3. Simulated approve → reservation + audit — `golden-flow.spec.ts` (audit rows asserted on Audit Trail).
4. Dispatch + receive (simulated) → status received — `golden-flow.spec.ts`; ledger effects are asserted in `tests/integration/test_api_m7.py`.
5. Demand-surge scenario on an isolated snapshot → scenario detail — `golden-flow.spec.ts`; "live inventory unchanged" is asserted in `tests/integration/test_api_simulations.py`, not in E2E.
6. Recall/quarantine batches → simulated status update and one-way recall UI — `golden-flow.spec.ts`;
   API usability/transfer assertions remain in `tests/integration/test_api_m7.py` and
   `test_api_m6.py`.
7. Procurement recommendation → simulated proposal, approval, order and receipt — `golden-flow.spec.ts`.
Also: Copilot answers with an honest mode label (rule-based or AI) — `golden-flow.spec.ts`;
axe WCAG 2.2 A/AA scan of 23 routes, failing on a violation of any impact and printing `incomplete`
items for manual review — `accessibility.spec.ts`;
axe scans of the facility, batch, recipient-option, forecast, transfer and proposal detail pages,
of the open batch drawer and of an open decision dialog, plus skip-link focus, drawer focus trapping
and focus return on Escape — `accessibility-states.spec.ts` (D-082);
no Content-Security-Policy violation on 23 routes, with the preview server's policy checked against
`vercel.json` — `csp.spec.ts` (D-077);
no page-level horizontal overflow on 29 routes at 1920×1080, 1600×900, 1366×768, 1024×768,
768×1024 and 390×844 — `layout.spec.ts`.

The latest hosted run for the audited starting HEAD,
[CI 48408059147](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48408059147),
passed all 37 Playwright tests, including the scans and responsive checks above. Earlier interrupted
local attempts and failed hosted runs are historical and do not describe the latest result. The
owner-reported manual accessibility review and hosted smoke test are separate from CI; see
`docs/ACCESSIBILITY_AUDIT.md`.

Since D-077 the suite runs against the production build served by `npm run preview`, which applies
the `vercel.json` headers; CI builds first and then starts the preview server. Locally, set
`MEDIRELAY_API_TARGET` when the API runs on a port other than 8000, and `E2E_BASE_URL` when preview
uses a port other than 5173.

## 5a. Property-based and complexity checks (D-079)
`tests/unit/test_properties.py` uses Hypothesis to check invariants across generated inputs: FEFO
projection unit conservation and per-day demand accounting, the Q1-Q5 quantity partition,
usable-lot rules and FEFO ordering, B5-before-B1 batch checks, transfer truncation, the sliding-window
rate limit and the D-076 client-address resolver. The eval-free JSON Schema validator has unit tests
and a contract test that fails when the OpenAPI document uses an unsupported keyword
(`src/lib/api/json-schema.test.ts`). `src/styles/contrast.test.ts` checks every text, focus,
icon and form-control colour token against the WCAG 2.2 contrast minimums (D-082). Ruff (McCabe)
and ESLint both enforce a complexity limit of 15, with no exceptions (D-083). Backend CI reports
branch coverage and uploads `coverage.xml`; frontend CI enforces the coverage thresholds in
`vite.config.ts`.

## 6. Milestone quality gate
Backend tests, frontend tests, typecheck, lint/format pass; app starts with documented commands; no hard-coded operational metrics; no unhandled console errors; no secrets; size check passes (final release).

## 7. Reproducible analytics benchmark

Run from `backend/` with the project virtual environment:

```powershell
.\.venv\Scripts\python.exe -m scripts.benchmark_analytics --pairs 271 1000 5000 --donors 5 15 30 --repeats 3
.\.venv\Scripts\python.exe -m scripts.benchmark_analytics --pairs 271 1000 --donors 5 --repeats 1 --memory
```

The deterministic database-free run measures stockout forecasting and procurement calculations
at 271, 1,000 and 5,000 synthetic pairs; redistribution and strategy comparison at 5, 15 and 30
donors; and scenario baseline-plus-route-disruption evaluation over each pair profile. Each pair
has 90 observed synthetic consumption days, two batches (one recalled), one active supplier option
and no inbound events. The scenario snapshot uses 15, 44 and 100 facilities respectively and
includes all directed inter-facility routes. Scenario stock is raised to keep the benchmark focused
on snapshot evaluation rather than an artificial shortage cascade.

The optional `--include-api` mode measures read-only dashboard, forecast, procurement, inventory
and expiry endpoints, reporting median/p95 response time (when at least five repeats are used),
response bytes and SQL statements. It
requires `TEST_DATABASE_URL` to point to a local PostgreSQL database whose name ends in `_test`;
the benchmark rejects other hosts/database names and issues GET requests only. Example:

```powershell
$env:TEST_DATABASE_URL = "postgresql+psycopg://127.0.0.1:5433/medirelay_test"
.\.venv\Scripts\python.exe -m scripts.benchmark_analytics --pairs 271 --donors 5 --repeats 3 --include-api
```

`--memory` separately traces Python allocations while constructing and evaluating a scenario
profile. It excludes native allocations, interpreter baseline and OS process RSS. Neither benchmark
defines a service-level target; compare pure calculations only on the same host/runtime. No
database, HTTP-server/network, browser-rendering or production-workload latency is implied by the
pure results.

Recorded pure-engine run (executed 2026-12-09; Windows 11; Python 3.12.5; median of three
runs; working tree based on `249bef92aaa54d011a4456835b019dd4ebfaf054`, with uncommitted
changes):

| Pairs | Facilities / medicines | Forecast median | Forecast pairs/s | Procurement median | Procurement pairs/s | Scenario median |
|---:|---:|---:|---:|---:|---:|---:|
| 271 | 15 / 19 | 0.1871 s | 1,448.42 | 0.2642 s | 1,025.74 | 1.9728 s |
| 1,000 | 44 / 23 | 0.3614 s | 2,767.02 | 0.4282 s | 2,335.36 | 8.0624 s |
| 5,000 | 100 / 50 | 1.1791 s | 4,240.52 | 1.8306 s | 2,731.34 | 75.5705 s |

| Donors | Redistribution median | Strategy-comparison median |
|---:|---:|---:|
| 5 | 0.0086 s | 0.0148 s |
| 15 | 0.0217 s | 0.0458 s |
| 30 | 0.0453 s | 0.0688 s |

Separate one-repeat traced-memory run (executed 2026-12-09 on the same host/runtime): scenario
profile peak was 2.97 MiB for 271 pairs and 10.76 MiB for 1,000 pairs. This is Python traced
allocation, not process RSS.
The optional API benchmark was run on 2026-12-09 against the disposable local
`medirelay_test` database. Dashboard latency dropped from 2.1387 s to 1.2852 s median and SQL
statements from 25 to 15 in the directly comparable no-warm-up five-repeat run. Full final API
and frontend measurements are in `docs/PERFORMANCE_BASELINE.md`; these remain local synthetic
benchmarks, not production capacity claims.

Historical dashboard follow-up (2026-12-09; `main` at `34c6526` with uncommitted changes): on the same
`medirelay_test` dataset, a five-sample interleaved comparison measured median 2.4582 s before vs
1.2028 s after selected-column loading and procurement forecast reuse. Both paths executed 15 SQL
statements and returned identical 20,985-byte responses. The complete backend suite after these
changes passed 503 tests in 497.72 seconds; details and per-endpoint results are in
`docs/PERFORMANCE_BASELINE.md`.

## 8. Historical modularization verification (2026-12-09)

After the seed, scenario, redistribution, procurement workflow and simulation refactors:

- Seed unit/integration suites passed and the canonical seed digest remained
  `5c186dd854c46fe2e6fe71e49dfc7a7922f3f558a2e0255ec74e620bbef4fe3f`.
- The complete backend suite passed 502 tests against the isolated `_test` database.
- Backend Ruff, Ruff format, Mypy and OpenAPI freshness passed.
- Frontend typecheck, ESLint, Prettier, 166 Vitest tests and production build passed.
- Playwright passed 28 tests, including 17 axe scans and six responsive viewport checks.

The above modularization results are historical and predate the current `e816709` verification.
The local E2E attempt at that point was stopped before a final result; the later hosted run
48408059147 passed all 37 Playwright tests, as recorded above.
