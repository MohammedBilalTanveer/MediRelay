# Evaluator evidence map

Where to find the evidence for each evaluation dimension. Every result cited elsewhere names its
date and commit; see [REPOSITORY_REMEDIATION_REPORT.md](./REPOSITORY_REMEDIATION_REPORT.md) for the
2026-12-10 remediation results and [TEST_MATRIX.md](./TEST_MATRIX.md) for requirement-level status.
Nothing here is a certification.

## Code quality

| Claim | Evidence |
|---|---|
| Domain calculations live in a pure algorithms layer | `backend/app/algorithms/` (no database imports); `docs/ARCHITECTURE.md` §1-2 |
| Complexity is gated | `backend/pyproject.toml` (`C90`, max 15, two documented `noqa` exceptions); `frontend/eslint.config.js` (`complexity` 26); D-079 |
| Large functions were decomposed with proof of equivalence | `redistribution_candidate.py`, `strategy.py`, `transfer_checks.py`; differential snapshot of 2,976 decisions byte-identical (remediation report) |
| Admin UI is split into focused, tested parts | `frontend/src/features/admin/` (`adminAccess.ts`, `adminActions.ts`, `AccessForm`, `AccountsTable`, `MembershipPanel`, `LifecycleActions`) and their tests |
| Static checks | Ruff, Ruff format, Mypy strict (`backend/`); ESLint, TypeScript, Prettier (`frontend/`) |

## Security

| Claim | Evidence |
|---|---|
| Opaque server-side sessions, CSRF, scope checks | `backend/app/core/sessions.py`, `csrf.py`, `app/api/deps.py`; `tests/integration/test_auth.py`, `test_account_lifecycle.py` |
| Organization admins cannot take over peer admins | `backend/app/services/admin_users.py` (`_manageable_user_ids`); `test_account_lifecycle.py::test_organization_admin_cannot_manage_peer_or_superior_administrators`; D-075 |
| Proxy-aware, unforgeable rate-limit identity | `backend/app/api/client_identity.py`; `tests/unit/test_client_identity.py`; property test in `test_properties.py`; D-076 |
| API responses not cached; load-nothing CSP | `backend/app/core/middleware.py`; `tests/unit/test_api_foundation.py`; D-078 |
| Enforced browser CSP without `unsafe-eval` | `frontend/vercel.json`; `src/test/security-headers.test.ts`; `e2e/csp.spec.ts`; `src/lib/api/json-schema.ts`; D-077 |
| Separation of duties | `require_independent_reviewer`; `tests/integration/test_api_m7.py`; E2E creator/reviewer identities (D-074) |
| Dependency and secret hygiene | CI `security` job (pip-audit, npm audit, Gitleaks, tracked env-file check) |
| Threats and residual risk | `docs/SECURITY_THREAT_MODEL.md` |

## Efficiency

| Claim | Evidence |
|---|---|
| Measured analytics and API performance | `docs/PERFORMANCE_BASELINE.md`; `backend/scripts/benchmark_analytics.py` |
| Smaller entry bundle | Ajv removal: `index` 697.64 kB to 571.20 kB minified (`docs/PERFORMANCE_BASELINE.md`) |
| Lazy routes and isolated 3D | `frontend/src/app/router.tsx`; Digital Twin 2D fallback and lazy `TwinScene` |

## Testing

| Claim | Evidence |
|---|---|
| Backend unit and PostgreSQL integration tests | `backend/tests/`; CI `backend` job with branch coverage artifact |
| Property-based invariants | `backend/tests/unit/test_properties.py` (Hypothesis) |
| Regression for the dispatch reservation bug | `test_api_m7.py::test_dispatch_rejects_a_reservation_that_no_longer_matches_the_item` (failed before the fix) |
| Frontend unit/component tests | `frontend/src/**/*.test.ts(x)` (Vitest) |
| Browser workflows, accessibility, CSP and layout | `frontend/e2e/*.spec.ts` (Playwright) |
| Requirement traceability | `docs/TEST_PLAN.md`, `docs/TEST_MATRIX.md` |

## Accessibility

| Claim | Evidence |
|---|---|
| WCAG 2.2 A/AA automated scans fail on any violation | `frontend/e2e/accessibility.spec.ts`; `docs/ACCESSIBILITY_AUDIT.md` |
| Accessible confirmations instead of `window.confirm` | `frontend/src/components/common/ConfirmDialog.tsx` (focus trap, labelled dialog, Escape) used by admin actions |
| Responsive layout at six viewports | `frontend/e2e/layout.spec.ts` |
| Manual review provenance | `docs/ACCESSIBILITY_AUDIT.md` (owner-reported items are labelled as such) |

## Problem alignment

| Claim | Evidence |
|---|---|
| Challenge-to-capability mapping | `README.md` capability table |
| Domain rules and contracts | `docs/DOMAIN_RULES.md`, `docs/API_CONTRACT.md` |
| Synthetic data and simulated actions are labelled | `docs/ASSUMPTIONS_AND_LIMITATIONS.md`; persistent `DEMO MODE · SYNTHETIC DATA` banner |
| Deterministic forecasting, not ML | `README.md`; `backend/app/algorithms/forecasting.py` |
| AI is read-only with a deterministic fallback | `backend/app/services/assistant/`; `tests/integration/test_assistant.py`; D-056/D-057 |
