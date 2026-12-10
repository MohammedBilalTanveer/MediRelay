# Repository remediation report

**Date:** 2026-12-10 (IST). **Branch:** `quality-hardening`, started from `0070933` (local `main`
plus the audit inputs). **Commit context for the results below:** `8ab8fff` and the
documentation commit that adds this report on top of it. Nothing was pushed or deployed, no
migration was applied to any non-test database, and no hosted service was contacted.

Companion documents: [audit inventory](./REPOSITORY_AUDIT_INVENTORY.md),
[engineering audit](./ENGINEERING_AUDIT_REPORT.md) (pre-change findings and baseline),
[improvement plan](./REPOSITORY_IMPROVEMENT_IMPLEMENTATION_PLAN.md) and
[evaluator evidence map](./EVALUATOR_EVIDENCE_MAP.md).

## 1. Scorecards

Scores are engineering judgments by the auditor, not Hack2Skill evaluator scores, and no external
score is promised. The "existing" column is the score reported to the project before this work.

| Category | Existing (reported) | Independent pre-change | Independent post-change | Basis for the change |
|---|---:|---:|---:|---|
| Code Quality | 88 | 86 | 97 | One complexity limit of 10 on both stacks with no exceptions, and every backend `app/`/`scripts/` module within 400 lines, enforced by a test (D-084): scenario events, demand baseline, middleware, seed loader and E2E provisioning split into helpers; `strategy.py` split into result types and hypothetical-inbound modules; benchmark workloads moved out; 30+ frontend components split, with shared `useUpdateParams` and filter fields replacing seven copies. Each behavioural split was proven by an old-versus-new differential run with a planted change caught. Node pinned to the version the installed ESLint requires (D-085). Earlier: complexity 15 (D-083), code-review gates and package boundaries (D-080), decomposition of three complexity-25+ functions with byte-identical decision snapshots. Deduction: no mutation testing. |
| Security | 99 | 92 | 96 | Peer-administrator takeover closed (D-075); proxy-aware client identity (D-076); enforced CSP without `unsafe-eval` (D-077); `no-store` and `default-src 'none'` on API responses, constant-time CSRF comparison (D-078). Deductions: in-process limiter; hosted proxy chain and hosted CSP not observed; `style-src-attr 'unsafe-inline'` remains. |
| Efficiency | 100 | 95 | 96 | Entry chunk 697.64 → 571.17 kB minified after removing the Ajv compiler (D-077), then → 429.50 kB (134.82 kB gzip) by lazy-loading a trimmed response contract (D-081), now below Vite's 500 kB warning; validating a 100-row page measured about 1.9 ms; admin user list batched to two queries per page. Deductions: the lazy 3D `TwinScene` chunk (1,041 kB) is still above 500 kB; no load or production latency testing. |
| Testing | 96 | 93 | 98 | Frontend coverage gate in CI (D-082: statements 85, branches 78, functions 80, lines 86); tests for Digital Twin planning, Crisis Lab editor, membership panel and the Copilot inventory tool; full Playwright re-run (66 passed). Account-lifecycle, CSRF/Origin and org-scope integration tests; proxy-identity unit tests; dispatch regression test; 7 Hypothesis property tests; eval-free validator tests with a spec keyword-coverage test; CSP E2E on 23 routes; branch-coverage report in CI. Hosted CI passed every applicable job on the pushed `main` (run 48497256363, `afefbdb`). Deduction: no mutation testing tool run. |
| Accessibility | 95 | 92 | 98 | Every axe `incomplete` item is now resolved (D-086): real contrast gaps behind them fixed (sign-in brand text 2.2–2.8:1, chart legends 4.45:1, 3D hint 4.1:1); glyphs axe cannot measure became SVG, clearing `label-content-name-mismatch` on `/digital-twin`; the rest is measured against its real backdrop (526 nodes, lowest 5.17:1) and both specs fail on anything unresolved. Two accessible names that ran into their screen-reader suffix fixed (D-087). Earlier: token contrast test (44 checks), detail pages/drawer/dialog scans, skip-link focus, accessible `ConfirmDialog`. Deduction: manual assistive-technology checks are owner-reported. |
| Problem Alignment | 98 | 96 | 98 | Expiry intelligence now recommends an inventory action for each batch (E7, D-087): find a recipient while a transfer can still arrive in time (the boundary agrees with the recipient search, R8), prepare a write-off when it cannot, keep FEFO use, write off, keep segregated, or verify data. The README walks the problem statement's Facility A/B example through the seeded data. Earlier: dispatch verifies reservation quantity (T8); safety boundaries (synthetic data, simulated actions, read-only AI, separation of duties) unchanged. |
| **Average** | **96.0** | **92.3** | **97.2** | Arithmetic mean of the six scores in each column. |

