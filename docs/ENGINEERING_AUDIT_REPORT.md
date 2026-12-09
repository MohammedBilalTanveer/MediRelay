# Engineering Audit Report

_Audit performed 2026-12-10 against `0070933` (`main`) before any source change. Findings were
derived from the source as read, static analysis and executed checks. Independent scores are
engineering judgments by the auditor. They are **not** Hack2Skill evaluator scores and do not
predict them._

## A. Executive summary

MediRelay Sentinel is a substantial, well-layered modular monolith. Pure domain algorithms are
separated from services, API routers and persistence. Authentication uses opaque server-side
sessions with CSRF binding, and workflows use row locks, revalidation and insert-only audit
records. The test suite is large and runs against real PostgreSQL. Nothing found in this audit
contradicts the product's core claims.

The weaknesses are concentrated rather than systemic:

1. **CSP cannot be enforced as built.** Every API response is validated in the browser by Ajv,
   which compiles schemas with `new Function()`. The production CSP is report-only, and switching
   it to enforced without `'unsafe-eval'` would break every authenticated page. The policy
   therefore protects nothing today and also reports a violation on every API call.
2. **Rate-limit identity collapses behind the hosting proxy.** The limiter keys on the ASGI socket
   peer. Uvicorn's `--proxy-headers` only trusts `127.0.0.1` by default, so behind Render's load
   balancer every client shares the proxy's address. Twenty mutations in five minutes from any one
   user would then throttle every user.
3. **Organization administrators can take over peer administrators.** An organization admin can
   reset the password of, suspend or re-scope another organization admin in the same
   organization. The reset returns the new temporary password to the acting admin.
4. **Complexity hotspots.** `evaluate_candidate` (McCabe 27), `validate_transfer` (25),
   `compare_strategies` (20, nested closures, `type: ignore`), `project_inventory` (20) and, in the
   frontend, `AdminUsersPage` (ESLint complexity 70 in one 727-line function) and `AppShell` (36).
5. **Test-evidence gaps.** There are no organization-admin lifecycle integration tests and no tests
   proving that suspension or password reset ends existing sessions. Property-based tests and
   coverage reporting are absent, and axe fails only on serious or critical findings.

The top improvement opportunities, in priority order, are: remove runtime code generation so the
CSP can be enforced; decompose the four backend hotspots behind unchanged tests; fix the admin
privilege and session gaps with regression tests; resolve client identity correctly behind
trusted proxies; split the Admin Users page; and make axe fail on every impact level.

## B. Six-category scorecard (pre-change)

| Category | Existing score | Independent score | Confidence | Main issue |
|---|---:|---:|---|---|
| Code Quality | 88 | 86 | Medium | Four backend functions with McCabe complexity 20–27; one 727-line React component (complexity 70); batch-eligibility rules duplicated between transfer validation and dispatch; admin service bypasses the injected clock. |
| Security | 99 | 92 | Medium | CSP not enforceable because of Ajv `new Function`; rate-limit identity is the proxy address behind Render; organization admins can reset peer admins' passwords; API responses (including the one-time temporary password) carry no `Cache-Control: no-store`. |
| Efficiency | 100 | 95 | Medium | Backend paths are measured and optimised. The main entry chunk is 697.64 kB (189.07 kB gzip) and includes the Ajv compiler; the Digital Twin chunk (1,040.83 kB) is correctly lazy. |
| Testing | 96 | 93 | Medium-High | 545 backend and 189 frontend tests, plus Playwright. Missing: organization-admin scope tests, session invalidation on suspension and reset, proxy-identity tests, property-based invariants and coverage visibility. |
| Accessibility | 95 | 92 | Medium | axe fails only serious/critical; admin lifecycle actions use `window.confirm` and a reason field that belongs to a different form. |
| Problem Alignment | 98 | 96 | Medium | Strong stockout → donor → approval → simulated movement story with reason codes. Transfer dispatch does not re-check that reservation quantities match item quantities. |
| **Average** | **96.0** | **92.3** | | |

