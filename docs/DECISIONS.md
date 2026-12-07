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

## Accepted (M2, 2026-12-07)

| ID | Decision | Rationale |
|---|---|---|
| D-034 | `inventory_batches.storage_condition_status` and `consumption_records.source_type` are informational free text (seed: `within_range`, `synthetic_seed`); no rule reads them. The `forecasts` cache table is not created in P0 (D-025). | Plan §6.1 lists the columns without an enum; adding enums not in DOMAIN_RULES §1 would change the frozen contract. |
| D-035 | Seed corrections to SEED_DATA_SPEC §2 (indicative state): the unavailable route is **NV-DH02 → NV-CHC05** (not DH03 → CHC05, which scenario 2 needs as a feasible donor route); routes exist between **all** facilities incl. the temporarily closed NV-PHC06; NV-PHC06 **has** cold storage (it holds insulin in scenario 6). | The spec's route line contradicted scenario 2's expected outcome; closed-facility routes keep the rejection reason specific (`DONOR_CLOSED_OR_INACTIVE`). |
| D-036 | `argon2-cffi==25.1.0` added in M2 (demo user password hashes, Argon2id). PyJWT arrives with auth in M3. | Seeded users need real hashes; planned dependency per ARCHITECTURE §1. |
| D-037 | Defence in depth in the schema: audit logs are append-only via a trigger rejecting UPDATE/DELETE; `CHECK (reviewed_by <> created_by)` on transfer and procurement proposals; `CHECK ((status = 'active') = (released_at IS NULL))` on reservations. | I5 and separation of duties (D-011) hold even if application code is wrong. TRUNCATE (demo re-seed) is still allowed. |
| D-038 | Seed IDs are UUIDv5 of stable keys; opening balances are dated D−30 and equal current on-hand plus any later dispatches; consumption history is **not** posted as per-batch ledger movements. | Stable IDs across re-seeds (demo links, E2E); ledger reconciles (I2) without inventing batch-level consumption allocation. Documented as a limitation. |
| D-039 | `app/repositories/analytics_inputs.py` (bulk DB → algorithm inputs) landed in M2 so seed outcomes are pinned against the real WA-1 engine. Seed history proposals carry `algorithm_version = "seed-history-1.0"` and evidence stating they were not engine-produced. | Pins scenario outcomes early; honest provenance for synthetic history. |

## Accepted (M3, 2026-12-07)

| ID | Decision | Rationale |
|---|---|---|
| D-040 | Contract amendment (API_CONTRACT §3.6): `BatchRow.storage_condition_status` and `source_reference` are `string \| null`, matching the nullable M2 columns. | Received/imported batches may lack these informational fields; returning `""` would invent data. |
| D-041 | `PyJWT==2.15.1` added for HS256 access tokens (iss/aud/exp/iat/sub/role required; `alg` pinned). Production refuses to start without a JWT secret of ≥32 chars that is not the `.env.example` placeholder; dev/test without a secret uses an ephemeral per-process secret with a warning. | Planned dependency (ARCHITECTURE §1, D-012); fails closed in production. |
| D-042 | Login rate limiting is an in-memory sliding window per (lower-cased email, client IP): 5 failures / 300 s → 429 `RATE_LIMITED`, reset on success. Unknown emails spend an Argon2 verify against a dummy hash. | Meets API_CONTRACT §3.2 without new infrastructure; resets on restart and is per-process (documented limitation). |
| D-043 | Read-API scope: pharmacist list endpoints silently filter to their facility; explicit other-facility IDs (path or `facility_id` query) return 403 `FACILITY_SCOPE_VIOLATION`; absent records 404 first. Medicines are a shared catalogue readable by every role. Facility `risk_counts` is `null` for a facility with no stock/consumption pairs. | Implements the §2 matrix footnote; avoids reporting zero risk where nothing was assessed. |

## Accepted (v4 no-login correction, 2026-12-07)