The remaining deductions are listed in §6; several (hosted proxy verification, hosted CSP
observation, manual assistive-technology review) need access or human review that this environment
does not have, and were not simulated.

## 2. Findings and outcome

| ID | Finding (from the engineering audit) | Outcome | Commit |
|---|---|---|---|
| S1 | CSP report-only; Ajv `new Function` blocks enforcement | Fixed: eval-free interpreter, Ajv removed, CSP enforced and browser-verified on the preview build | `1d4b372` |
| S2 | Process-local limiter | Mitigated: `RateLimiter` protocol for a shared store; documented limitation | `fc4e743` |
| S3 | Rate-limit identity is the proxy address | Fixed in code (`TRUSTED_PROXY_HOPS`); hosted chain unverified | `fc4e743` |
| S4 | Org admins could manage peer administrators | Fixed; regression test failed before the fix | `0e086fc` |
| S5 | API responses cacheable | Fixed: `Cache-Control: no-store`, API CSP | `fc4e743` |
| S6 | Non-constant-time CSRF compare | Fixed: `hmac.compare_digest` | `fc4e743` |
| S7 | No session-revocation / CSRF integration tests | Fixed: `test_account_lifecycle.py` (6 tests) | `0e086fc` |
| C1-C3 | Complexity 20-27 in candidate, strategy and transfer validation; duplicated batch checks | Fixed: named pure stages, `transfer_checks.py`; 2,976-decision differential snapshot identical | `5ccc021` |
| C4 | Admin service clock, magic strings, duplicate loops | Fixed | `0e086fc` |
| C5-C6 | Admin page complexity 70; shared reason field; `window.confirm` | Fixed: split into pure modules and components; per-action `ConfirmDialog` | `cceeb0e` |
| C7 | AppShell complexity 36 | Reduced to 26 (account menu, Escape hook, navigation filter extracted) | `588e963` |
| C8 | No complexity gate | Fixed: Ruff C901 at 15 with two documented exceptions; ESLint ratchet 26. Later: exceptions removed and ESLint lowered to 15 (D-083) | `8ab8fff`; `3014475`, `2cf8d0c` |
| T1 | No coverage reporting | Fixed: CI branch coverage with artifact and floor | `8ab8fff` |
| T2 | No property tests | Fixed: 7 Hypothesis tests, mutation-sanity-checked | `8ab8fff` |
| A1 | axe gate serious/critical only | Fixed: any impact fails; `incomplete` printed | `1d4b372` |
| P1 | Dispatch did not match reservation quantity | Fixed with regression test | `5ccc021` |
| P2 | Receipt ignores manufacture date | No change: T7 defines batch identity without it | — |
| E1 | Ajv in the entry chunk | Fixed with S1; sizes in §4 | `1d4b372` |

## 3. Files changed

From `0070933` to `588e963`: 75 files, 5,371 insertions and 1,769 deletions (64 non-documentation
files). The step-6 and documentation commits add the files listed under "Gates and docs".

- **Backend algorithms:** `algorithms/redistribution_candidate.py`, `strategy.py`, new
  `transfer_checks.py`; `projection.py` and `forecasting.py` (documented `noqa: C901` only; both
  were later split in D-083).