The independent average is the arithmetic mean of the six independent scores. It is lower than
the reported average because this audit deducted for confirmed defects that the external evaluator
may not have exercised. It is not a forecast of any external score.

## C. Detailed issue register

Severity: Critical / High / Medium / Low. Confidence: Confirmed / Strong indication / Needs
investigation / Not reproduced.

| ID | Category | File/path | Problem | Evidence | Severity | Confidence | Recommended fix |
|---|---|---|---|---|---|---|---|
| S1 | Security | `frontend/vercel.json`, `frontend/src/lib/api/response-validation.ts` | CSP is report-only, and an enforced `script-src 'self'` would block Ajv's runtime code generation, breaking all API calls. | `ajv.compile()` per operation; Ajv generates validators with `new Function`; header name `Content-Security-Policy-Report-Only`. | High | Confirmed | Replace Ajv with an eval-free validator for the OpenAPI keyword subset (with a test that fails on any unsupported keyword), then enforce the CSP and verify it in a real browser against the production build. |
| S2 | Security | `backend/app/api/rate_limit.py` | Limiter state is per process: it resets on restart and is not shared across workers or instances. | In-memory `dict` + `threading.Lock`. | Medium | Confirmed (documented limitation) | Keep the in-memory store for the single-instance demo, add a `RateLimiter` protocol so a shared store can be injected, and document the limitation. Do not make Redis mandatory. |
| S3 | Security | `rate_limit.py`, `api/v1/auth.py`, `api/v1/assistant.py`, `render.yaml` | Client identity is the socket peer. Behind Render, the peer is the load balancer, so all users share one bucket. Identity code is duplicated in four places. | `scope["client"]` / `request.client.host`; uvicorn `--proxy-headers` trusts only `127.0.0.1` by default. | High | Strong indication (hosted chain not observable) | Add one client-identity resolver that honours `X-Forwarded-For` only when the socket peer is a private or loopback proxy, counting `TRUSTED_PROXY_HOPS` from the right. Default 0 (socket peer). Test spoofed headers. |
| S4 | Security | `backend/app/services/admin_users.py` | Organization admins can manage accounts holding `organization_admin` or `system_admin` roles inside their scope, including password reset (which returns the temporary password). | `_ensure_manageable` checks organization scope only; `reset_user_password` has no target-role check. | High | Confirmed (by code; regression test added) | Non-system administrators may manage only accounts without an administrative role. Return 404 (no existence disclosure), as for out-of-scope users. |
| S5 | Security | `backend/app/core/middleware.py` | API responses have no `Cache-Control`; authenticated JSON, CSRF tokens and the one-time temporary password may be stored by browser or intermediary caches. | No `cache-control` header anywhere in `app/`. | Medium | Confirmed | Add `Cache-Control: no-store` and a restrictive API CSP to `/api/` responses. |
| S6 | Security | `backend/app/core/csrf.py` | CSRF token hash compared with `!=`. | Line 31. | Low | Confirmed | `hmac.compare_digest`. |
| S7 | Security/Testing | `tests/integration/test_auth.py` | No test proves that suspension, deactivation or administrator password reset ends existing sessions, or that CSRF mismatches and untrusted origins are rejected on a real session. | Test inventory of `test_auth.py`. | Medium | Confirmed gap | Add integration tests. |
| C1 | Code Quality | `backend/app/algorithms/redistribution_candidate.py` | `evaluate_candidate` has McCabe 27, 26 branches and 81 statements; route/storage compatibility, protection, batch eligibility, allocation and result assembly are interleaved. | Ruff `C901`/`PLR0912`/`PLR0915`. | Medium | Confirmed | Extract named pure stages while preserving reason-code order exactly. |
| C2 | Code Quality | `backend/app/algorithms/strategy.py` | `compare_strategies` (McCabe 20) defines six nested closures. A `type: ignore[arg-type]` and an `assert` both stand in for "feasible candidate has an arrival date". | Lines 110, 165–331, 250. | Medium | Confirmed | Module-level helpers over a small frozen context; one typed `_arrival_date()` guard. |
| C3 | Code Quality / Alignment | `services/transfers/validation.py`, `transitions.py` | `validate_transfer` has McCabe 25. Batch status/expiry checks and the `BATCH_<STATUS>` reason mapping are duplicated in dispatch. | Ruff; lines 171–178 and transitions 303–318. | Medium | Confirmed | Move per-item checks into a pure `algorithms/transfer_checks.py` used by validation and dispatch. |
| C4 | Code Quality | `backend/app/services/admin_users.py` | Wall-clock `datetime.now(UTC)` instead of the injected `Clock` (6 sites). Duplicate "revoke active memberships" loops. Status and role magic strings. `_validate_assignment` has McCabe 16. | grep and Ruff. | Medium | Confirmed | Use `clock.now()`, extract one helper, add named constants, split shape validation from scope resolution. |
| C5 | Code Quality | `frontend/src/features/admin/AdminUsersPage.tsx` | One component with 14 `useState` hooks, a mutation dispatcher, form logic and all rendering (ESLint complexity 70). | ESLint. | Medium | Confirmed | Split into a pure request builder, a table, an access form, a membership panel and a lifecycle-action panel. |
| C6 | Code Quality / A11y | `AdminUsersPage.tsx` | Suspend, deactivate, revoke, reject, reset and remove-membership read the "Reason for change" textarea that belongs to the role form. When the role form is hidden, these actions cannot proceed. Native `window.confirm` is inconsistent with the app's accessible `ConfirmDialog`. | Lines 158–263, 601–612. | Medium | Confirmed | Each lifecycle action collects its own reason in `ConfirmDialog`. |
| C7 | Code Quality | `frontend/src/components/layout/AppShell.tsx` | ESLint complexity 36 in one component. | ESLint. | Low | Confirmed | Review; split only if responsibilities are separable. |
| C8 | Code Quality | `backend/pyproject.toml` | No complexity gate, so new hotspots can be added silently. | Ruff configuration. | Low | Confirmed | Add `C901` with a measured threshold after fixing the worst offenders, with documented per-function exceptions. |
| T1 | Testing | `backend/`, `frontend/` | No coverage reporting. | CI and configuration. | Medium | Confirmed | Generate coverage reports (record the baseline before setting any threshold). |
| T2 | Testing | `backend/tests/` | No property-based tests for allocation and eligibility invariants. | Test inventory. | Medium | Confirmed | Add Hypothesis tests for pure invariants. |
| A1 | Accessibility | `frontend/e2e/accessibility.spec.ts` | Only serious and critical axe violations fail; `incomplete` results are not reported. | Lines 67–72. | Medium | Confirmed | Fail on every impact level; print `incomplete` items for manual review. |
| P1 | Alignment / Correctness | `services/transfers/transitions.py` | Dispatch checks that a reservation exists, but not that its quantity equals the item quantity or that the batch still holds those reserved units. | Lines 319–329. | Medium | Confirmed (defence-in-depth; unreachable through the API) | Compare reservation quantity and batch reserved quantity; regression test via direct DB mutation. |
| P2 | Alignment | `transitions.py` receive | Receipt matches recipient batches by number and expiry only; manufacture date is not compared. | T7 requires same `expires_on` only. | Low | Not reproduced as a rule violation | No change. T7 defines batch identity as (medicine, batch_number, expires_on). |
| E1 | Efficiency | `frontend` build | Main entry 697.64 kB min / 189.07 kB gzip includes the Ajv compiler. | Build output. | Low | Confirmed | Removing Ajv (S1) shrinks the entry chunk; measure before and after. |

