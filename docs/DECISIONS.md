# MediRelay Sentinel — Decisions Log

Format: ID · date · status · decision · rationale. Contract changes after the M0 freeze must be added here before code changes.

## Accepted (M0, 2026-12-07)

| ID | Decision | Rationale |
|---|---|---|
| D-001 | Project lives at `personal projects/medirelay-sentinel`, new git repo on `main`. **No remote yet.** | User request. The public GitHub repo must be created by the user (`gh` CLI not installed); nothing is pushed without explicit approval. |
| D-002 | Frontend uses a feature-folder layout `frontend/src/features/<feature>/` (plan §5 lists `components/<domain>` + `pages/`). | Matches the playbook ownership map (`frontend/src/features/**`) so workers own whole folders. |
| D-003 | Backend tests live in `backend/tests/{unit,integration}` (plan §5 shows `app/tests`). | Matches the playbook (`backend/tests/unit/**`); keeps tests out of the shipped package. |
| D-004 | One injected `Clock`; demo/test business date fixed by `APP_BUSINESS_DATE=2026-12-07`; seed dates are relative to it. | Deterministic numbers for tests, demos and evaluators regardless of the real date. |
| D-005 | A batch is unusable on its `expires_on` date (`expires_on <= d` ⇒ expired). | Conservative; matches plan §3.3 "expiry date is after the relevant use/arrival date". |
| D-006 | `usable_available = usable − reserved`; `protected` is demand-only; donor surplus subtracts reservations exactly once. | Plan §3.2/§7.5 require no double subtraction and one convention across dashboard and forecast. |
| D-007 | One FEFO projection engine (§6 of DOMAIN_RULES) feeds forecast, expiry, redistribution, procurement, scenarios. Recipient gap = Σ projected unmet demand over the horizon. | Single source of truth; handles inbound timing and expiry losses the simple formula misses (late inbound would otherwise hide a gap). |
| D-008 | Qualifying inbound = shipments `confirmed`/`delayed` (current expected date) + `dispatched_simulated` transfers; overdue excluded with warning. | Plan §7.2/§8.1; demo scenario 5 needs delayed shipments to shift risk. |
| D-009 | Add `transport_routes` table (transit days, cold-chain capability, status, synthetic distance) and `inventory_movements` ledger. Add `facilities.has_cold_chain_storage`. | Plan requires transport/storage checks and a reconcilable ledger but §6.1 has no table for them. |
| D-010 | `dispatch_handling_days = 1` added to transit time for arrival estimates. | Approval-to-dispatch is not instantaneous; documented policy, not an invented route fact. |
| D-011 | Separation of duties: the creator of a transfer/procurement proposal cannot approve or reject it. | Security rubric; prevents one account from both proposing and approving. |
| D-012 | Auth = HS256 JWT bearer (60 min) in `Authorization` header, kept in memory + `sessionStorage`; no logout endpoint. | Simple, standard; dev proxy avoids cross-origin cookies. Trade-off (XSS exposure of token) documented in limitations. |
| D-013 | PostgreSQL 17 in Docker on host port **5433**. | A local Windows `postgres.exe` service already listens on 5432. |
| D-014 | No pandas/numpy, scikit-learn or OR-Tools in P0. Algorithms are pure Python + `Decimal`. Revisit OR-Tools only after the M6 deterministic baseline passes. | Dependency restraint; dataset is small; exact deterministic arithmetic is easier to test. |
| D-015 | TypeScript pinned to the newest 6.0.x (not 7.x). | `typescript-eslint@8.74` peer range is `<6.1.0`; plan requires compatible, stable versions. |
| D-016 | Python deps pinned with `==` in `requirements.txt` / `requirements-dev.txt`; `pyproject.toml` holds tool config. | No `uv`/Poetry installed; pip + pins is reproducible and simple. |
| D-017 | Units are never summed across different medicines (C8). Dashboard KPIs are counts. | Summing tablets and vials is meaningless and misleading. |
| D-018 | API additions beyond plan §9.2: `POST /transfers/{id}/cancel`, `GET /procurement/proposals[/{id}]`, `POST /procurement/{id}/cancel|order-simulated|receive-simulated`, `POST /inventory/batches/{id}/status`, `GET /redistribution/recipient-options`, `GET /simulations`, `POST /simulations/{id}/proposals`, `GET /assistant/status`. | Needed by the plan's own state machines (§8), demo scenario 8 (recall), expiry→recipient links (§10.5) and scenario conversion (§7.8). |
| D-019 | `draft` transfer status kept in the enum but not produced by the P0 API. | Plan state machine lists it; creation goes straight to `proposed`. |
| D-020 | Imputed consumption is excluded from ADC by default. | Plan §7.1 distinguishes observed/imputed; conservative default, configurable. |
| D-021 | Vite dev server proxies `/api` and `/health` to `localhost:8000`; backend CORS allowlist still configured from `CORS_ORIGINS`. | Same-origin in dev; no wildcard CORS. |
| D-022 | Integration and concurrency tests run on real PostgreSQL (`medirelay_test` DB); SQLite is not used. | Row locks (`FOR UPDATE`) and check constraints must be tested on the real engine. |
| D-023 | Parallel workers use the Claude desktop app's worktree sessions (the `claude` CLI is not on PATH in this shell). Worker branches stay local and are deleted after integration. | Playbook §3; remote keeps only `main`. |
| D-024 | Size/asset policy: repo < 10 MB; no single committed file > 500 KB without lead approval; no node_modules, venvs, builds, coverage, DB dumps, videos, model weights or full asset packs. Enforced by `scripts/verify_submission.sh`. | Hackathon constraint. |
| D-025 | Forecasts are computed on request in P0 (no `forecasts` cache); the table is reserved for P1 backtesting results. | Avoids stale-cache invalidation bugs; dataset is small. |
| D-026 | Demo user password comes from `DEMO_USER_PASSWORD` in `.env` (placeholder in `.env.example`); seed refuses to run unless `DEMO_MODE=true`. | No real/default production password shipped (plan §13.3). |