- **Backend services and API:** `services/admin_users.py`, `services/transfers/validation.py`,
  `transitions.py` (later restructured: `services/admin_users/` package in D-080; `transitions.py`
  split into `review.py`, `fulfilment.py` and `common.py` in D-083), `services/auth.py`,
  `services/simulations/queries.py`; new
  `api/client_identity.py`; `api/rate_limit.py`, `api/deps.py`, `api/v1/assistant.py`, `audit.py`,
  `auth.py`; `core/config.py`, `csrf.py`, `middleware.py`, `permissions.py`; `models/identity.py`;
  `main.py`. No database model change, so no migration.
- **Backend tests:** new `tests/integration/test_account_lifecycle.py`,
  `tests/unit/test_client_identity.py`, `test_transfer_checks.py`, `test_properties.py`; additions
  to `test_api_m7.py` and `test_api_foundation.py`.
- **Frontend:** new `src/lib/api/json-schema.ts` (+ tests), `response-validation.ts`;
  `features/admin/` split into `adminAccess.ts`, `adminActions.ts`, `AccessForm.tsx`,
  `AccountAccessPanel.tsx`, `AccountsTable.tsx`, `LifecycleActions.tsx`, `MembershipPanel.tsx`
  (+ tests); `components/layout/AccountMenu.tsx`, `useEscapeKey.ts`, `navItems.ts` (+ tests),
  `AppShell.tsx`; `vercel.json`, `vite.config.ts`, `playwright.config.ts`, `package.json`/lockfile
  (Ajv removed); new `e2e/csp.spec.ts`, `e2e/routes.ts`, `src/test/security-headers.test.ts`;
  `e2e/accessibility.spec.ts`.
- **Gates and config:** `backend/pyproject.toml`, `backend/requirements-dev.txt`,
  `frontend/eslint.config.js`, `.github/workflows/ci.yml`, `.gitignore`, `.env.example`,
  `render.yaml`, `frontend/.prettierignore`.
- **Docs:** `README.md`, `CLAUDE.md`, `docs/API_CONTRACT.md` (two notes, D-075/D-076),
  `ARCHITECTURE.md`, `DECISIONS.md` (D-075 to D-079), `PROJECT_STATE.md`, `TEST_PLAN.md`,
  `TEST_MATRIX.md`, `ACCESSIBILITY_AUDIT.md`, `PERFORMANCE_BASELINE.md`,
  `SECURITY_THREAT_MODEL.md`, `ASSUMPTIONS_AND_LIMITATIONS.md`, `IMPLEMENTATION_PLAN.md`, and the
  four new audit/report documents.

The OpenAPI snapshot did not change: no request or response schema changed, and
`export_openapi --check` passes.

## 4. Verification results

All commands ran on the Windows 11 development machine on 2026-12-10 (IST), against the local
`medirelay_test` / disposable `medirelay_e2e_test` databases only.

| Check | Directory | Commit context | Result |
|---|---|---|---|
| `pytest -q --cov=app --cov-branch` | `backend/` | `588e963` + step-6 changes (= `8ab8fff`) | 596 passed in 864.56 s (exit 0); total coverage 93% (8,202 statements, 1,590 branches) |
| `ruff check .` / `ruff format --check .` | `backend/` | same | All checks passed / 213 files already formatted |
| `mypy app` | `backend/` | same | No issues in 161 source files |
| `python -m scripts.export_openapi --check` | `backend/` | same | Exit 0 |
| `pip_audit -r requirements-dev.txt` | `backend/` | same | No known vulnerabilities |
| `npm run typecheck` / `lint` / `format:check` | `frontend/` | same | Exit 0 / exit 0 / all files Prettier-formatted |
| `npm run test -- --maxWorkers=2` | `frontend/` | same | 219 passed in 29 files |
| `npm run build` | `frontend/` | same | Passed; `index` 571.17 kB / 152.42 kB gzip; `chartUtils` 419.72 / 119.40 kB; `TwinScene` 1,040.83 / 283.41 kB; `AdminUsersPage` 20.45 / 5.50 kB |
| `npm audit` | `frontend/` | same | 0 vulnerabilities |
| `npm run test:e2e` (build + `vite preview` with enforced CSP; API on 8001) | `frontend/` | `fc4e743` + the changes committed as `1d4b372` | 62 passed in 8.1 min; axe 0 violations at every impact on 23 routes; 0 CSP violations on 23 routes |
| `git diff --check` | root | before the `8ab8fff` commit | Exit 0 |
| `bash scripts/verify_submission.sh` | root | same | All PASS: 3,196,395 tracked bytes, no file over 500 KB, no forbidden paths or secret patterns, remote heads `main` only |

