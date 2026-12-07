# MediRelay Sentinel — Verified Project State

Maintained by the lead. "Verified" means the command or check below actually ran on `main`;
anything else is marked as in progress or missing. Business date for all demo data: 2026-12-07.

_Last updated: 2026-12-07, after the M8 network API (commit `61b6800`)._

## Baseline evidence on `main`

| Check | Command (from) | Result |
|---|---|---|
| Backend tests | `.venv/Scripts/python -m pytest -q` (`backend/`) | 341 passed |
| Backend lint / format / types | `ruff check .` · `ruff format --check .` · `mypy app` | clean |
| Frontend types / lint / format | `npm run typecheck` · `npm run lint` · `npm run format:check` (`frontend/`) | clean |
| Frontend tests | `npm run test` | 47 passed |
| Frontend build | `npm run build` | succeeds |
| Repository checks | `bash scripts/verify_submission.sh` | ~1.1 MB tracked, local branch `main` only, no secrets; no remote configured yet |
| Browser smoke test | `/`, `/overview`, `/forecasts`, forecast detail, `/expiry` against the live API | loads with no login; real API values |

## Feature status

| Area | Status | Evidence / notes |
|---|---|---|
| No-login boundary (D-044) | Verified | users/roles dropped by migration `0003_remove_auth`; `/api/v1/auth/*` → 404; demo guard → 403 `DEMO_ACTIONS_DISABLED` in readonly mode |
| Schema + deterministic seed | Verified | 132 facility×medicine pairs, 11 critical, pinned scenario tests |
| Forecast engine (WA-1) + API | Verified | `/forecasts/stockout`, detail; edge cases in `tests/unit/test_forecasting.py`, `test_projection.py`, `test_demand.py` |
| Expiry/FEFO engine (WA-2, WA-R1) + API | Verified | `/expiry/risks`; residual-based risk; rounding fix D-046 |
| Dashboard summary | Verified | `/dashboard/summary`; counts only, never cross-medicine unit sums |
| Redistribution options + recipient options | Verified (API) | `/redistribution/options`, `/redistribution/recipient-options`; D-047 |
| Procurement recommendations | Verified (API) | `/procurement/recommendations`; D-048 |
| Network overview (Digital Twin data) | Verified (API) | `/network/overview`; schematic layout, labelled synthetic |
| Overview, Facilities, Inventory, Forecasts, Expiry pages | Verified | Vitest + browser smoke test |
| Redistribution + Procurement pages (M6 UI) | In progress | frontend-worker, wave 5 |
| Transfer / procurement workflow, batch status, audit log, demo reset (M7) | In progress | backend-worker, wave 5 |
| Strategy comparison (`/redistribution/optimise`) | Missing | wave 6 |
| Demand anomaly detection + forecast backtest (MAE/WAPE) | Missing | wave 6 |
| Resource-equity view | Missing | wave 6 |
| Approvals / Activity & Audit pages | Missing | wave 6 |
| Crisis Simulator (engine, API, UI) | Missing | wave 7/8 |
| 3D Digital Twin + 2D fallback | Missing | wave 7 |
| AI Copilot (tools + deterministic fallback) | Missing | wave 8 |
| Playwright golden flow + axe scan | Missing | final phase |

## Known blockers / risks
- Docker Desktop must be running for PostgreSQL (host port 5433).
- Integration tests share one test database; mutating test modules must reseed before and after.
- No GitHub remote yet; the user creates it and approves the push (never automatic).
