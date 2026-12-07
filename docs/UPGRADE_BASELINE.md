# Upgrade baseline (U0)

Baseline for `docs/MediRelay_Sentinel_Existing_Website_Upgrade_Plan.md`, captured on 2026-12-08 at
commit `da875e8` (before any upgrade code change).

## Gates at baseline

| Check | Command | Result |
|---|---|---|
| Backend lint | `.venv/Scripts/python -m ruff check .` | All checks passed |
| Backend format | `.venv/Scripts/python -m ruff format --check .` | 132 files already formatted |
| Backend types | `.venv/Scripts/python -m mypy app` | no issues in 95 source files |
| Backend tests | `.venv/Scripts/python -m pytest -q` | 473 passed |
| Frontend types/lint | `npm run typecheck` · `npm run lint` | clean |
| Frontend tests | `npx vitest run` | 16 files, 123 tests passed |
| Frontend build | `npm run build` | built; TwinScene lazy chunk ~1.04 MB |

## Route → API map

| Route | Page | APIs |
|---|---|---|
| `/overview` | Overview | `GET /dashboard/summary` (`facility_id`, `region`) |
| `/digital-twin` | Digital Twin (2D + lazy 3D) | `GET /network/overview` |
| `/facilities`, `/facilities/:id` | Facilities | `GET /facilities`, `/facilities/{id}`, `/facilities/{id}/inventory-summary` |
| `/inventory`, `/inventory/batches/:id` | Inventory | `GET /inventory`, `/inventory/batches/{id}`, `POST …/status` |
| `/forecasts`, `/forecasts/:f/:m` | Stockout Forecasts | `GET /forecasts/stockout`, `/forecasts/stockout/{f}/{m}` |
| `/forecasts/accuracy` | Forecast Accuracy | `GET /forecasts/backtest` |
| `/anomalies` | Demand Anomalies | `GET /anomalies` |
| `/expiry` | Expiry Intelligence | `GET /expiry/risks` |
| `/redistribution`, `/redistribution/batch/:id` | Redistribution | `GET /redistribution/options`, `/recipient-options`, `POST /redistribution/optimise` |
| `/procurement`, `/procurement/proposals[/:id]` | Procurement | `GET /procurement/recommendations`, `/procurement/proposals`, `POST` actions |
| `/equity` | Resource Equity | `GET /network/equity` |
| `/simulations`, `/simulations/:id` | Crisis Lab | `GET/POST /simulations…` |
| `/copilot` | AI Copilot | `GET /assistant/status`, `POST /assistant/chat` |
| `/transfers`, `/transfers/:id` | Approvals | `GET /transfers…`, `POST` actions |
| `/activity` | Audit Trail | `GET /audit-logs` |
| `/system` | System Status | `GET /health`, `GET /meta` |

## Horizontal overflow audit (document `scrollWidth` vs `clientWidth`)

Measured for 17 routes at 1366, 1024 and 390 px with same-origin iframes.

| Route | 1366 | 1024 | 390 | Root cause |
|---|---|---|---|---|
| `/procurement` | 1466 > 1351 | 1466 > 1014 | 1218 > 380 | Visually-hidden (`sr-only`, `position:absolute`) text inside the table escaped its `overflow-x-auto` wrapper because no ancestor was positioned, so it was laid out at the table's full scroll width. |
| `/activity` | ok | 1102 > 1014 | 854 > 380 | Same `sr-only` escape inside the audit table. |
| `/inventory`, `/forecasts/accuracy`, `/anomalies`, `/redistribution`, `/procurement` | ok | ok | 442 > 380 | `<select>` sized to its longest medicine option inside a label with intrinsic width. |
| all other routes | ok | ok | ok | — |

Fix (U1): table scroll wrappers are `relative` (contain positioned children) with
`overscroll-x-contain`; filter labels are `min-w-0 max-w-full` and fields `max-w-full`. After the
fix every audited route has `scrollWidth == clientWidth` at all three widths. No `overflow-x:
hidden` was added to `body`.