Before/after:

| Measure | Before (`0070933`) | At `8ab8fff` | Latest (`2cf8d0c`, 2026-12-10) |
|---|---|---|---|
| Backend tests | 545 passed | 596 passed | 609 passed |
| Frontend tests | 189 (25 files) | 219 (29 files) | 312 (39 files) |
| Playwright tests | 37 (hosted CI, `e816709`) | 62 (local, at `1d4b372`) | 66 (local) |
| Max backend McCabe | 27 | 20 (`project_inventory`, documented exception); gate 15 | 15; gate 15, no exceptions |
| Max frontend ESLint complexity | 70 | 26 (gate 26) | 15 (gate 15) |
| Entry chunk (minified / gzip) | 697.64 / 189.07 kB | 571.17 / 152.42 kB | 429.50 / 134.82 kB |
| Backend branch coverage | not measured | 93%; CI floor 90 | 94% |
| Frontend coverage | not measured | not measured | statements 85.97%, branches 78.95%; CI thresholds (D-082) |

Later run at `43ad7eb` (2026-12-10, same machine; test database on host port 5434 because another
local PostgreSQL holds 5433):

| Check | Directory | Result |
|---|---|---|
| `pytest -q --cov=app --cov-branch` | `backend/` | 599 passed, 0 failed, 0 skipped in 1010.13 s; total coverage 94% (8,237 statements, 1,578 branches) |
| `ruff check .` / `ruff format --check .` / `mypy app` / `export_openapi --check` | `backend/` | All checks passed / 222 files formatted / no issues in 165 files / exit 0 |
| `npm run typecheck` / `lint` / `prettier --check .` | `frontend/` | Exit 0 / exit 0 / all files formatted |
| `npm run test:coverage -- --maxWorkers=2` | `frontend/` | 298 passed in 38 files; statements 85.66%, branches 78.8%, functions 80.48%, lines 86.86% (thresholds met) |
| `npm run test:e2e` (fresh `medirelay_e2e_test`, build + `vite preview` with enforced CSP) | `frontend/` | 66 passed in 10.3 min; axe 0 violations at every impact on 23 routes, 6 detail pages, the drawer and a dialog |

Latest run at `2cf8d0c` (2026-12-10, after the D-083 refactor; same machine and databases):

| Check | Directory | Result |
|---|---|---|
| Differential runs (old vs new `forecast_stockout` / `project_inventory`) | `backend/` | 30,000 + 30,000 generated cases, 0 differences; a planted boundary change produced 7 differences in 3,000 cases |
| `pytest -q --cov=app --cov-branch` | `backend/` | 609 passed, 0 failed, 0 skipped in 670.50 s; total coverage 94% |
| `ruff check .` / `ruff format --check .` / `mypy app` / `export_openapi --check` | `backend/` | All checks passed / 224 files formatted / no issues in 167 files / exit 0 |
| `npm run typecheck` / `lint` (complexity 15) / `prettier --check .` | `frontend/` | Exit 0 / exit 0 / all files formatted |
| `npm run test:coverage -- --maxWorkers=2` | `frontend/` | 312 passed in 39 files; statements 85.97%, branches 78.95%, functions 81.52%, lines 87.1% |
| `npm run test:e2e` (fresh `medirelay_e2e_test`, build + `vite preview` with enforced CSP) | `frontend/` | 66 passed in 8.4 min; axe 0 violations |

