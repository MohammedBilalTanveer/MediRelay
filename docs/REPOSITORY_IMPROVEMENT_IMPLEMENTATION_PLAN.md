# Repository Improvement Implementation Plan

_Created 2026-12-10 from [ENGINEERING_AUDIT_REPORT.md](./ENGINEERING_AUDIT_REPORT.md). Work is
executed sequentially in one session on the local `quality-hardening` branch. Nothing is pushed
or deployed. Each item lists its finding ID, the change, the proof required and the rollback
boundary._

Rules applied to every item: read before editing; preserve API field names, reason codes, enums
and generated contracts unless a decision record says otherwise; run the relevant tests after each
slice; never weaken an existing assertion; record exact commands and results.

## Priority 1 — Code quality (behaviour-preserving)

| # | Finding | Change | Proof |
|---|---|---|---|
| 1.1 | C1 | Split `evaluate_candidate` into named pure stages (compatibility, donor protection, batch eligibility, allocation, rejected/feasible assembly). Reason-code order is part of the output and must not change. | `tests/unit/test_redistribution.py`, `test_strategy.py`, seed-scenario integration tests; McCabe below 10 for every new function. |
| 1.2 | C2 | Replace the nested closures in `compare_strategies` with module-level helpers over a frozen context; remove the `type: ignore` and the `assert` via one typed `_arrival_date()` guard. | `test_strategy.py`, `test_api_optimise.py`. |
| 1.3 | C3, P1 | Add pure `algorithms/transfer_checks.py` (batch-status reason mapping and per-item checks) used by `validate_transfer` and dispatch. Dispatch also verifies reservation quantity and batch reserved units. | New unit tests for each check, an integration regression for a tampered reservation, and the existing transfer workflow and concurrency tests. |
| 1.4 | C4 | Admin service: injected clock, a shared membership-revocation helper, named status/role constants, and an assignment-validation split. | `test_auth.py` and the new admin integration tests. |
| 1.5 | C5, C6 | Split `AdminUsersPage` into a pure request builder, accounts table, access form, membership panel and lifecycle actions. Lifecycle actions use `ConfirmDialog` with their own reason. | Updated and new Vitest component tests; ESLint complexity below 15 per component. |
| 1.6 | C8 | Add a Ruff `C901` gate at a measured threshold, with documented, justified exceptions only. | `ruff check .` passes. |

## Priority 2 — Correctness and testing

| # | Finding | Change | Proof |
|---|---|---|---|
| 2.1 | S7 | Integration tests: suspension, deactivation and password reset end sessions; CSRF mismatch and an untrusted Origin are rejected on a live session; organization-admin scope and peer-admin protection. | New tests pass; they fail against the pre-change code where a defect existed. |
| 2.2 | T2 | Hypothesis property tests for pure invariants: allocation never exceeds available, surplus or absorbable units; unusable batches are never allocated; deterministic results; transfer-check rejection of unusable batches. | New unit tests pass. `hypothesis` is pinned as a dev-only dependency. |
| 2.3 | T1 | Coverage report: record a baseline (`pytest-cov`, dev-only) without inventing a threshold, and upload it as a CI artifact. | Coverage summary recorded in the remediation report. |

## Priority 3 — Security

| # | Finding | Change | Proof |
|---|---|---|---|
| 3.1 | S1, E1 | Replace Ajv with an eval-free validator for the OpenAPI keyword subset; a test fails if the snapshot ever uses an unsupported keyword. Remove the `ajv` dependency. Switch `vercel.json` to an enforced `Content-Security-Policy` (no `unsafe-eval`). Serve the same headers from `vite preview` and verify in a real browser that every route renders with zero CSP violations. | Validator unit tests and the existing client tests; a Vitest policy test on `vercel.json`; Playwright `csp.spec.ts` against the production build. |
| 3.2 | S2, S3 | `app/api/client_identity.py`: honour `X-Forwarded-For` only from private or loopback peers, using `TRUSTED_PROXY_HOPS` (default 0). Used by the mutation middleware, login, signup/audit metadata and the assistant. A `RateLimiter` protocol replaces `isinstance` checks, and the assistant limiter is created in `create_app`. `render.yaml` sets hops to 1, which trusts only the entry the Render load balancer appends. | Unit tests: spoofed headers from public peers are ignored; hop selection; short chains fall back. Login limit test still passes. |
| 3.3 | S4 | Non-system administrators cannot view or manage accounts holding an administrative role (decision D-075; API contract §3.2a updated). | Integration test: an organization admin gets 404 when resetting or suspending a peer admin, and can still manage an operational user. |
| 3.4 | S5, S6 | `Cache-Control: no-store` and `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'` on `/api/` responses; constant-time CSRF comparison. | Middleware unit tests. |

## Priority 4 — Accessibility

| # | Finding | Change | Proof |
|---|---|---|---|
| 4.1 | A1 | axe fails on every impact level; `incomplete` results are printed for manual review. There are no global rule disables and no exceptions unless one is documented. | Full Playwright run with axe. |
| 4.2 | C6 | Admin lifecycle actions use the focus-trapped `ConfirmDialog`, with each reason field labelled within the dialog. | Component tests drive the dialogs by role and label. |

## Priority 5 — Efficiency

| # | Change | Proof |
|---|---|---|
| 5.1 | No speculative optimisation. Measure the production build before and after the Ajv removal, and confirm the Digital Twin chunk stays lazy. | Build output comparison. |
| 5.2 | Confirm the refactors do not add calls to the projection/forecast engines (same call structure). | Code review; existing query-count and benchmark tests unchanged. |

## Priority 6 — Problem alignment

| # | Change | Proof |
|---|---|---|
| 6.1 | Dispatch rejects mismatched or missing reservations with an explicit `reservation_quantity` failed check, extending the transfer evidence trail (P1). | Integration test. |
| 6.2 | Keep reason codes and explainability strings byte-for-byte identical through the refactors. | Existing reason-code assertions; seed-scenario tests (S3 Oxytocin and others). |

## Deferred (with reason)

| Item | Reason |
|---|---|
| Redis or other shared rate-limit store | No multi-instance deployment exists. Adding an always-on paid dependency contradicts the free-demo constraint; the protocol makes it injectable later. |
| Refactoring `project_inventory` / `forecast_stockout` | Core engines with dense date-by-date semantics. Splitting them without a differential test harness risks silent numeric drift for little readability gain. They are recorded as documented `C901` exceptions. |
| Mutation testing (`mutmut`) | Its Windows support is limited and it needs WSL or a Linux CI job; it is planned as a manual CI job. Not run in this pass. |
| Passive DAST and load testing | These need an isolated hosted test deployment, which is unavailable in this session. |
| Verifying the hosted `X-Forwarded-For` chain | Needs deployment access. The owner should confirm with a header echo before relying on `TRUSTED_PROXY_HOPS=1`. |