| ID | Decision | Rationale |
|---|---|---|
| D-044 | **No login (v4 spec).** Removed: auth endpoints, JWT (PyJWT), password hashing (argon2-cffi), login rate limiting, role/permission matrix, facility-scoped identity, `users`/`roles` tables and every user foreign key. Forward migration `0003_remove_auth` (0002 stays as history). Attribution is static demo metadata: `audit_logs.actor_type/actor_label`, proposals `created_source/reviewed_by_label`, `inventory_movements.actor_label`, `scenario_runs.created_source`. `APP_MODE=demo\|readonly` replaces `DEMO_MODE`; state-changing routes use the `DemoActions` dependency → 403 `DEMO_ACTIONS_DISABLED` outside demo. Supersedes D-012, D-036 (argon2 part), D-041, D-042, D-043 and the role parts of DOMAIN_RULES T3–T7, PW2–PW5, I4. | User switched to the v4 no-login spec (IMPLEMENTATION_PLAN §13, §19). The app is a public synthetic demo; approvals are simulated operator actions, not identity-authorised. |
| D-045 | Recalled → available is not allowed at all (was admin-only). Identity-based separation of duties is replaced by explicit confirmation + server revalidation. | Without identities there is no admin; refusing un-recall is the safe default. |
| D-046 | Worker A review (WA-R1) fix: the projection engine uses a 1e-12 tolerance for Decimal rounding dust and expiry floors units after quantising to 1e-9, so a rounded ADC cannot report a stockout one day early. | Off-by-one at exact cover boundaries (S2) found and regression-tested. |
| D-047 | M6 redistribution interpretations (no frozen rule changed): absorbable units (R4.9) = recipient projection with the candidate lot at its real expiry over a horizon ending at `expires_on − receiving_buffer_days`, floored; donor safety (R4.10) compares unmet units over `lead + buffer` days with the donor's confirmed inbound; `units_rescued_from_expiry` = donor baseline residual − post-transfer residual over `max(H, expiry window)` days; unknown protected stock ⇒ surplus 0 (no transfer); rejected candidates report every failing code with `transfer_quantity` 0; R8 evaluates every other facility as a recipient. | DOMAIN_RULES §10 leaves these horizons/orderings open; chosen to be conservative and are pinned by `tests/integration/test_api_m6.py`. |
| D-048 | M6 procurement interpretations: `estimated_arrival_date` = D + lead time whenever lead time is known (also for `not_computable`); `LEAD_TIME_UNKNOWN`/`SUPPLIER_PACK_DATA_UNAVAILABLE` are warnings, `PACK_ROUNDING_APPLIED`/`MOQ_APPLIED`/`PROCUREMENT_CANNOT_ARRIVE_BEFORE_STOCKOUT` are reason codes; list order `order_recommended`, `not_computable`, `no_order_needed`, then soonest stockout, then codes. Data quality is surfaced via `meta` (no new response field). | API_CONTRACT §3.12 defines no order and no data-quality field; avoids a contract change. |
| D-049 | Demo reset endpoint `POST /api/v1/demo/reset` with a typed confirmation string, demo mode only, single transaction reseed, audited as `DEMO_DATA_RESET`. | Plan §10/§12 requires a confirmed reset control; API_CONTRACT had the audit action but no route. |
| D-050 | `docs/IMPLEMENTATION_PLAN_FINAL.md` (user-supplied Final plan) governs scope, UI, 3D and evidence requirements; `docs/IMPLEMENTATION_PLAN.md` (v4) and `DOMAIN_RULES.md` remain the detailed rule/contract source where the Final plan is silent. The Copilot-Free plans' tool-specific sections do not apply to this Claude session, and the Clean-Start plan targets a different empty folder; their product requirements (anomaly view, resource-equity view, axe scan, Activity page, 3D quality bar) are adopted. Final-plan doc names map to existing files: DECISION_LOG → `DECISIONS.md`, endpoint names follow `API_CONTRACT.md` (e.g. `/redistribution/optimise`, `/transfers/{id}/approve`, `/audit-logs`). | Preserve verified work, avoid duplicate contracts, follow the user's latest instructions. |
| D-051 | Frontend dependencies approved (exact versions): `recharts` 3.11.3 (2D charts), `lucide-react` 1.88.0 (icons), `three` 0.187.0 + `@react-three/fiber` 9.8.2 + `@react-three/drei` 10.7.9 (Digital Twin, lazy-loaded route only), dev: `@types/three`, `@playwright/test` 1.65.2 + `@axe-core/playwright` 4.14.1 (E2E + accessibility; runs against the locally installed Microsoft Edge channel, no browser download). 3D uses procedural geometry only — no GLB/texture assets committed. | Required by Final plan §4.1/§10/§13; `npm audit --omit=dev` reported 0 vulnerabilities after install. |
| D-052 | Added DOMAIN_RULES §20 anomalies (robust MAD z-score ≥ 3.5, observed days only), §21 rolling-origin backtest (8 weekly origins, 7-day horizon, MAE/WAPE for weighted vs single-window ADC), §22 resource-equity diagnostic (counts only, never affects feasibility/ranking); API_CONTRACT §3.9 refined (`deviation_pct` nullable, stockout-date impact) and §3.9a/§3.9b added; new algorithm versions and reason codes; SEED_DATA_SPEC §4 adds four sum-preserving spike/drop pairs so the anomaly view has deterministic content without changing any forecast. | Final/Copilot-v2 plans require anomaly, backtest (MAE/WAPE) and equity views; transparent statistics first, no ML, no clinical inference. |

## Open questions

| ID | Question | Safe default until answered |
|---|---|---|
| Q-1 | Public GitHub repository name/visibility. | Local only; user creates the repo; lead verifies `git ls-remote --heads origin` shows only `main` before submission. |
| Q-2 | LLM provider for the Copilot (M10). | Deterministic fallback first; provider adapter decided at M10 (server-side key only). |
| Q-3 | Do organisers count local worktree branches against the one-branch rule? | Treat as local-only machinery; delete after integration. If they do count, run workers sequentially on `main`. |
| Q-4 | Project sits inside OneDrive; `node_modules`/`.venv` will be synced. | Accept for now; if sync causes file-lock errors during installs, pause OneDrive sync or move the repo outside OneDrive. |

## Process note
- M0–M2 were executed in a session running **Opus 5.5** (the user's session model). The playbook defaults the lead to Sonnet; switch with the app's model picker if following the playbook strictly. Worker A (WA-1) ran on Sonnet in an isolated worktree, per the playbook.