## D. Positive findings

- **Clear layering.** `algorithms/` is pure (no DB, IO or clock); services orchestrate; routers
  stay thin; the single FEFO projection engine is reused by forecasting, expiry, redistribution,
  strategy and procurement instead of being re-implemented.
- **Strict static analysis.** Mypy `strict`, a broad Ruff rule set including `S` (bandit) and
  `DTZ`, and TypeScript strict mode. Only 12 suppressions in `backend/app`, each annotated.
- **Workflow safety.** Proposal-row `FOR UPDATE`, ordered batch locks, `SET LOCAL lock_timeout`,
  revalidation on approval, DB check constraints and an insert-only audit trigger.
- **Separation of duties** enforced server-side by `require_independent_reviewer`.
- **Session design.** Opaque random tokens stored hashed; idle and absolute expiry, account status
  and permissions re-checked per request; CSRF bound to the session hash; origin allowlist.
- **AI boundary.** Explicit allowlist, strict input models, facility-scope filtering, fail-safe tool
  errors, numeric-claim verification and a deterministic fallback; prompt-injection tests exist.
- **Honest disclosure.** Synthetic data, simulated actions and a deterministic (not ML) forecast are
  labelled consistently in code, UI and docs.
- **CI breadth.** OpenAPI freshness, lint, format, types, PostgreSQL integration, Playwright with
  axe, `pip-audit`, `npm audit`, Gitleaks and PR dependency review.