## Accepted (M1, 2026-12-07)

| ID | Decision | Rationale |
|---|---|---|
| D-027 | Contract addition: `GET /api/v1/meta` returns `business_date_fixed: boolean` (true when `APP_BUSINESS_DATE` pins the clock). | The UI must label a fixed demo date honestly instead of implying it is today's date. |
| D-028 | All local URLs use `127.0.0.1`, not `localhost` (DB URLs, Vite proxy target). Alembic and the app set a connect timeout. | On this machine `localhost` resolves to `::1` first; Docker publishes 5433 on IPv4 only, so connects hung with no timeout. |
| D-029 | Dev dependency `httpx2==2.18.0` replaces `httpx`. | Starlette 1.x `TestClient` prefers `httpx2` and warns on `httpx`; same maintainers, test-only. |
| D-030 | `jsdom` pinned to 28.1.0 and `react-router` to 7.18.7 (not the newest majors). | jsdom 31 / react-router 8 require Node ≥ 22.22; local Node is 22.13.0 (`npm` reported EBADENGINE). Revisit if Node is upgraded. |
| D-031 | `Policy` (the §19 defaults dataclass) lives in `algorithms/types.py`; `core/policy.py` holds `DEFAULT_POLICY`, the public serialiser and the FastAPI dependency. Domain enums and `ReasonCode` live in `algorithms/enums.py`. | Algorithms must import only stdlib + `algorithms/{types,enums}.py`; defining Policy in `core/` would make pure code depend on the web layer. |
| D-032 | `core/features.py` is the single registry of implemented algorithm versions and supported scenario types; `/meta` reports only what is registered (empty in M1). | Prevents advertising unbuilt features ("do not invent"). Each milestone registers its algorithm when it ships with tests. |
| D-033 | Vitest uses `restoreMocks` + `unstubGlobals`; component tests stub `fetch` instead of adding MSW. | No extra dependency; per-test isolation. |

## Open questions

| ID | Question | Safe default until answered |
|---|---|---|
| Q-1 | Public GitHub repository name/visibility. | Local only; user creates the repo; lead verifies `git ls-remote --heads origin` shows only `main` before submission. |
| Q-2 | LLM provider for the Copilot (M10). | Deterministic fallback first; provider adapter decided at M10 (server-side key only). |
| Q-3 | Do organisers count local worktree branches against the one-branch rule? | Treat as local-only machinery; delete after integration. If they do count, run workers sequentially on `main`. |
| Q-4 | Project sits inside OneDrive; `node_modules`/`.venv` will be synced. | Accept for now; if sync causes file-lock errors during installs, pause OneDrive sync or move the repo outside OneDrive. |

## Process note
- M0 and M1 were executed in a session running **Opus 5.5** (the user's session model). The playbook defaults the lead to Sonnet; switch with the app's model picker if following the playbook strictly.