Hosted [CI run 48530791374](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48530791374) on `a3c3e9f` (push to `main`, 2026-12-10 UTC) passed every applicable job: backend checks (OpenAPI freshness, Ruff, Mypy, tests with coverage) in 5 min 46 s, frontend checks in 1 min 17 s, Playwright workflows and accessibility in 10 min 42 s, and dependency and secret scans including Gitleaks in 42 s; the pull-request dependency review was skipped on a push. Per-test counts are in the job logs and were not copied here.

Local run at `86933cf` (2026-12-10, after D-084 to D-087; same machine, test database on host port 5434):

| Check | Directory | Result |
|---|---|---|
| Differential runs (D-084) | both | Strategy comparison 3,000 cases, 0 differences (planted arrival+1 change: 117); facade textures 5 styles × 4 seeds identical (planted colour caught); JSON-schema validator 5,880 cases identical (dropped number checks caught); benchmark output identical apart from timings |
| `pytest -q --cov=app --cov-branch` | `backend/` | 804 passed, 0 failed, 0 skipped in 734.12 s; total coverage 94% (8,375 statements, 1,582 branches). The first run had 1 failure: the enum-count pin in `test_contract_enums.py` (22) predated the new E7 enum; updated to 23 |
| `ruff check .` (McCabe 10) / `ruff format --check .` / `mypy app scripts` / `export_openapi --check` | `backend/` | All checks passed / 229 files formatted / no issues in 176 files / exit 0 |
| `npm run typecheck` / `lint` (complexity 10) / `format:check` | `frontend/` | Exit 0 / exit 0 / all files formatted |
| `npm run test:coverage -- --maxWorkers=2` | `frontend/` | 325 passed in 44 files; statements 86.53%, branches 79.67%, functions 82.48%, lines 87.81%. A run without the worker limit while the backend suite was running timed out 4 auth-page tests at 5 s; they pass on an idle machine |
| `npm run build` | `frontend/` | Passed; `index` 431.02 kB minified |
| `npm run test:e2e` (fresh `medirelay_e2e_test`, build + `vite preview` with enforced CSP) | `frontend/` | 66 passed in 8.2 min; axe 0 violations; 526 incomplete-contrast nodes measured, lowest 5.17:1, 0 unresolved |

An earlier run of the full backend suite at `8ef4d0c` had 3 failures: SQLAlchemy 2.1 deprecates
`Result.tuples()`, which the strict warning filter turns into errors. Fixed in `9d7eef2`.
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

## 5. Safety constraints kept

No OTP, email/SMS verification, MFA, SSO or paid infrastructure was added. Creators still cannot
approve their own proposals. The AI assistant remains read-only with a deterministic fallback.
Data remains synthetic and actions simulated; forecasting is still described as a deterministic
baseline. No test was deleted or skipped; the only API change is the additive, documented `recommended_action` field on expiry rows (E7, with the OpenAPI snapshot and frontend types regenerated); no database model changed; the
only dependency changes are two pinned dev-only tools (Hypothesis, pytest-cov) and the removal of
Ajv. `ALLOW_ADMIN_BOOTSTRAP` stays `false`. No user database was reset.

## 6. Deferred and remaining work

- **Shared rate-limit store:** the `RateLimiter` protocol allows a Redis-backed limiter; the
  single-instance demo keeps the in-memory one.
- **Hosted verification:** confirm the Vercel → Render `X-Forwarded-For` chain and set
  `TRUSTED_PROXY_HOPS` accordingly; observe the enforced CSP on the hosted frontend.
- **Mutation testing and DAST/load testing:** not run.
- **Manual assistive-technology review** (screen reader, keyboard-only) remains owner-reported;
  the axe `incomplete` items are resolved and measured automatically (D-086).

## 7. Final repository state

With the owner's approval, `quality-hardening` was fast-forwarded into `main` and pushed on
2026-12-10 (`3338417`, then `afefbdb` and `95d04f2`), and again after D-084 to D-087 (`a3c3e9f`); the
remote still has only `main`. Hosted results are in §4.