## E. Technical debt register

| Item | Type | Notes |
|---|---|---|
| Ajv runtime compilation in the browser | Fragile pattern | Blocks the CSP; adds compiler weight to the entry chunk. |
| Four high-complexity backend functions | Complex modules | Highest change risk in redistribution and transfer validation. |
| `projection.py` (McCabe 20) and `forecasting.py` (16) | Complex modules | Deliberately left intact unless equivalence can be shown; documented exception. |
| Duplicated batch-eligibility checks | Duplicated logic | Validation and dispatch must agree on status and expiry semantics. |
| Process-local rate limiting | Deferred work | Acceptable for the single-instance free demo; multi-instance needs a shared store. |
| Admin Users page | Complex module | Mixed responsibilities; reason field coupling. |
| Coverage and mutation evidence | Missing evidence | No coverage report; no mutation runs recorded. |
| Hosted proxy chain | Missing evidence | Real `X-Forwarded-For` behaviour on Vercel → Render is unverified. |

## F. Before/after measurements

Baseline measurements taken on 2026-12-10 (UTC 2026-12-09 22:58–23:10) on the Windows 11
development machine at `0070933`, before any change:

| Check | Directory | Result |
|---|---|---|
| `.venv/Scripts/python -m pytest -q` (local `medirelay_test`) | `backend/` | 545 passed in 491.02 s (exit 0) |
| `ruff check .` / `ruff format --check .` / `mypy app` | `backend/` | All checks passed; 207 files formatted; no issues in 159 source files |
| `python -m scripts.export_openapi --check` | `backend/` | Exit 0 (snapshot fresh) |
| `npm run typecheck` / `lint` / `format:check` | `frontend/` | Passed (exit 0) |
| `npm run test -- --maxWorkers=2` | `frontend/` | 189 passed (25 files) |
| `npm run build` | `frontend/` | Passed; `index` 697.64 kB / 189.07 kB gzip; `chartUtils` 419.72 kB / 119.40 kB; `TwinScene` 1,040.83 kB / 283.42 kB; Vite >500 kB warning for `index` and `TwinScene` |
| Ruff McCabe (threshold 10) | `backend/` | 26 findings across 15 functions; maxima 27 (`evaluate_candidate`), 25 (`validate_transfer`), 20 (`project_inventory`, `compare_strategies`) |
| ESLint complexity (15) | `frontend/` | 23 findings; maxima 70 (`AdminUsersPage`), 36 (`AppShell`), 26 (`planLandscape`) |

The post-change measurements and comparison are in
[REPOSITORY_REMEDIATION_REPORT.md](./REPOSITORY_REMEDIATION_REPORT.md).
