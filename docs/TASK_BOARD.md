# MediRelay Sentinel — Task Board

Status: `done` · `in_progress` · `ready` (contracts frozen, can start) · `blocked` · `planned`.
Model/effort per `docs/MODEL_USAGE_PLAYBOOK.md`. Default: lead + at most one worker.

## Milestones

| ID | Milestone | Owner | Status | Depends on | Acceptance (summary) | Blockers |
|---|---|---|---|---|---|---|
| M0 | Audit + project lock | Lead | done | — | Contracts documented and committed on `main`; no workers started | — |
| M1 | Full-stack foundation | Lead | done | M0 | FE + BE start; Postgres reachable; `/health` ok; lint/type/test commands run; no secret needed | Docker Desktop must be running |
| M2 | Schema, migrations, deterministic seed | Lead | done | M1 | Seed idempotent, reconciles (I2, T8), all 10 scenarios present, tests pin outcomes | — |
| M3 | Read APIs + no-login app shell, facilities, inventory pages (auth removed by D-044) | Lead (API) + Worker B (UI) | done | M2 | UI values from API; filters/pagination; opens without login; keyboard/responsive | — |
| M4 | Demand + projection + stockout forecast | Worker A (algorithms) → Lead (API) → Worker B (UI) | done (API + Stockout Forecasts list/detail UI) | M1 (algorithms), M3 (API/UI) | F/§6/S rules tested; no invalid dates; inbound dated; proposed not counted | — |
| M5 | Expiry / FEFO + dashboard summary (+ batch status change in M7) | Worker A → Lead → Worker B | done for read side (Expiry + Overview UI); batch status change moves to M7 | M4 | No double counting; ineligible never transferable; residual-based risk | — |
| M6 | Redistribution + strategies baseline + procurement | backend-worker → Lead → frontend-worker | done (engines, `/redistribution/optimise`, Redistribution + Procurement UI) | M4, M5 | R/ST/PR rules tested; donor never below protected; late ≠ preventive | — |
| M7 | Transfer + procurement workflow, approvals, audit | Lead (High) | done (workflow, reservations, audit, demo reset; concurrency test on PostgreSQL) | M6 | Transactions + row locks; concurrency test on Postgres; audit per transition | — |
| M8 | Network overview + Digital Twin (2D first, lazy 3D) | Lead (API) + Worker C (UI) | done (network API, lazy 3D twin + 2D fallback; D-051 deps) | M7 | Nodes/routes from API; WebGL fallback; assets within budget | 3D deps need lead approval |
| M9 | Crisis simulator | Worker A (engine) + Lead (API) + Worker C (UI) | done (isolated snapshots; live-ledger fingerprint tests) | M6, M8 | Deterministic; live tables unchanged; conversion revalidates | — |
| M10 | AI Copilot + deterministic fallback | Lead (single session) | done (D-056/D-057; rule-based fallback without a key) | M6–M9 stable | Allowlisted tools; no mutation; works without key | Provider choice (Q-2) |
| M11 | Hardening: E2E, a11y, security review | Lead + read-only reviewer | done for E2E golden flow, axe scan and six-viewport layout gate; separate security review not run | M10 | All P0 flows E2E; no critical findings open | — |
| M12 | Submission freeze | Lead | in_progress (remote has only `main`, 2.28 MB tracked; pushing is the user's step) | M11 | Remote has only `main`; < 10 MB; clean clone works | GitHub repo (Q-1) |

## Wave 1 tickets (start after M1 is committed)

Status: **WA-1 done** (266799c). **WA-2 done** (expiry engine, cd8dfc6). **WA-R1 done** (rounding-dust fix, 9492ca0). **WB-1 done** (facilities/inventory pages, e8cc1e3). WA-3/WA-4 folded into the backend-worker M6 ticket (Wave 4).

Worker A tickets are pure-function work against `DOMAIN_RULES.md`; they need only `algorithms/types.py` (created by the lead in M1) and the test runner. They can run in parallel with the lead's M2 (different files).

| Ticket | Owner | Model/effort | Allowed files | Rules | Acceptance |
|---|---|---|---|---|---|
| WA-1 | Worker A | Sonnet / High | `backend/app/algorithms/{inventory,demand,projection,forecasting}.py`, `backend/tests/unit/test_{inventory,demand,projection,forecasting}.py` | B1–B3, Q1–Q5, Q9–Q12, F1–F8, §6, S1–S6, L1 | Edge cases 1–8, 17 of TEST_PLAN; `pytest tests/unit` exit 0; ruff + mypy clean |
| WA-2 | Worker A | Sonnet / High | `algorithms/expiry.py`, `tests/unit/test_expiry.py` | E1–E6 | Cases 2, 7–9 |
| WA-3 | Worker A | Sonnet / High | `algorithms/redistribution.py`, `tests/unit/test_redistribution.py` | R1–R8, B4 | Cases 9–14 |
| WA-4 | Worker A | Sonnet / High | `algorithms/procurement.py`, `algorithms/strategies.py`, tests | PR1–PR10, ST1–ST3 | Cases 6, 16–19 |

Worker A must not edit `algorithms/{types,enums}.py`, `core/policy.py`, schemas, models, migrations or manifests — send a change request instead. Result types for WA-2…WA-4 are added to `algorithms/types.py` by the lead before each ticket starts.

## File ownership map (lead + one worker)

| Path | Owner |
|---|---|
| `CLAUDE.md`, `README.md`, `docs/**`, `prompts/**`, `scripts/**`, root config (`.gitignore`, `.env.example`, `docker-compose.yml`) | Lead |
| `backend/requirements*.txt`, `backend/pyproject.toml`, `backend/alembic/**`, `backend/app/{main.py,core/**,db/**,models/**,schemas/**,repositories/**,api/**}` | Lead |
| `backend/app/algorithms/{types,enums}.py` | Lead |
| `backend/app/algorithms/<assigned>.py` + matching `backend/tests/unit/test_<assigned>.py` | Worker A (per ticket) |
| `backend/app/services/**`, `backend/tests/integration/**` | Lead (may assign a single service file per ticket) |
| `frontend/package.json`, lockfile, `vite.config.ts`, `tsconfig*.json`, `src/app/**`, `src/components/{ui,layout}/**`, `src/types/api.ts`, `src/lib/**`, `src/styles/**` | Lead |
| `frontend/src/features/<assigned>/**`, `frontend/src/components/common/<assigned>` (when ticketed) | Worker B (per ticket) |
| `frontend/src/features/{digital-twin,crisis-lab}/**` | Worker C (later wave) |
